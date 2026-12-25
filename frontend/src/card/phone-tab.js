  _renderPhoneOverlay() {
    if (this._broadcastSync('_renderPhoneOverlay')) return;
    if (!this.shadowRoot) return;
    const call = this._phone && this._phone.call;
    const layer = this._phoneLayer();
    const box = layer.querySelector('.ph-box');
    if (!call) {
      box.innerHTML = '';
      layer.classList.remove('open');
      return;
    }
    layer.classList.add('open');
    const label = this._phoneCallLabel(call);
    const subParts = [];
    const lineName = this._phoneLineLabel(call.line);
    if (lineName) subParts.push(caT('Leitung: {0}', lineName));
    if (call.transferredFrom) subParts.push(caT('Weitergeleitet von {0}', call.transferredFrom));
    if (call.name && call.number) subParts.push(call.number);
    const sub = subParts.join(' · ');
    let state = caT('Wählt …');
    if (call.state === 'ringing') state = caT('Festnetz-Anruf');
    else if (call.state === 'active') state = '';
    const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'];
    const echoTest = (this._phone && this._phone.config && this._phone.config.echo_test) || '*43';
    const transferTargets = (this._stations || []).filter((s) => !s.is_remote && s.station_id !== this._stationId);
    const phoneTx = this._phoneTranscriber;
    const txActive = Boolean(phoneTx && phoneTx.active);
    const txFinished = Boolean(phoneTx && !phoneTx.active && phoneTx.lines);
    const txCount = phoneTx ? phoneTx.lines : 0;
    box.innerHTML = `
      <div class="ph-card" role="dialog" aria-label="${caT('Telefonat mit {0}', caEscape(label))}">
        <div class="ph-icon ${call.state === 'ringing' ? 'ring' : ''}"><ha-icon icon="mdi:phone-classic"></ha-icon></div>
        <div class="ph-name">${caEscape(label)}</div>
        ${sub ? `<div class="ph-sub">${caEscape(sub)}</div>` : ''}
        ${(call.held || call.remoteHeld) ? `<div class="ph-hold-badge"><ha-icon icon="mdi:pause"></ha-icon> ${call.held ? caT('Gehalten') : caT('Gegenstelle hält')}</div>` : ''}
        <div class="ph-state">${state || `<span id="phTimer">${caDuration(Math.round((Date.now() - (call.answered || Date.now())) / 1000))}</span>`}</div>
        ${call.state === 'active' && (txActive || txFinished) ? `<div class="ph-state tx-phone-state">${txActive ? caT('Text-Mitschrift aktiv') : caT('Text-Mitschrift beendet')} · ${txCount === 1 ? caT('1 Satz') : caT('{0} Sätze', txCount)}</div>` : ''}
        ${call.state === 'active' && this._phoneKeypadOpen ? `
          <div class="ph-keys small">${keys.map((k) => `<button class="ph-key" data-dtmf="${k}" aria-label="${caT('Taste {0}', k)}">${k}</button>`).join('')}</div>` : ''}
        ${call.state === 'active' && this._phoneTransferOpen ? `
          <div class="ph-transfer-box">
            <div class="ph-transfer-title">${caT('An Station weiterleiten')}</div>
            ${transferTargets.length ? transferTargets.map((s) => `
              <button type="button" class="ph-transfer-item" data-ph-xfer="${caEscape(s.station_id)}" data-ph-xname="${caEscape(s.name)}">
                <ha-icon icon="mdi:phone-forward"></ha-icon>
                <span>${caEscape(s.name)}${s.dnd ? caT(' (Bitte nicht stören)') : ''}</span>
              </button>`).join('') : `<div class="ph-transfer-empty">${caT('Keine andere lokale Station online.')}</div>`}
          </div>` : ''}
        <div class="ph-actions">
          ${call.state === 'active' ? `
            <button class="ph-btn ${call.muted ? 'on' : ''}" id="phMute" aria-pressed="${call.muted}" title="${caT('Stumm')}"><ha-icon icon="${call.muted ? 'mdi:microphone-off' : 'mdi:microphone'}"></ha-icon><span>${call.muted ? caT('Stumm') : caT('Mikro')}</span></button>
            <button class="ph-btn ${call.held ? 'on' : ''}" id="phHold" aria-pressed="${Boolean(call.held)}" title="${call.held ? caT('Fortsetzen') : caT('Halten')}"><ha-icon icon="${call.held ? 'mdi:play' : 'mdi:pause'}"></ha-icon><span>${call.held ? caT('Weiter') : caT('Halten')}</span></button>
            <button class="ph-btn ${this._phoneKeypadOpen ? 'on' : ''}" id="phKeypad" title="${caT('Tastatur')}"><ha-icon icon="mdi:dialpad"></ha-icon><span>${caT('Tasten')}</span></button>
            ${call.number !== echoTest ? `
              <button class="ph-btn ${txActive ? 'on' : ''}" id="phTranscript" title="${txActive ? caT('Text-Mitschrift beenden') : caT('Telefonat als Text mitschreiben')}"><ha-icon icon="mdi:text-box-${txActive ? 'check' : 'outline'}"></ha-icon><span>${txActive ? caT('Protokoll an') : txFinished ? caT('Beendet') : caT('Protokoll')}</span></button>
              ${(txActive || txFinished) && this._hass?.user?.id ? `<button class="ph-btn" id="phKeywords" title="${caT('Deine Stichworte')}"><ha-icon icon="mdi:tag-text-outline"></ha-icon><span>${caT('Stichworte')}</span></button>` : ''}
              <button class="ph-btn ${this._phoneTransferOpen ? 'on' : ''}" id="phTransfer" title="${caT('An Station weiterleiten')}"><ha-icon icon="mdi:phone-forward"></ha-icon><span>${caT('Weiterleiten')}</span></button>` : ''}` : ''}
          ${call.state === 'ringing' ? `
            <button class="ph-btn accept" id="phAnswer" title="${caT('Annehmen')}"><ha-icon icon="mdi:phone"></ha-icon><span>${caT('Annehmen')}</span></button>` : ''}
          <button class="ph-btn hangup" id="phHangup" title="${call.state === 'ringing' ? caT('Ablehnen') : caT('Auflegen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon><span>${call.state === 'ringing' ? caT('Ablehnen') : caT('Auflegen')}</span></button>
        </div>
        ${call.state === 'ringing' ? caRingNotificationButton(this._rt) : ''}
      </div>`;
    const on = (id, fn) => { const el = box.querySelector(`#${id}`); if (el) el.onclick = fn; };
    on('phAnswer', () => this._answerPhone());
    caWireRingNotification(box, this._rt);
    on('phHangup', () => this._phone.hangup());
    on('phMute', () => this._phone.toggleMute());
    on('phHold', () => this._phoneToggleHold());
    on('phKeypad', () => { this._phoneTransferOpen = false; this._phoneKeypadOpen = !this._phoneKeypadOpen; this._renderPhoneOverlay(); });
    on('phTranscript', () => this._phoneToggleTranscript());
    on('phKeywords', () => this._phoneKeywords());
    on('phTransfer', () => { this._phoneKeypadOpen = false; this._phoneTransferOpen = !this._phoneTransferOpen; this._renderPhoneOverlay(); });
    box.querySelectorAll('[data-dtmf]').forEach((b) => { b.onclick = () => this._phone.dtmf(b.dataset.dtmf); });
    box.querySelectorAll('[data-ph-xfer]').forEach((b) => {
      b.onclick = () => this._phoneTransferTo(b.dataset.phXfer, b.dataset.phXname);
    });
  }

  async _phoneDial(number, line = this._phoneSelectedLine()) {
    const tabs = this._rt?.tabs;
    if (tabs && !tabs.leader && !await tabs.take()) return;
    if (!this._phone) return;
    const clean = caPhoneNumber(number);
    if (!CA_PHONE_NUMBER_RE.test(clean)) {
      caToast(this.shadowRoot, caT('Bitte eine Nummer eingeben (Ziffern, +, * oder #).'), 'error');
      return;
    }
    if (this._call || this._isConference) {
      caToast(this.shadowRoot, caT('Erst das laufende Gespräch beenden.'), 'error');
      return;
    }
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
    }
    try {
      await this._hass.callWS({ type: 'chatassistant/phone/dialing', station_id: this._stationId, number: clean, line });
    } catch (_err) { /* the call log just lacks the station */ }
    try {
      this._phone.dial(clean, line);
      this._phoneNumber = '';
    } catch (err) {
      const text = { offline: caT('Das Telefon ist gerade nicht verbunden.'), busy: caT('Es läuft schon ein Telefonat.') }[err.message] || caT('Wählen ging nicht.');
      caToast(this.shadowRoot, text, 'error');
    }
  }

  /** Own Xplora quick texts: kept in the HA user profile so every device of the
   *  user sees them; localStorage stays as offline cache and one-time migration. */
  _xploraPhraseStore(owner, connection, storageKey) {
    if (this._xploraPhrases?.owner === owner) return this._xploraPhrases.store;
    const KEY = 'chatassistant_xplora_phrases';
    const clean = (values) => (Array.isArray(values) ? values.filter((value) =>
      typeof value === 'string' && value.trim() && value.length <= 120,
    ).slice(0, 10) : []);
    const localRead = (entityId) => {
      try {
        return clean(JSON.parse(safeGetStorage(`${storageKey}_phrases_${entityId}`, '[]')));
      } catch { return []; }
    };
    const state = { owner, remote: null };
    const ws = (command) => (this._hass?.user?.id === owner && this._hass?.connection === connection
      ? this._hass.callWS(command) : Promise.reject(new Error('unauthorized')));
    const save = () => ws({ type: 'frontend/set_user_data', key: KEY, value: state.remote })
      .catch((err) => console.warn('[ChatAssistant] Kurztexte nicht im Profil gespeichert', err));
    const store = {
      read: (entityId) => (state.remote && Object.hasOwn(state.remote, entityId)
        ? clean(state.remote[entityId]) : localRead(entityId)),
      write: (entityId, values) => {
        const list = clean(values);
        safeSetStorage(`${storageKey}_phrases_${entityId}`, JSON.stringify(list));
        state.remote = { ...(state.remote || {}), [entityId]: list };
        void save();
      },
    };
    this._xploraPhrases = { owner, store };
    ws({ type: 'frontend/get_user_data', key: KEY }).then((result) => {
      const value = result?.value;
      state.remote = value && typeof value === 'object' && !Array.isArray(value) ? { ...value } : {};
      // Migrate texts that so far only lived in this browser.
      let migrated = false;
      const prefix = `${storageKey}_phrases_`;
      try {
        for (let i = 0; i < window.localStorage.length; i += 1) {
          const key = window.localStorage.key(i);
          if (!key?.startsWith(prefix)) continue;
          const entityId = key.slice(prefix.length);
          const local = localRead(entityId);
          const remote = clean(state.remote[entityId]);
          const merged = clean([...new Set([...remote, ...local])]);
          if (merged.length !== remote.length) { state.remote[entityId] = merged; migrated = true; }
        }
      } catch { /* localStorage unavailable */ }
      if (migrated) void save();
      this._xploraChat?.render?.();
    }).catch(() => { state.remote = null; });
    return store;
  }

  _xploraPhoneLines() {
    // The existing telephone module uses shared trunks. A watch chat share does not grant those lines.
    if (!this._hass?.user?.is_admin || !this._phoneEnabled()) return [];
    const config = this._phone.config;
    const ready = Boolean(this._phone.registered && config.connected);
    const lines = this._phoneLines();
    return lines.length ? lines.map((line) => ({
      id: line.id, label: line.label || this._phoneLineLabel(line.id),
      ready: ready && line.registered === true,
    })) : [{ id: '', label: caT('Telefon'), ready: ready && config.registered === true }];
  }

  _phoneRecent() {
    const records = ((this._callLog && this._callLog.records) || []).filter((r) => r.kind === 'phone');
    return records.slice(0, 30).map((r) => {
      const peer = (r.participants || []).find((p) => String(p.id).startsWith('tel:')) || {};
      const number = peer.number || '';
      const known = peer.name && peer.name !== number && peer.name !== 'Unbekannt' && peer.name !== caT('Unbekannt') ? peer.name : '';
      return { id: r.id, name: known || this._phoneLookup(number) || number || caT('Unbekannt'), number, direction: r.direction, status: r.status, started: r.started, talk: r.talk_s || 0, summary: r.summary || '' };
    });
  }

  _phoneTabHtml() {
    const st = this._phoneStatus();
    const keys = [['1', ''], ['2', 'ABC'], ['3', 'DEF'], ['4', 'GHI'], ['5', 'JKL'], ['6', 'MNO'], ['7', 'PQRS'], ['8', 'TUV'], ['9', 'WXYZ'], ['*', ''], ['0', '+'], ['#', '']];
    const ready = Boolean(this._phone && this._phone.registered);
    const statusLabel = { answered: caT('Angenommen'), missed: caT('Verpasst'), declined: caT('Abgelehnt'), no_answer: caT('Nicht erreicht') };
    const recent = this._phoneRecent();
    const canPickContact = typeof navigator !== 'undefined' && navigator.contacts && typeof navigator.contacts.select === 'function';
    const bookCount = (this._phoneContacts || []).length;
    const lines = this._phoneLines();
    const selLine = this._phoneSelectedLine();
    const lineLabel = (l) => `${l.label}${l.registered ? caT(' (Bereit)') : (l.registered === false ? ' (Offline)' : '')}`;
    const selectedLine = lines.find((l) => l.id === selLine);
    const lineSelectorHtml = lines.length >= 2 ? `
        <details class="ph-line-row" id="phLine">
          <summary class="ph-line-summary"><span class="ph-line-lbl"><ha-icon class="ca-i" icon="mdi:phone-settings-outline"></ha-icon> ${caT('Leitung')}</span><span class="ph-line-current">${caEscape(selectedLine ? lineLabel(selectedLine) : '')}</span><ha-icon class="ca-i ph-line-chevron" icon="mdi:chevron-down"></ha-icon></summary>
          <div class="ph-line-menu" role="menu" aria-label="${caT('Leitung auswählen')}">
            ${lines.map((l) => `<button type="button" class="ph-line-option" role="menuitemradio" aria-checked="${l.id === selLine}" data-line-id="${caEscape(l.id)}" data-line-label="${caEscape(lineLabel(l))}"><span class="ph-line-option-text"><span class="ph-line-option-name">${caEscape(l.label)}</span>${l.registered == null ? '' : `<span class="ph-line-option-status">${l.registered ? caT('Bereit') : caT('Offline')}</span>`}</span><ha-icon class="ca-i ph-line-option-check" icon="mdi:check"></ha-icon></button>`).join('')}
          </div>
        </details>` : '';
    return `
      <div class="ca-row phone-status"><div class="indicator ${st.cls}"></div><div class="ca-row-main"><div class="ca-row-name">${caT('Festnetz')}</div><div class="ca-row-sub">${caEscape(st.text)}${bookCount ? caT(' · {0} Kontakte', bookCount) : ''}</div></div>${(this._phoneBook && this._phoneBook.enabled) ? `<button class="ca-icon-btn" id="phRefreshBook" title="${caT('Telefonbuch aktualisieren')}" aria-label="${caT('Telefonbuch aktualisieren')}"><ha-icon icon="mdi:refresh"></ha-icon></button>` : ''}</div>
      ${st.warn ? `<div class="ca-hint" style="margin:6px 0 2px;">${caEscape(st.warn)}</div>` : ''}
      <div class="ph-dial">
        ${lineSelectorHtml}
        <div class="ph-input-row">
          <input id="phNumber" class="ph-input" type="text" autocomplete="off" placeholder="${bookCount ? caT('Nummer oder Name') : caT('Nummer')}" aria-label="${caT('Telefonnummer oder Name aus dem Telefonbuch')}" value="${caEscape(this._phoneNumber || '')}" />
          ${canPickContact ? `<button class="ca-icon-btn" id="phPickContact" title="${caT('Kontakt vom Smartphone wählen')}" aria-label="${caT('Kontakt vom Smartphone wählen')}"><ha-icon icon="mdi:account-box-outline"></ha-icon></button>` : ''}
          <button class="ca-icon-btn" id="phBack" title="${caT('Löschen')}" aria-label="${caT('Letzte Ziffer löschen')}"><ha-icon icon="mdi:backspace-outline"></ha-icon></button>
        </div>
        <div class="ph-input-name" id="phName">${caEscape(this._phoneLookup(this._phoneNumber || ''))}</div>
        <div class="ph-suggest" id="phSuggest">${this._phoneSuggestHtml(this._phoneNumber || '')}</div>
        <div class="ph-keys">${keys.map(([k, l]) => `<button class="ph-key" data-key="${k}" aria-label="${k}">${k}<small>${l}</small></button>`).join('')}</div>
        <div class="ph-dial-actions">
          <button class="ph-call-btn" id="phDial" ${ready ? '' : 'disabled'}><ha-icon icon="mdi:phone"></ha-icon> ${caT('Anrufen')}</button>
          <button class="chip-btn" id="phEcho" ${ready ? '' : 'disabled'} title="${caT('Ruft den Echo-Test der App an: du hörst dich selbst')}"><ha-icon icon="mdi:headset"></ha-icon> ${caT('Echo-Test')}</button>
        </div>
      </div>
      <div class="ca-section-title"><span>${caT('Letzte Festnetz-Anrufe')}</span><span>${recent.length}</span></div>
      <div class="ca-list">
        ${recent.length ? recent.map((r) => {
          const d = new Date(r.started * 1000);
          const icon = r.direction === 'out' ? 'mdi:phone-outgoing' : (r.status === 'answered' ? 'mdi:phone-incoming' : 'mdi:phone-missed');
          return `<div class="ca-row">
            <div class="indicator ${r.status === 'answered' ? '' : (r.status === 'missed' ? 'busy' : 'offline')}"></div>
            <div class="ca-row-main">
              <div class="ca-row-name"><ha-icon class="ca-i" icon="${icon}"></ha-icon> ${caEscape(r.name)}</div>
              <div class="ca-row-sub">${caMsgDayLabel(d)} ${caFmt({ hour: '2-digit', minute: '2-digit' }).format(d)} · ${statusLabel[r.status] || r.status}${r.talk ? ` · ${caDuration(Math.round(r.talk))}` : ''}${r.name !== r.number && r.number ? ` · ${caEscape(r.number)}` : ''}</div>
              ${r.summary ? `<div class="ca-row-sub ph-note"><ha-icon class="ca-i" icon="mdi:account-tie-voice-outline" title="${caT('Telefon-Türsteher')}"></ha-icon> ${caEscape(r.summary)}</div>` : ''}
            </div>
            ${r.number ? `<div class="ca-row-actions"><button class="ca-icon-btn" data-phone-dial="${caEscape(r.number)}" ${ready ? '' : 'disabled'} title="${caT('Zurückrufen')}" aria-label="${caT('{0} anrufen', caEscape(r.name))}"><ha-icon icon="mdi:phone"></ha-icon></button></div>` : ''}
          </div>`;
        }).join('') : `<div class="ca-empty"><ha-icon icon="mdi:phone-classic"></ha-icon><div>${caT('Noch keine Festnetz-Anrufe.')}</div></div>`}
      </div>`;
  }

  _bindPhoneTab(container) {
    const input = container.querySelector('#phNumber');
    if (!input) return;
    const lineSel = container.querySelector('#phLine');
    if (lineSel) {
      const summary = lineSel.querySelector('summary');
      const current = lineSel.querySelector('.ph-line-current');
      const options = [...lineSel.querySelectorAll('.ph-line-option')];
      options.forEach((option) => {
        option.onclick = () => {
          this._phoneSetLine(option.dataset.lineId);
          current.textContent = option.dataset.lineLabel;
          options.forEach((item) => item.setAttribute('aria-checked', String(item === option)));
          lineSel.open = false;
          summary.focus();
        };
      });
      lineSel.onfocusout = (ev) => {
        if (ev.relatedTarget && !lineSel.contains(ev.relatedTarget)) lineSel.open = false;
      };
      const pane = lineSel.closest('.ca-pane');
      if (pane) pane.onpointerdown = (ev) => {
        if (!lineSel.contains(ev.target)) lineSel.open = false;
      };
      lineSel.onkeydown = (ev) => {
        if (ev.key === 'Escape' && lineSel.open) {
          ev.preventDefault();
          lineSel.open = false;
          summary.focus();
        } else if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(ev.key)) {
          ev.preventDefault();
          lineSel.open = true;
          const index = options.indexOf(ev.target);
          const next = ev.key === 'Home' ? 0 : ev.key === 'End' ? options.length - 1
            : index < 0 ? options.findIndex((item) => item.getAttribute('aria-checked') === 'true')
              : (index + (ev.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
          options[Math.max(0, next)].focus();
        }
      };
    }
    if (!this._phoneContactsAt) this._phoneLoadContacts().then(() => { if (this._currentTab === 'phone' && !this._call) this._updateView(); });
    else this._phoneLoadContacts();
    const suggest = container.querySelector('#phSuggest');
    const nameEl = container.querySelector('#phName');
    // Typed a name: Enter / Anrufen takes the first hit
    const target = () => {
      const value = input.value;
      if (CA_PHONE_NUMBER_RE.test(caPhoneNumber(value))) return value;
      const hit = this._phoneSearch(value)[0];
      return hit ? hit.number : value;
    };
    const bindSuggest = () => {
      if (!suggest) return;
      suggest.querySelectorAll('[data-phone-pick]').forEach((row) => {
        const pick = () => { input.value = row.dataset.phonePick; changed(); };
        row.onclick = (ev) => { if (!ev.target.closest('[data-phone-dial]')) pick(); };
        row.onkeydown = (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); pick(); } };
      });
      suggest.querySelectorAll('[data-phone-dial]').forEach((b) => { b.onclick = (ev) => { ev.stopPropagation(); this._phoneDial(b.dataset.phoneDial); }; });
    };
    const changed = () => {
      this._phoneNumber = input.value;
      if (nameEl) nameEl.textContent = this._phoneLookup(input.value);
      if (suggest) {
        const exact = Boolean(this._phoneLookup(input.value)) && CA_PHONE_NUMBER_RE.test(caPhoneNumber(input.value));
        suggest.innerHTML = exact ? '' : this._phoneSuggestHtml(input.value);
        bindSuggest();
      }
    };
    bindSuggest();
    input.oninput = changed;
    input.onkeydown = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); this._phoneDial(target()); } };
    container.querySelectorAll('[data-key]').forEach((b) => {
      b.onclick = () => { input.value += b.dataset.key; changed(); };
    });
    const back = container.querySelector('#phBack');
    if (back) back.onclick = () => { input.value = input.value.slice(0, -1); changed(); };
    const pickContactBtn = container.querySelector('#phPickContact');
    if (pickContactBtn && navigator.contacts && navigator.contacts.select) {
      pickContactBtn.onclick = async () => {
        try {
          const picks = await navigator.contacts.select(['name', 'tel'], { multiple: false });
          const picked = picks && picks[0];
          const tel = picked && picked.tel && picked.tel[0];
          if (!tel) {
            caToast(this.shadowRoot, caT('Im gewählten Kontakt war keine Rufnummer.'), 'info');
            return;
          }
          const clean = caPhoneNumber(tel);
          const cname = (picked.name && picked.name[0]) || '';
          if (cname) {
            if (!this._phonePickedNames) this._phonePickedNames = new Map();
            const k = caPhoneKey(clean);
            if (k) this._phonePickedNames.set(k, cname);
          }
          input.value = clean;
          changed();
        } catch (err) {
          if (err && err.name !== 'AbortError') {
            caToast(this.shadowRoot, caT('Kontakt konnte nicht übernommen werden.'), 'error');
          }
        }
      };
    }
    const refreshBookBtn = container.querySelector('#phRefreshBook');
    if (refreshBookBtn) {
      refreshBookBtn.onclick = async () => {
        refreshBookBtn.disabled = true;
        try {
          if (this._phone && !this._phone.registered && !this._phone.call) {
            this._phone.reconnect();
          }
          await this._hass.callWS({ type: 'chatassistant/phone/contacts_refresh' }).catch(() => null);
          await this._phoneLoadContacts(true);
          this._updateView();
        } finally {
          refreshBookBtn.disabled = false;
        }
      };
    }
    const dial = container.querySelector('#phDial');
    if (dial) dial.onclick = () => this._phoneDial(target());
    const echo = container.querySelector('#phEcho');
    if (echo) echo.onclick = () => this._phoneDial((this._phone.config && this._phone.config.echo_test) || '*43');
    container.querySelectorAll('.ca-list [data-phone-dial]').forEach((b) => { b.onclick = () => this._phoneDial(b.dataset.phoneDial); });
  }

  /** "Zurückrufen" in the missed landline push opens ?ca_dial=<number>. */
  _handleDialLink() {
    let params;
    try {
      params = new URLSearchParams(window.location.search);
    } catch (_err) {
      return;
    }
    const number = caPhoneNumber(params.get('ca_dial'));
    if (!number) return;
    params.delete('ca_dial');
    const rest = params.toString();
    try {
      window.history.replaceState(window.history.state, '', window.location.pathname + (rest ? `?${rest}` : '') + window.location.hash);
    } catch (_err) { /* harmless */ }
    if (!CA_PHONE_NUMBER_RE.test(number)) return;
    // Prefilled, not dialled: one tap on "Anrufen" calls back
    this._phoneNumber = number;
    this._currentTab = 'phone';
    if (!this._call) this._updateView();
  }

