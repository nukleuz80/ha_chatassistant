  _startTranscription() {
    if (!this._transcription) return;
    const stream = this._webrtc ? this._webrtc._localStream : null;
    this._transcription.start(stream, this._isMuted).catch((err) =>
      console.warn('[ChatAssistant] Transcription start failed:', err));
  }

  // In a conference several people talk: label lines with the station name
  _conferenceName(senderId) {
    if (!this._isConference || !senderId) return '';
    const station = (this._stations || []).find((s) => s.station_id === senderId || s.id === senderId);
    return station ? (station.name || station.station_name || '') : '';
  }

  // Mute/camera buttons always drawn from the real state, so a re-render
  // (chat opened, station list update) cannot show a muted mic as on (v2.11.36)
  // ---- Transcription only with consent (v2.11.48) -----------------------
  // Nothing is transcribed by itself any more. "Mitschreiben" asks the
  // others; every station transcribes only its own voice, and only after
  // its user agreed (the asking side by pressing, the others by accepting).
  // States: off | requested (waiting) | asked (prompt shown) | on
  _resetTranscriptConsent() {
    this._txState = 'off';
    this._txAskers = new Set();
    if (this._transcription) {
      this._transcription.stop();
      this._transcription.clearLog();
    }
    this._renderTxUi();
  }

  _txAvailable() {
    return (this._config.transcription || 'auto') !== 'off';
  }

  _txBtnHtml() {
    if (!this._txAvailable()) return '';
    const st = this._txState || 'off';
    const label = st === 'on' ? caT('Mitschreiben beenden')
      : st === 'requested' ? caT('Anfrage zum Mitschreiben zurückziehen')
        : caT('Mitschreiben (Untertitel) – fragt die anderen um Zustimmung');
    const icon = st === 'on' ? 'closed-caption' : st === 'requested' ? 'timer-sand' : 'closed-caption-outline';
    return `<button class="circle-btn ${st === 'on' ? 'tx-on' : ''}" id="btnTranscribe" title="${label}" aria-label="${label}" aria-pressed="${st === 'on'}"><ha-icon icon="mdi:${icon}"></ha-icon></button>`;
  }

  async _sendTxConsent(action) {
    if (this._call && this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('TX_CONSENT', {
        action, senderName: this._myLabel || this._stationName,
      });
      return 1;
    }
    if (!this._signaling) return 0;
    try {
      const res = await this._signaling.sendTranscriptConsent(action);
      return (res && res.delivered) || 0;
    } catch (err) {
      console.warn('[ChatAssistant] Consent message failed:', err);
      return 0;
    }
  }

  _startOwnTranscription() {
    if (this._txState === 'on') return;
    this._txState = 'on';
    caKeywords.startCall(this._hass?.user?.id, `live:${this._callStartTime}`);
    this._startTranscription();
    this._renderTxUi();
  }

  async _onTxButton() {
    const st = this._txState || 'off';
    if ((st === 'off' || st === 'asked') && this._transcription) this._transcription.prime();
    if (st === 'on' || st === 'requested') {
      this._txState = 'off';
      if (this._transcription) this._transcription.stop();
      this._renderTxUi();
      this._updateSubtitles();
      await this._sendTxConsent('stop');
      return;
    }
    if (st === 'asked') {
      this._answerTxRequest(true);
      return;
    }
    const call = this._call;
    const confirmed = await caDialog(this.shadowRoot, {
      title: caT('Gespräch mitschreiben?'),
      message: call?.is_room ? caT('Die Gegenseite muss dem Mitschreiben zustimmen. {0}', caT('Bei Raum-Anrufen sind die automatische KI-Auswertung und die automatische Suche nach Brainstorm-Vorschlägen deaktiviert, weil Home Assistant die Zustimmung der Gegenseite zur Auswertung nicht prüfen kann.')) : caT('Wenn die automatische Brainstorm-Suche eingeschaltet ist, kann der gewählte KI-Assistent nach dem Speichern das Protokoll auswerten. Titel, Sprecher, Zeitangaben und Gesprächs- oder Chattext können zusammen mit Brainstorm-Kategorien und Namen aus Home Assistant an einen Cloud-Anbieter gesendet werden.'),
      confirmText: caT('Zustimmen'),
      cancelText: caT('Ablehnen'),
    });
    if (!confirmed || this._call !== call) return;
    this._txState = 'requested';
    this._renderTxUi();
    const delivered = await this._sendTxConsent('request');
    if (!delivered) {
      this._txState = 'off';
      this._renderTxUi();
      caToast(this.shadowRoot, caT('Die Gegenseite ist nicht erreichbar und kann dem Mitschreiben nicht zustimmen. Es wird nichts transkribiert.'), 'info');
      return;
    }
    caToast(this.shadowRoot, caT('Anfrage gesendet – mitgeschrieben wird erst nach Zustimmung.'), 'info');
  }

  _answerTxRequest(accept) {
    this._txAskers = new Set();
    if (accept) {
      if (this._transcription) this._transcription.prime();
      this._startOwnTranscription();
      this._sendTxConsent('accept');
    } else {
      this._txState = 'off';
      this._renderTxUi();
      this._sendTxConsent('decline');
    }
  }

  _onTranscriptConsent(event) {
    if (!this._call) return;
    const who = event.sender_name || caT('Gegenseite');
    switch (event.action) {
      case 'request': {
        if (this._txState === 'on') {
          // Already agreed in this call: just say yes again
          this._sendTxConsent('accept');
          return;
        }
        if (this._txState === 'requested') {
          // Both asked at the same time: that is consent from both sides
          this._answerTxRequest(true);
          return;
        }
        if (!this._txAskers) this._txAskers = new Set();
        this._txAskers.add(who);
        this._txState = 'asked';
        this._renderTxUi();
        break;
      }
      case 'accept':
        if (this._txState === 'requested' || (this._txState === 'asked' && !this._call.is_room)) {
          this._startOwnTranscription();
        }
        caToast(this.shadowRoot, caT('{0} ist einverstanden – es wird mitgeschrieben.', who), 'success');
        break;
      case 'decline':
        if (this._txState === 'requested') {
          // In a conference the others may still agree: keep waiting there
          if (!this._isConference) {
            this._txState = 'off';
            this._renderTxUi();
          }
        }
        caToast(this.shadowRoot, caT('{0} möchte nicht, dass mitgeschrieben wird.', who), 'info');
        break;
      case 'stop':
        if (this._txAskers) this._txAskers.delete(who);
        if (this._txState !== 'off') {
          this._txState = 'off';
          if (this._transcription) this._transcription.stop();
          this._renderTxUi();
          this._updateSubtitles();
        }
        caToast(this.shadowRoot, caT('{0} hat das Mitschreiben beendet.', who), 'info');
        break;
      default:
        break;
    }
  }

  // Button and consent prompt, updated in place (no view rebuild)
  _renderTxUi() {
    if (this._broadcastSync('_renderTxUi')) return;
    if (!this.shadowRoot) return;
    const btn = this.shadowRoot.getElementById('btnTranscribe');
    if (btn) {
      this._swapCallButton('btnTranscribe', this._txBtnHtml());
      btn.classList.toggle('tx-on', this._txState === 'on');
    }
    const stage = this.shadowRoot.querySelector('.stage');
    // While writing along: the whole history so far, one tap away (v2.11.50)
    let logBtn = this.shadowRoot.getElementById('btnTxLog');
    if (this._txState === 'on' && stage) {
      if (!logBtn) {
        logBtn = document.createElement('button');
        logBtn.id = 'btnTxLog';
        logBtn.className = 'tx-log-btn';
        logBtn.title = caT('Bisher Mitgeschriebenes ansehen, herunterladen oder vom KI-Assistenten auswerten lassen');
        logBtn.innerHTML = `<span class="tx-rec-dot"></span> ${caT('Mitschrift')}`;
        logBtn.onclick = () => this._openLiveTranscript();
        stage.appendChild(logBtn);
      }
    } else if (logBtn) {
      logBtn.remove();
    }
    let prompt = this.shadowRoot.getElementById('txConsent');
    if (this._txState !== 'asked') {
      if (prompt) prompt.remove();
      return;
    }
    if (!stage) return;
    const names = Array.from(this._txAskers || []).join(', ') || caT('Die Gegenseite');
    if (!prompt) {
      prompt = document.createElement('div');
      prompt.id = 'txConsent';
      prompt.className = 'tx-consent';
      prompt.setAttribute('role', 'alertdialog');
      prompt.setAttribute('aria-label', caT('Gespräch mitschreiben?'));
      prompt.setAttribute('aria-describedby', 'txConsentText');
      stage.appendChild(prompt);
    }
    prompt.innerHTML = `
      <div class="tx-consent-text" id="txConsentText"><ha-icon class="ca-i" icon="mdi:closed-caption-outline"></ha-icon>
        <span><b>${this._escape(names)}</b> ${caT('möchte das Gespräch mitschreiben (Untertitel und Gesprächsprotokoll). Deine Stimme wird nur mit deiner Zustimmung transkribiert.')} ${this._call?.is_room ? caT('Bei Raum-Anrufen sind die automatische KI-Auswertung und die automatische Suche nach Brainstorm-Vorschlägen deaktiviert, weil Home Assistant die Zustimmung der Gegenseite zur Auswertung nicht prüfen kann.') : caT('Wenn die automatische Brainstorm-Suche eingeschaltet ist, kann der gewählte KI-Assistent nach dem Speichern das Protokoll auswerten. Titel, Sprecher, Zeitangaben und Gesprächs- oder Chattext können zusammen mit Brainstorm-Kategorien und Namen aus Home Assistant an einen Cloud-Anbieter gesendet werden.')}</span></div>
      <div class="tx-consent-actions">
        <button class="tx-no" id="btnTxNo">${caT('Ablehnen')}</button>
        <button class="tx-yes" id="btnTxYes">${caT('Zustimmen')}</button>
      </div>`;
    prompt.querySelector('#btnTxYes').onclick = () => this._answerTxRequest(true);
    prompt.querySelector('#btnTxNo').onclick = () => this._answerTxRequest(false);
  }

