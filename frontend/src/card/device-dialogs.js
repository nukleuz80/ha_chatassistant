  async _openDoorSign(view) {
    try {
      (await caDoorSign())[view]({
        hass: () => this._hass,
        german: caIsGerman(),
        stations: () => [{ station_id: this._stationId, name: this._stationName }, ...this._stations.filter((s) => !s.is_remote)],
      });
    } catch {
      caToast(this.shadowRoot, caT('Die QR-Klingel konnte nicht geladen werden.'), 'error');
    }
  }

  async _openSystemCheck() {
    try {
      const { openCheck } = await caSystemCheck();
      await openCheck({
        german: caIsGerman(),
        saver: {
          get: () => safeGetStorage(CA_CAMERA_SAVER_KEY, '') === '1',
          set: (on) => safeSetStorage(CA_CAMERA_SAVER_KEY, on ? '1' : '0'),
        },
        battery: caBabyStart(this) ? () => caBattery(this._hass, caBabyBatterySensor(this)) : undefined,
        inCall: () => Boolean(this._webrtc?._localStream || this._webrtc?._peers.size || this._babyphoneController().session),
        ask: async (kind) => {
          try {
            (await caCapture({ [kind]: true })).getTracks().forEach((track) => track.stop());
            return true;
          } catch { return false; }
        },
        changed: () => { if (this.shadowRoot.getElementById('btnSystemCheck')) this._updateView(); },
      });
    } catch {
      caToast(this.shadowRoot, caT('Der Systemcheck konnte nicht geladen werden.'), 'error');
    }
  }

  async _openDoorbellSetup() {
    try {
      const { openSetup } = await import(`/chatassistant_card/doorbell-setup.mjs?v=${encodeURIComponent(CA_VERSION)}`);
      void openSetup({
        hass: () => this._hass, german: caIsGerman(), toast: (text) => caToast(this.shadowRoot, text, 'success'),
      });
    } catch {
      caToast(this.shadowRoot, caT('Die Einrichtung konnte nicht geladen werden.'), 'error');
    }
  }

  /** Which wall tablet Browser Mod wakes for calls to this station (administrators). */
  async _openTabletWake() {
    const station_id = this._stationId;
    let data;
    try {
      data = await this._hass.callWS({ type: 'chatassistant/tablet_wake/get', station_id });
    } catch {
      caToast(this.shadowRoot, caT('Die Einstellung konnte nicht geladen werden.'), 'error');
      return;
    }
    // Browser Mod knows which browser this is.
    const own = window.browser_mod?.browserID;
    const names = { ...data.browsers };
    if (data.browser) names[data.browser] ??= data.browser;
    const chosen = data.browser || (own in names ? own : '');
    const content = document.createElement('div');
    content.innerHTML = `
      <label for="tabletWakeBrowser">${caT('Tablet')}</label>
        <select id="tabletWakeBrowser">
          <option value="">${caT('Nicht aufwecken')}</option>
          ${Object.entries(names).sort((a, b) => a[1].localeCompare(b[1])).map(([id, name]) => `<option value="${caEscape(id)}" ${id === chosen ? 'selected' : ''}>${caEscape(id === own ? caT('{0} (dieses Gerät)', name) : name)}</option>`).join('')}
        </select>
      <label style="display:flex;align-items:center;gap:10px;min-height:44px;margin-top:8px">
        <input type="checkbox" id="tabletWakeBack" style="flex:none;width:20px;height:20px;margin:0" ${data.back ? 'checked' : ''}>
        <span>${caT('Danach zur vorherigen Seite zurück (gilt für alle Tablets)')}</span></label>
      ${Object.keys(data.browsers).length ? '' : `<p>${caT('Browser Mod kennt noch keinen Browser. Registriere das Tablet zuerst dort.')}</p>`}`;
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Wandtablet aufwecken'),
      message: caT('Bei Anruf und Türklingel geht der Bildschirm an und ChatAssistant öffnet sich. Beim Speichern lädt ChatAssistant kurz neu, laufende Gespräche enden.'),
      content, confirmText: caT('Speichern'),
    });
    if (!ok) return;
    try {
      await this._hass.callWS({
        type: 'chatassistant/tablet_wake/save', station_id,
        browser: content.querySelector('#tabletWakeBrowser').value,
        back: content.querySelector('#tabletWakeBack').checked,
      });
      caToast(this.shadowRoot, caT('Gespeichert.'), 'success');
    } catch {
      caToast(this.shadowRoot, caT('Speichern fehlgeschlagen.'), 'error');
    }
  }

