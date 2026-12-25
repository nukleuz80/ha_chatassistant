  _globalRingOptions() {
    return [
      ['doorbell', caT('Türklingel'), this._may('cameras')],
      ['call', caT('Anrufe im Haus & von Freunden'), this._may('calls'), caT('Anrufe')],
      ['phone', caT('Festnetz'), this._may('phone') && Boolean(this._phoneTabShown || this._rt?.tabs?.phoneEnabled)],
      ['conference', caT('Hauskonferenz / Rundruf'), this._may('calls'), caT('Hauskonferenz')],
      ['messages', caT('Neue Nachrichten'), this._may('chat', 'messenger', 'xplora')],
    ];
  }

  _globalRingSummary(prefs) {
    if (!prefs.enabled || this._rt?.globalAllowed === false) return caT('Aus');
    const active = this._globalRingOptions()
      .filter(([kind, , available]) => available && prefs[kind])
      .map(([, label, , short = label]) => short);
    return active.length ? caT('An – {0}', active.join(', ')) : caT('An');
  }

  _ringStyleDescription() {
    return caRingStyle() === 'full'
      ? caT('Vollbild – der Anruf deckt die Seite ab, bis du reagierst')
      : caT('Kleine Karte oben rechts – die Seite bleibt bedienbar');
  }

  _systemCheckRows() {
    const saver = safeGetStorage(CA_CAMERA_SAVER_KEY, '') === '1';
    let open;
    try { open = JSON.parse(safeGetStorage('chatassistant_system_check', 'null'))?.open; } catch { /* damaged: no hint */ }
    const hint = open?.calls === true || open?.device === true;
    return `
        <div class="ca-set-row">
          <ha-icon icon="mdi:stethoscope"></ha-icon>
          <div class="ca-set-text"><div>${caT('Systemcheck')}${hint ? ' <span class="ca-check-dot" aria-hidden="true"></span>' : ''}</div><small>${hint ? caT('Es gibt Vorschläge für dieses Gerät') : caT('Kamera, Verbindung und Freigaben dieses Geräts prüfen')}</small></div>
          <button type="button" class="chip-btn" id="btnSystemCheck" aria-haspopup="dialog">${caT('Öffnen')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:video-outline"></ha-icon>
          <div class="ca-set-text"><div id="cameraSaverLabel">${caT('Sparsames Kamerabild')}</div><small>${saver ? caT('An – Videoanrufe mit 640 × 360 und 15 Bildern pro Sekunde, gilt ab dem nächsten Anruf') : caT('Aus – Videoanrufe mit 1280 × 720')}</small></div>
          <button type="button" class="chip-btn ${saver ? 'dnd-active' : ''}" id="btnCameraSaver" aria-pressed="${saver}" aria-describedby="cameraSaverLabel">${saver ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>`;
  }

  // Settings in sub-tabs (07.12.2026): all panels are rendered, the tab bar
  // only shows one, so every button handler keeps finding its element
  _settingsTabHtml(remoteStations) {
    const remote = remoteStations[0];
    const tabs = [
      { id: 'device', icon: 'mdi:cellphone-cog', label: caT('Gerät') },
      { id: 'calls', icon: 'mdi:phone-ring-outline', label: caT('Anrufe & Ton') },
      ...(this._may('calls') ? [{ id: 'remote', icon: 'mdi:account-network-outline', label: caT('Freunde & Remote') }] : []),
      { id: 'privacy', icon: 'mdi:shield-account-outline', label: caT('Datenschutz') },
    ];
    if (this._hass?.user?.is_admin) {
      tabs.push({ id: 'door', icon: 'mdi:doorbell', label: caT('Türklingel') });
    }
    if (this._isPreviewMode() || !caAccess.get(this._hass)) tabs.push({ id: 'help', icon: 'mdi:help-circle-outline', label: caT('Hilfe & Kontakt') });
    const contact = (url, icon, title, description) => url ? `
      <div class="ca-set-row">
        <ha-icon icon="${icon}"></ha-icon>
        <div class="ca-set-text"><div>${title}</div><small>${description}</small></div>
        <a class="chip-btn" href="${caEscape(url)}" target="_blank" rel="noopener noreferrer" aria-label="${caT('Öffnen')} · ${description}">${caT('Öffnen')}</a>
      </div>` : '';
    let cur = safeGetStorage(CA_SETTINGS_TAB_KEY, 'device');
    if (!tabs.some((t) => t.id === cur)) cur = 'device';
    const panel = (id, html) => `<div class="ca-set-panel" id="setPanel-${id}" role="tabpanel" aria-labelledby="setTab-${id}" ${cur === id ? '' : 'hidden'}>${html}</div>`;
    const reachability = caGlobalReachability(this._stationId);
    const globalAllowed = this._rt?.globalAllowed !== false;
    const ringOptions = this._globalRingOptions();
    return `
      <div class="ca-subtabs" role="tablist" aria-label="${caT('Einstellungen')}">
        ${tabs.map((t) => `<button type="button" class="ca-subtab ${cur === t.id ? 'active' : ''}" id="setTab-${t.id}" role="tab" data-set-tab="${t.id}" aria-selected="${cur === t.id}" aria-controls="setPanel-${t.id}" tabindex="${cur === t.id ? '0' : '-1'}"><ha-icon icon="${t.icon}"></ha-icon><span>${caEscape(t.label)}</span></button>`).join('')}
      </div>
      ${this._hass?.user?.is_admin ? panel('door', `
        <h3>${caT('Türassistent')} ${caExperimentalBadge()}</h3>
        <div id="doorStatus" role="status"></div>
        <div class="ca-set-group">
          <div class="ca-set-row">
            <ha-icon icon="mdi:doorbell-video"></ha-icon>
            <div class="ca-set-text"><div>${caT('Türklingel mit Kamera')}</div><small>${caT('Kamera, Klingelknopf und Türöffner in vier Schritten')}</small></div>
            <button type="button" class="chip-btn" id="btnDoorbellSetup">${caT('Einrichten')}</button>
          </div>
          <div class="ca-set-row">
            <ha-icon icon="mdi:qrcode"></ha-icon>
            <div class="ca-set-text"><div>${caT('QR-Klingel')}</div><small>${caT('Besucher scannen ein Schild und klingeln ohne App und Konto')}</small></div>
            <button type="button" class="chip-btn" id="btnDoorSigns">${caT('Einrichten')}</button>
          </div>
        </div>
      `) : ''}
      ${panel('device', `
      <div class="ca-set-group">
        <div class="ca-set-row">
          <ha-icon icon="mdi:map-marker-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Name')}</div><small>${this._escape(this._stationName)}</small></div>
          <button class="chip-btn" id="btnRenameSettings">${caT('Ändern')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="${this._presenceIcon(this._presence)}"></ha-icon>
          <div class="ca-set-text"><div>${caT('Präsenzstatus (Dieses Gerät)')}</div><small>${this._escape(this._presenceLabel(this._presence))}${this._presenceUntil ? ` ${caUntilLabel(this._presenceUntil)}` : ''}</small></div>
          <button class="chip-btn" id="btnPresenceSettings">${caT('Ändern')}</button>
        </div>
        ${this._hass && this._hass.user && this._hass.user.is_admin ? `
          <div class="ca-set-row">
            <ha-icon icon="${this._presenceIcon(this._hubPresence)}"></ha-icon>
            <div class="ca-set-text"><div>${caT('Präsenzstatus nach außen (Hub)')}</div><small>${this._escape(this._presenceLabel(this._hubPresence))}${this._hubPresenceUntil ? ` ${caUntilLabel(this._hubPresenceUntil)}` : ''}</small></div>
            <button class="chip-btn" id="btnHubPresenceSettings">${caT('Ändern')}</button>
          </div>` : ''}
        <div class="ca-set-row">
          <ha-icon icon="${this._isDnd ? 'mdi:bell-sleep' : 'mdi:bell-ring-outline'}"></ha-icon>
          <div class="ca-set-text"><div>${caT('Nicht stören')}</div><small>${this._isDnd ? caT('An {0} – Anrufe erreichen dieses Gerät nicht', caUntilLabel(this._dndUntil)) : caT('Aus')}</small></div>
          <button class="chip-btn ${this._isDnd ? 'dnd-active' : ''}" id="btnDndSettings" aria-pressed="${this._isDnd}">${this._isDnd ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="${this._quiet ? 'mdi:bell-off-outline' : 'mdi:bell-outline'}"></ha-icon>
          <div class="ca-set-text"><div>${caT('Lautlos')}</div><small>${this._quiet ? caT('An {0} – Anrufe kommen ohne Ton an', caUntilLabel(this._quietUntil)) : caT('Aus – Anrufe klingeln, Echo sagt an, Push mit Ton')}</small></div>
          <button class="chip-btn ${this._quiet ? 'dnd-active' : ''}" id="btnQuietSettings" aria-pressed="${this._quiet}">${this._quiet ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        ${this._hass?.user?.is_admin && this._hass.config?.components?.includes('browser_mod') ? `
          <div class="ca-set-row">
            <ha-icon icon="mdi:tablet-dashboard"></ha-icon>
            <div class="ca-set-text"><div>${caT('Wandtablet aufwecken')}</div><small>${caT('Bildschirm an und ChatAssistant öffnen, wenn es klingelt (Browser Mod)')}</small></div>
            <button type="button" class="chip-btn" id="btnTabletWake" aria-haspopup="dialog">${caT('Einrichten')}</button>
          </div>` : ''}
        <div class="ca-set-row">
          <ha-icon icon="mdi:tab"></ha-icon>
          <div class="ca-set-text"><div>${caT('Navigation anpassen')}</div><small id="navSummary">${this._navSummary()}</small></div>
          <button type="button" class="chip-btn" id="btnNavSettings" aria-haspopup="dialog" aria-label="${caT('Navigation anpassen')}">${caT('Anpassen')}</button>
        </div>
        ${this._may('calls') ? this._systemCheckRows() : ''}
        <div class="ca-set-row">
          <ha-icon icon="mdi:numeric-1-circle-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Ungelesene Nachrichten in der Seitenleiste')}</div><small>${caT('Zahl am ChatAssistant-Eintrag, aus allen Chats')}</small></div>
          <button type="button" class="chip-btn ${caSidebarUnread.enabled ? 'dnd-active' : ''}" id="btnSidebarUnread" aria-pressed="${caSidebarUnread.enabled}">${caSidebarUnread.enabled ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
      </div>`)}
      ${panel('calls', `
      <div class="ca-set-group">
        <div class="ca-set-row">
          <ha-icon icon="mdi:tune-vertical"></ha-icon>
          <div class="ca-set-text"><div>${caT('Mikrofon & Ton')}</div><small>${caT('Klingeltöne, Echo- und Rauschunterdrückung, Mikrofontest')}</small></div>
          <button class="chip-btn" id="btnOpenAudioModal">${caT('Öffnen')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:monitor-dashboard"></ha-icon>
          <div class="ca-set-text"><div id="globalRingLabel">${caT('Auf allen HA-Seiten')}</div><small id="globalRingSummary">${caEscape(this._globalRingSummary(reachability))}</small></div>
          <button class="chip-btn" id="btnOpenGlobalRing" aria-haspopup="dialog" aria-labelledby="btnOpenGlobalRing globalRingLabel" aria-describedby="globalRingSummary">${caT('Öffnen')}</button>
        </div>
        <dialog class="modal-box" id="globalRingDialog" aria-labelledby="globalReachabilityTitle">
          <div class="modal-title">
            <span id="globalReachabilityTitle"><ha-icon class="ca-i" icon="mdi:monitor-dashboard"></ha-icon> ${caT('Auf allen HA-Seiten')}</span>
            <button id="btnCloseGlobalRing" class="modal-close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
          <div class="ca-set-group">
            <label class="ca-set-row ca-reachability-label">
              <input type="checkbox" data-global-ring="enabled" ${reachability.enabled ? 'checked' : ''} ${globalAllowed ? '' : 'disabled'}>
              <span class="ca-set-text">${caT('Auf diesem Gerät einschalten')}</span>
            </label>
            <fieldset class="ca-reachability" id="globalRingOptions" aria-labelledby="globalReachabilityTitle" ${reachability.enabled && globalAllowed ? '' : 'disabled'}>
              ${ringOptions.map(([kind, label, available]) => `
                <label class="ca-set-row ca-reachability-label">
                  <input type="checkbox" data-global-ring="${kind}" ${available && reachability[kind] ? 'checked' : ''} ${available ? '' : 'disabled'}>
                  <span class="ca-set-text">${caEscape(label)}</span>
                </label>`).join('')}
            </fieldset>
            <div class="ca-set-row">
              <ha-icon icon="mdi:phone-ring-outline"></ha-icon>
              <div class="ca-set-text"><div>${caT('Anruf auf anderen Seiten')}</div><small id="ringStyleDescription">${this._ringStyleDescription()}</small></div>
              <button class="chip-btn" id="btnRingStyle">${caRingStyle() === 'full' ? caT('Kleine Karte') : caT('Vollbild')}</button>
            </div>
          </div>
        </dialog>
        <div class="ca-set-row">
          <ha-icon icon="mdi:account-circle-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Profilbild beim Anruf')}</div><small>${caRingPhotoEnabled() ? caT('An – das Bild der HA-Person des Anrufers, sonst Initialen') : caT('Aus – immer Initialen')}</small></div>
          <button class="chip-btn ${caRingPhotoEnabled() ? 'dnd-active' : ''}" id="btnRingPhoto" aria-pressed="${caRingPhotoEnabled()}">${caRingPhotoEnabled() ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        ${this._may('calls') ? `<div class="ca-set-row">
          <ha-icon icon="mdi:account-voice"></ha-icon>
          <div class="ca-set-text"><div>${caT('Transkription testen')}</div><small>${caT('Sprechen oder tippen, zwischen bis zu 3 Personen wechseln und als Protokoll speichern')}</small></div>
          <button class="chip-btn" id="btnTxTest">${caT('Öffnen')}</button>
        </div>` : ''}
      </div>`)}
      ${panel('remote', `
      <div class="ca-set-group">
        <div class="ca-set-row">
          <ha-icon icon="mdi:shield-key-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Raum-Code')}</div><small>${this._roomId ? `${this._escape(this._roomName || caT('Kumpel'))} · ${this._roomPartnerOnline ? caT('verbunden') : (this._roomRelayBroken ? caT('Vermittlung gestört') : caT('wartet'))}` : caT('Mit Freunden über einen gemeinsamen Code verbinden')}</small></div>
          <button class="chip-btn" id="btnOpenRoomModal">${this._roomId ? caT('Verwalten') : caT('Einrichten')}</button>
        </div>
        ${remote ? `
          <div class="ca-set-row">
            <ha-icon icon="mdi:web"></ha-icon>
            <div class="ca-set-text"><div>${this._escape(remote.name)}</div><small>${this._escape(this._stationState(remote).text)}</small></div>
            <button class="chip-btn" id="btnPingRemote">${caT('Prüfen')}</button>
          </div>
        ` : `
          <div class="ca-set-row">
            <ha-icon icon="mdi:web"></ha-icon>
            <div class="ca-set-text"><div>${caT('Kumpel über Home Assistant')}</div><small>${caT('Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren')}</small></div>
          </div>
        `}
      </div>
      ${this._myAddressesHtml()}`)}
      ${panel('privacy', `
      <div class="ca-set-group">
        <div class="ca-set-row">
          <ha-icon icon="mdi:shield-account-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('🛡️ Datenschutz & Transparenz')}</div><small>${caT('Aktive Dienste, Speicherfristen & DSGVO-Datenexport')}</small></div>
          <button class="chip-btn" id="btnOpenPrivacyModal">${caT('Öffnen')}</button>
        </div>
        ${this._hass && this._hass.user && this._hass.user.is_admin ? `
          <div class="ca-set-row">
            <ha-icon icon="mdi:cog-transfer-outline"></ha-icon>
            <div class="ca-set-text"><div>${caT('Einstellungen der Integration')}</div><small>${caT('Für alle Geräte: Messenger, Festnetz, Türklingel, KI, Fernverbindung')}</small></div>
            <button class="chip-btn" id="btnOpenIntegration">${caT('Öffnen')}</button>
          </div>` : ''}
      </div>`)}
      ${panel('help', `
      <div class="ca-set-group">
        ${this._hass?.user?.is_admin ? `
          <div class="ca-set-row">
            <ha-icon icon="mdi:bug-outline"></ha-icon>
            <div class="ca-set-text"><div>${caT('Fehler melden')}</div><small>${caT('Bericht vor dem Teilen prüfen und bearbeiten')}</small></div>
            <button type="button" class="chip-btn" id="btnErrorReport">${caT('Fehler melden')}</button>
          </div>` : ''}
        ${contact(CA_COMMUNITY_LINKS.github, 'mdi:github', caT('Idee / Frage auf GitHub'), caT('Neues Issue in ChatAssistant'))}
        ${contact(CA_COMMUNITY_LINKS.matrix, 'mdi:matrix', caT('Matrix-Gruppe'), caT('Matrix-Raum beitreten'))}
        ${contact(CA_COMMUNITY_LINKS.discord, 'mdi:discord', caT('Discord'), caT('Discord-Server beitreten'))}
      </div>`)}`;
  }

  // ---------- Own addresses (v2.28.0) ----------
  // Nabu Casa, Tailscale, Cloudflare, DuckDNS … of this Home Assistant. Only
  // its own users see them; nothing goes to partners or friends.
  _myAddressesHtml() {
    if (!this._hass || !this._hass.user || !this._hass.user.is_admin) return '';
    if (this._myAddresses === undefined || this._myAddresses === null) this._loadMyAddresses();
    const KIND = {
      nabu_casa: ['mdi:cloud-outline', caT('Nabu Casa')],
      tailscale: ['mdi:vpn', caT('Tailscale')],
      cloudflare: ['mdi:cloud-lock-outline', caT('Cloudflare-Tunnel')],
      duckdns: ['mdi:dns-outline', 'DuckDNS'],
      custom: ['mdi:link-variant', caT('Eigene Adresse')],
      local: ['mdi:home-outline', caT('Im Heimnetz')],
    };
    const SOURCE = { manual: caT('selbst eingetragen'), external_url: caT('aus den Netzwerk-Einstellungen') };
    const list = Array.isArray(this._myAddresses) ? this._myAddresses : null;
    let rows;
    if (!list) {
      rows = `<div class="ca-set-row"><ha-icon icon="mdi:magnify"></ha-icon><div class="ca-set-text"><div>${caT('Adressen werden gesucht …')}</div></div></div>`;
    } else if (!list.length) {
      rows = `<div class="ca-set-row"><ha-icon icon="mdi:link-off"></ha-icon><div class="ca-set-text"><div>${caT('Keine Adresse gefunden')}</div><small>${caT('Eigene Adressen unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Remote eintragen')}</small></div></div>`;
    } else {
      rows = list.map((a, i) => {
        const [icon, label] = KIND[a.kind] || KIND.custom;
        const extra = SOURCE[a.source] ? ` · ${SOURCE[a.source]}` : '';
        return `
          <div class="ca-set-row">
            <ha-icon icon="${icon}"></ha-icon>
            <div class="ca-set-text"><div>${this._escape(label)}<span class="ca-addr-src">${this._escape(extra)}</span></div><small class="mono ca-addr-url">${this._escape(a.url)}</small></div>
            <button class="chip-btn" data-copy-addr="${i}" aria-label="${caT('{0} kopieren', this._escape(label))}">${caT('Kopieren')}</button>
          </div>`;
      }).join('');
    }
    return `
      <div class="ca-section-title"><span>${caT('Deine Adressen')}</span><small class="ca-addr-note"><ha-icon icon="mdi:eye-lock-outline"></ha-icon> ${caT('nur für dich sichtbar')}</small></div>
      <div class="ca-set-group" id="myAddresses">${rows}</div>`;
  }

  async _loadMyAddresses() {
    if (!this._hass || !this._hass.user || !this._hass.user.is_admin) return;
    if (this._myAddressesLoading || !this._hass || !this._hass.connection) return;
    this._myAddressesLoading = true;
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: 'chatassistant/my_addresses' });
      this._myAddresses = (res && res.addresses) || [];
    } catch (err) {
      if (!err || err.code !== 'unauthorized') {
        console.warn('[ChatAssistant] Addresses not available');
      }
      this._myAddresses = this._myNabuUrl ? [{ kind: 'nabu_casa', source: '', url: this._myNabuUrl }] : [];
    } finally {
      this._myAddressesLoading = false;
    }
    const box = this.shadowRoot && this.shadowRoot.getElementById('myAddresses');
    if (box) {
      const tpl = document.createElement('template');
      tpl.innerHTML = this._myAddressesHtml();
      const fresh = tpl.content.getElementById('myAddresses');
      if (fresh) box.replaceWith(fresh);
      this._bindMyAddresses();
    }
  }

  _bindMyAddresses() {
    this.shadowRoot.querySelectorAll('[data-copy-addr]').forEach((btn) => {
      btn.onclick = () => {
        const a = (this._myAddresses || [])[Number(btn.dataset.copyAddr)];
        if (a) caCopy(this.shadowRoot, a.url, caT('Adresse'));
      };
    });
  }

