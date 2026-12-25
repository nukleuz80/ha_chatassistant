  _privacyModalHtml() {
    const ov = this._privacyOverview;
    const iceLabels = {
      no_google: caT('Ohne Google STUN (nur Cloudflare & HA-TURN)'),
      local_or_own_turn: caT('Nur lokales LAN & eigener TURN (kein öffentliches STUN)'),
      all: caT('Alle STUN/TURN-Server (inkl. Google STUN)'),
    };
    const ret = (ov && ov.retention) || {};
    const tog = (ov && ov.privacy_toggles) || {};
    const svcs = (ov && ov.external_services) || [];
    const days = (v) => (v === 0 ? caT('Unbegrenzt') : caT('{0} Tage', v));
    return `
      <div class="modal-backdrop" id="privacyModalBackdrop">
        <div class="modal-box">
          <div class="modal-title">
            <span><ha-icon class="ca-i" icon="mdi:shield-account-outline"></ha-icon> ${caT('Datenschutz & Transparenz')}</span>
            <button id="btnClosePrivacyModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
          <div class="modal-desc">
            ${caT('Übersicht der aktiven Dienste, Löschfristen und DSGVO-Rechte auf dieser Home-Assistant-Instanz (ohne Klartext-URLs).')}
          </div>
          ${!ov ? `
            <div class="ca-empty" style="padding: 18px;"><ha-icon icon="mdi:timer-sand"></ha-icon><div>${caT('Lädt Übersicht …')}</div></div>
          ` : `
            <div class="ca-dev-box">
              <div class="dsp-label"><ha-icon class="ca-i" icon="mdi:clock-outline"></ha-icon> ${caT('Speicherfristen & Automatik')}</div>
              <div style="font-size: 0.78rem; color: var(--ca-subtext); line-height: 1.55;">
                ${caT('• WebRTC ICE/STUN:')} <b>${this._escape(iceLabels[ov.ice_privacy_mode] || ov.ice_privacy_mode)}</b><br>
                ${caT('• Präsenz (Hub / Abwesend):')} <b>${this._escape(ov.presence_mode || 'online')}</b> (${this._escape(ov.away_behavior || 'ring_silent')})<br>
                ${caT('• Anrufbuch:')} <b>${days(ret.call_log_days ?? 90)}</b> ${caT('· Schnappschüsse:')} <b>${days(ret.snapshot_retention_days ?? 14)}</b> ${caT('· Protokolle:')} <b>${days(ret.transcript_retention_days ?? 30)}</b><br>
                ${caT('• Auto-Schnappschuss:')} <b>${ret.auto_snapshot_on_call ? caT('An') : caT('Aus')}</b> ${caT('· Lesebestätigungen:')} <b>${tog.messenger_send_read_receipts ? caT('An') : caT('Aus')}</b> ${caT('· Sensor-Schutz:')} <b>${tog.summary_sensor_privacy ? caT('An') : caT('Aus')}</b> ${caT('· Anonymisierte Hinweise:')} <b>${tog.anonymize_notifications ? caT('An') : caT('Aus')}</b>
              </div>
            </div>
            <div class="ca-dev-box">
              <div class="dsp-label"><ha-icon class="ca-i" icon="mdi:server-network-outline"></ha-icon> ${caT('Aktive Verbindungen & Module')}</div>
              <div style="font-size: 0.78rem; color: var(--ca-subtext); line-height: 1.55;">
                ${svcs.map((s) => `• <b>${this._escape(s.name)}</b>: ${s.active ? caT('Aktiv') : caT('Aus')}${s.providers && s.providers.length ? ` (${this._escape(s.providers.join(', '))})` : ''}${s.friend_count != null ? caT(' · {0} Kontakte (URLs verschlüsselt)', s.friend_count) : ''}`).join('<br>')}
              </div>
            </div>
          `}
          <div style="display: flex; flex-direction: column; gap: 8px; margin-top: 4px;">
            <button id="btnExportMyData" class="btn-success" style="width: 100%; justify-content: center; font-size: 0.82rem;">
              <ha-icon icon="mdi:download-outline"></ha-icon> ${caT('Meine Daten herunterladen (DSGVO Art. 15)')}
            </button>
            ${this._hass && this._hass.user && this._hass.user.is_admin ? `
              <button id="btnDownloadDiagnostics" class="chip-btn" style="width: 100%; justify-content: center; font-size: 0.8rem;">
                <ha-icon icon="mdi:bug-check-outline"></ha-icon> ${caT('Diagnose-Paket (anonymisiert) herunterladen')}
              </button>
            ` : ''}
            <button id="btnClearLocalData" class="chip-btn" style="width: 100%; justify-content: center; font-size: 0.8rem; color: var(--ca-amber-text);">
              <ha-icon icon="mdi:delete-sweep-outline"></ha-icon> ${caT('Lokale Gerätedaten (Browser) löschen')}
            </button>
          </div>
          <div style="font-size: 0.72rem; color: var(--ca-subtext); margin-top: 6px; text-align: center;">
            ${caT('Administratoren können Speicherfristen & STUN/TURN unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Datenschutz anpassen.')}
          </div>
        </div>
      </div>`;
  }

  async _loadPrivacyOverview() {
    if (!this._hass) return;
    try {
      this._privacyOverview = await this._hass.callWS({ type: 'chatassistant/privacy/overview' });
    } catch (err) {
      this._privacyOverview = { error: true, retention: {}, privacy_toggles: {}, external_services: [] };
    }
    if (this._isPrivacyModalOpen) this._updateView();
  }

  _bindPrivacyModal() {
    const closeBtn = this.shadowRoot.getElementById('btnClosePrivacyModal');
    if (closeBtn) closeBtn.onclick = () => { this._isPrivacyModalOpen = false; this._updateView(); };
    const backdrop = this.shadowRoot.getElementById('privacyModalBackdrop');
    if (backdrop) {
      backdrop.onclick = (e) => {
        if (e.target === backdrop) { this._isPrivacyModalOpen = false; this._updateView(); }
      };
    }
    const exportBtn = this.shadowRoot.getElementById('btnExportMyData');
    if (exportBtn) {
      exportBtn.onclick = async () => {
        if (!this._hass) return;
        exportBtn.disabled = true;
        try {
          const data = await this._hass.callWS({ type: 'chatassistant/privacy/export_my_data' });
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `chatassistant-dsgvo-export-${new Date().toISOString().slice(0, 10)}.json`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
          caToast(this.shadowRoot, caT('DSGVO-Datenexport heruntergeladen.'), 'success', 3500);
        } catch (err) {
          caToast(this.shadowRoot, caT('Export fehlgeschlagen.'), 'error');
        } finally {
          exportBtn.disabled = false;
        }
      };
    }
    const diagBtn = this.shadowRoot.getElementById('btnDownloadDiagnostics');
    if (diagBtn) {
      diagBtn.onclick = async () => {
        if (!this._hass) return;
        diagBtn.disabled = true;
        try {
          const data = await this._hass.callWS({ type: 'chatassistant/privacy/diagnostics' });
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `chatassistant-diagnostics-anonym-${new Date().toISOString().slice(0, 10)}.json`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
          caToast(this.shadowRoot, caT('Anonymisiertes Diagnose-Paket heruntergeladen.'), 'success', 3500);
        } catch (err) {
          caToast(this.shadowRoot, caT('Diagnose-Export fehlgeschlagen.'), 'error');
        } finally {
          diagBtn.disabled = false;
        }
      };
    }
    const clearBtn = this.shadowRoot.getElementById('btnClearLocalData');
    if (clearBtn) {
      clearBtn.onclick = async () => {
        const ok = await caDialog(this.shadowRoot, {
          title: caT('Lokale Gerätedaten löschen?'),
          message: caT('Entfernt gespeicherte Verlaufs-, Audio- und Gerätedaten aus diesem Browser (Home Assistant bleibt unberührt).'),
          confirmText: caT('Löschen'),
          danger: true,
        });
        if (!ok) return;
        try {
          const keys = Object.keys(window.localStorage || {}).filter((k) => k.startsWith('chatassistant_') || k.startsWith('ca_'));
          keys.forEach((k) => window.localStorage.removeItem(k));
        } catch (_err) { /* ignore storage restrictions */ }
        this._callHistory = [];
        this._isPrivacyModalOpen = false;
        this._updateView();
        caToast(this.shadowRoot, caT('Lokale Browser-Daten gelöscht.'), 'success', 3500);
      };
    }
  }

