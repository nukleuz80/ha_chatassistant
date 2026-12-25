  _updateView() {
    if (this._broadcastSync('_updateView')) return;
    const container = this.shadowRoot && this.shadowRoot.getElementById('viewContainer');
    if (!container) return;
    this._selectTranscriptLink();
    const transcriptFocus = this.shadowRoot.activeElement;
    // The messenger keeps its DOM between renders; remember the focused input
    this._messengerFocus = this._messengerEl && this._messengerEl.isConnected
      ? this._messengerEl.shadowRoot.activeElement
      : null;
    this._xploraChatFocus = this._xploraChat?.isConnected
      ? this._xploraChat.shadowRoot.activeElement : null;

    const cardBox = this.shadowRoot.querySelector('.card-box');
    const isTileMode = this._layout === 'tile' && !this._isTileExpanded && (!this._call || this._tileCollapsedInCall);
    if (isTileMode || this._call || this._directChat) {
      this._cancelNavDrag?.();
      this._disposeCameraView();
    }
    if (cardBox) {
      cardBox.classList.toggle('is-tile', isTileMode);
      cardBox.classList.toggle('is-panel', this._layout === 'panel');
    }
    this._renderHeaderBadges();
    this._updateXploraUnread();
    this._renderXploraBanner();

    if (isTileMode) {
      const onlineCount = (this._stations || []).filter((s) => s.status !== 'offline').length;
      const inCallLabel = this._call
        ? (this._isConference ? caT('Hauskonferenz aktiv · minimiert') : caT('{0} aktiv · minimiert', caEscape(this._call.peerName || caT('Gespräch'))))
        : '';
      const onlineLabel = inCallLabel || (onlineCount > 0 ? (onlineCount > 1 ? caT('{0} Stationen online', onlineCount) : caT('1 Station online')) : caT('Station bereit'));

      container.innerHTML = `
          <div class="ca-tile" id="tileCardRoot">
            <div class="ca-tile-icon ${this._isDnd ? 'dnd' : (onlineCount > 0 || this._call ? 'online' : 'idle')}">
              ${this._isDnd ? '<ha-icon class="ca-i" icon="mdi:bell-sleep"></ha-icon>' : '<img src="' + CA_ICON_URL + '" style="width: 24px; height: 24px; border-radius: 6px; object-fit: contain;" alt="ChatAssistant" />'}
              ${onlineCount > 0 || this._call ? '<div class="ca-status-dot"></div>' : ''}
              ${this._xploraDotHtml()}
            </div>
            <div class="ca-tile-info" id="tileCardBody">
              <div class="ca-tile-title">
                ${this._escape(this._config.title || this._stationName || 'ChatAssistant')}
              </div>
              <div class="ca-tile-subtitle">
                ${this._isDnd && !this._call ? `
                  <span style="color: var(--ca-purple);"><ha-icon class="ca-i" icon="mdi:bell-sleep"></ha-icon> ${caT('Ruhemodus')}</span>
                ` : this._quiet && !this._call ? `
                  <span><ha-icon class="ca-i" icon="mdi:bell-off-outline"></ha-icon> ${caT('Lautlos · {0}', onlineLabel)}</span>
                ` : `
                  <span>${onlineLabel}</span>
                `}
                ${(this._callHistory || []).length > 0 && !this._call && this._may('history') ? `
                  <span class="ca-tile-pill"><ha-icon class="ca-i" icon="mdi:history"></ha-icon> ${(this._callHistory || []).length}</span>
                ` : ''}
              </div>
            </div>
            <div class="ca-tile-actions">
              <button class="ca-tile-btn ${this._isDnd ? 'active' : ''}" id="tileBtnDnd" title="${caT('Ruhemodus (DND) umschalten')}" aria-label="${caT('Ruhemodus (DND) umschalten')}">
                <ha-icon icon="mdi:bell-sleep"></ha-icon>
              </button>
              ${this._call || this._may('calls') ? `<button class="ca-tile-btn primary" id="tileBtnCall" title="${this._call ? caT('Zum Gespräch öffnen') : caT('Schnellruf / Rundumruf')}" aria-label="${this._call ? caT('Zum Gespräch öffnen') : caT('Schnellruf / Rundumruf')}">
                <ha-icon icon="mdi:${this._call ? 'phone-in-talk' : 'phone'}"></ha-icon>
              </button>` : ''}
              <button class="ca-tile-btn" id="tileBtnExpand" title="${caT('Gegensprechanlage öffnen')}" aria-label="${caT('Gegensprechanlage öffnen')}">
                <ha-icon icon="mdi:arrow-expand"></ha-icon>
              </button>
            </div>
          </div>
        `;

      const tileDnd = this.shadowRoot.getElementById('tileBtnDnd');
      if (tileDnd) {
        tileDnd.onclick = (e) => {
          e.stopPropagation();
          this._toggleDnd();
        };
      }
      const expandFromTile = () => {
        this._isTileExpanded = true;
        this._tileCollapsedInCall = false;
        this._rendered = false;
        this._render();
        if (this._rt) this._rt.syncDock(true);
      };
      const tileCall = this.shadowRoot.getElementById('tileBtnCall');
      if (tileCall) {
        tileCall.onclick = (e) => {
          e.stopPropagation();
          if (this._call) expandFromTile();
          else this._startCall('all', caT('Alle Stationen (Rundumruf)'), 'video');
        };
      }
      const tileExpand = this.shadowRoot.getElementById('tileBtnExpand');
      if (tileExpand) {
        tileExpand.onclick = (e) => {
          e.stopPropagation();
          expandFromTile();
        };
      }
      const tileBody = this.shadowRoot.getElementById('tileCardBody');
      if (tileBody) {
        tileBody.onclick = () => expandFromTile();
      }
      return;
    }

    if (!this._call && this._directChat) {
      // Reconnecting can redraw the chat. Preserve the active thread's draft.
      const previousInput = container.querySelector('.standalone-chat #chatInput');
      const draftInput = previousInput?.dataset.threadId === this._directChat.id
        ? previousInput : null;
      const hadFocus = draftInput && this.shadowRoot.activeElement === draftInput;
      this._chat.activate(this._directChat.id);
      container.innerHTML = `
        <div class="standalone-chat">
          ${this._chatDrawerHtml({
            title: this._directChat.name,
            placeholder: caT('Nachricht an {0} …', this._directChat.name),
            standalone: true,
          })}
        </div>`;
      const input = container.querySelector('#chatInput');
      input.dataset.threadId = this._directChat.id;
      if (draftInput) {
        input.value = draftInput.value;
        input.setSelectionRange(
          draftInput.selectionStart, draftInput.selectionEnd, draftInput.selectionDirection
        );
        if (hadFocus) input.focus({ preventScroll: true });
      }
      this._bindChatControls();
      this._updateChatList();
      return;
    }

    if (!this._call) {
      if (this._phone && this._phone.call) this._renderPhoneOverlay();

      const localStations = this._stations.filter((s) => !s.is_remote);
      const remoteStations = this._stations.filter((s) => s.is_remote && !s.friend_id);

      // Enabling station tabs can redraw settings while the dialog is open.
      const previousRingDialog = container.querySelector('#globalRingDialog[open]');
      const ringFocus = previousRingDialog && this.shadowRoot.activeElement;
      this._setHomeContent(container, `
        ${this._homeHtml(localStations, remoteStations)}

        ${this._isRoomModalOpen ? `
          <div class="modal-backdrop" id="roomModalBackdrop">
            <div class="modal-box">
              <div class="modal-title">
                <span><ha-icon class="ca-i" icon="mdi:shield-key-outline"></ha-icon> ${caT('Freunde per Raum-Code')}</span>
                <button id="btnCloseRoomModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              </div>
              <div class="modal-desc">
                ${caT('Der öffentliche Server 0.peerjs.com vermittelt die Verbindung. Er sieht unter anderem deine IP-Adresse, den Raum-Code, deinen Namen und die Home-Assistant-Adresse, über die du die Karte geöffnet hast. Auch dein Gegenüber kann deine IP-Adresse erfahren. Bild und Ton sind verschlüsselt.')}
              </div>

              <div class="form-group">
                <label class="form-label">${caT('Geheimer Raum-Code:')}</label>
                <div style="display: flex; gap: 6px;">
                  <input type="text" id="inputRoomId" class="form-input" style="flex: 1;" placeholder="${caT('z. B. kumpel-chat-2026')}" value="${this._escape(this._roomId)}" />
                  <button id="btnGenerateRoomId" class="chip-btn" style="padding: 6px 10px;" title="${caT('Zufälligen Code generieren')}"><ha-icon icon="mdi:dice-5-outline"></ha-icon> ${caT('Neu')}</button>
                </div>
              </div>

              <div class="form-group">
                <label class="form-label">${caT('Name des Partners (Anzeige im Chat):')}</label>
                <input type="text" id="inputRoomName" class="form-input" placeholder="${caT('z. B. Stefan (Büro)')}" value="${this._escape(this._roomName || caT('Kumpel (Raum)'))}" />
              </div>

              <div class="form-group">
                <label class="form-label">${caT('Deine Seite im Raum:')}</label>
                <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; background: var(--ca-surface-2); padding: 8px 12px; border-radius: 10px;">
                  <span style="font-size: 0.82rem;">${(() => { const r = this._roomClient ? this._roomClient._role : safeGetStorage(`ca_role_${this._roomId}`, '1'); return `${caT('Du: Seite')} <strong>${r}</strong> ${caT('· Kumpel: Seite')} <strong>${r === '1' ? '2' : '1'}</strong>`; })()}</span>
                  <button id="btnModalSwitchRole" class="chip-btn" style="padding: 4px 8px;"><ha-icon icon="mdi:swap-horizontal"></ha-icon> ${caT('Tauschen')}</button>
                </div>
              </div>

              <div style="display: flex; gap: 8px; margin-top: 6px;">
                <button id="btnCopyInvite" class="btn-audio" style="flex: 1; justify-content: center; font-size: 0.8rem;">
                  <ha-icon icon="mdi:content-copy"></ha-icon> ${caT('Einladung kopieren')}
                </button>
                <button id="btnSaveRoom" class="btn-success" style="flex: 1; justify-content: center; font-size: 0.8rem;">
                  <ha-icon icon="mdi:content-save-outline"></ha-icon> ${caT('Speichern & Verbinden')}
                </button>
              </div>

              ${this._roomId ? `
                <div style="text-align: center; margin-top: 4px;">
                  <button id="btnLeaveRoom" style="background: none; border: none; color: var(--ca-primary-text); font-size: 0.75rem; cursor: pointer; text-decoration: underline;">
                    <ha-icon icon="mdi:delete-outline"></ha-icon> ${caT('Raum verlassen & Trennen')}
                  </button>
                </div>
              ` : ''}
            </div>
          </div>
        ` : ''}
        ${this._isAudioModalOpen ? `
          <div class="modal-backdrop" id="audioModalBackdrop">
            <div class="modal-box">
              <div class="modal-title">
                <span><ha-icon class="ca-i" icon="mdi:tune-vertical"></ha-icon> ${caT('Mikrofon & Ton einstellen')}</span>
                <button id="btnCloseAudioModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              </div>
              <div class="modal-desc">
                ${caT('Wähle Mikrofon, Kamera, Lautsprecher und Klingeltöne für dieses Gerät, passe die Audioverarbeitung an und teste dein Mikrofon.')}
              </div>

              <div class="ca-dev-box">
                <label class="ca-dev-row"><ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Mikrofon')}</span><select id="selMic" class="ca-dev-select"><option value="">${caT('Standard des Systems')}</option></select></label>
                <label class="ca-dev-row"><ha-icon icon="mdi:webcam"></ha-icon><span>${caT('Kamera')}</span><select id="selCam" class="ca-dev-select"><option value="">${caT('Standard des Systems')}</option></select></label>
                <label class="ca-dev-row" id="devOutRow"><ha-icon icon="mdi:headphones"></ha-icon><span>${caT('Lautsprecher')}</span><select id="selOut" class="ca-dev-select"><option value="">${caT('Standard des Systems')}</option></select></label>
                <div class="ca-dev-hint" id="devLabelHint" hidden>${caT('Gerätenamen zeigt der Browser erst nach der Freigabe: tippe auf „Vorschau“.')}</div>
                <div class="ca-dev-preview">
                  <video id="devPreviewVideo" autoplay playsinline muted hidden></video>
                  <div class="ca-dev-level" aria-hidden="true"><div id="devLevel"></div></div>
                  <div class="ca-dev-actions">
                    <button type="button" class="chip-btn" id="btnDevPreview"><ha-icon icon="mdi:play"></ha-icon> ${caT('Vorschau')}</button>
                    <button type="button" class="chip-btn" id="btnTestTone"><ha-icon icon="mdi:volume-high"></ha-icon> ${caT('Testton')}</button>
                  </div>
                  <div class="ca-dev-hint" id="devPreviewStatus" role="status"></div>
                </div>
              </div>

              <div class="ca-dev-box">
                <label class="dsp-label" for="selVoiceQuality">${caT('Sprachqualität für Sprachnachrichten')}</label>
                <select id="selVoiceQuality" class="ca-dev-select" style="min-height:44px" aria-describedby="voiceQualityHint">
                  <option value="24000">${caT('Sparsam')} · 24 kbit/s</option>
                  <option value="32000" selected>${caT('Standard')} · 32 kbit/s</option>
                  <option value="64000">${caT('Hoch')} · 64 kbit/s</option>
                  <option value="128000">${caT('HD')} · 128 kbit/s</option>
                </select>
                <div class="ca-dev-hint" id="voiceQualityHint">${caT('Pro Minute etwa 180 kB (Sparsam), 240 kB (Standard), 480 kB (Hoch) oder 960 kB (HD). Der Balken zeigt die Upload-Auslastung (maximal 15 MB im Messenger) anhand der gemessenen Datenrate. Die Aufnahme endet spätestens nach 5 Minuten im Messenger oder 3 Minuten im Anruf-Chat.')}</div>
              </div>

              <div class="ca-dev-box ca-ring-box">
                <div class="dsp-label"><ha-icon class="ca-i" icon="mdi:bell-ring-outline"></ha-icon> ${caT('Klingeltöne auf diesem Gerät')}</div>
                <label class="ca-dev-row ca-ring-row"><ha-icon icon="mdi:phone-in-talk"></ha-icon><span>${caT('Anrufe')}</span><select id="selRingCall" class="ca-ring-select ca-dev-select"></select><button type="button" class="ca-ring-play" data-ring-play="selRingCall" title="${caT('Probehören')}" aria-label="${caT('Klingelton für Anrufe probehören')}"><ha-icon icon="mdi:play"></ha-icon></button></label>
                <label class="ca-dev-row ca-ring-row"><ha-icon icon="mdi:phone-classic"></ha-icon><span>${caT('Festnetz')}</span><select id="selRingPhone" class="ca-ring-select ca-dev-select"></select><button type="button" class="ca-ring-play" data-ring-play="selRingPhone" title="${caT('Probehören')}" aria-label="${caT('Klingelton für Festnetz probehören')}"><ha-icon icon="mdi:play"></ha-icon></button></label>
                <div class="ca-ring-own">
                  <div class="ca-ring-own-head"><span>${caT('Eigene Töne')}</span><small>${caT('für alle Geräte in diesem Home Assistant')}</small></div>
                  <div id="ringList" class="ca-ring-list"></div>
                  <input type="file" id="ringFile" accept="audio/*,.mp3,.m4a,.wav,.ogg,.aac,.flac" hidden>
                  <button type="button" class="chip-btn" id="btnRingUpload"><ha-icon icon="mdi:upload"></ha-icon> ${caT('Ton hochladen')}</button>
                  <div class="ca-dev-hint" id="ringStatus" role="status">${caT('MP3, M4A, WAV, OGG oder FLAC, höchstens 3 MB.')}</div>
                </div>
              </div>

              <div style="display: flex; flex-direction: column; gap: 6px;">
                <div class="dsp-row">
                  <div>
                    <div class="dsp-label">${caT('Akustische Echounterdrückung (AEC)')}</div>
                    <div class="dsp-desc">${caT('Verhindert Rückkopplungen bei Lautsprechern')}</div>
                  </div>
                  <input type="checkbox" id="checkAec" ${this._audioEchoCancellation ? 'checked' : ''} style="transform: scale(1.3); cursor: pointer;" />
                </div>

                <div class="dsp-row">
                  <div>
                    <div class="dsp-label">${caT('Rauschunterdrückung (Noise Suppression)')}</div>
                    <div class="dsp-desc">${caT('Filtert Hintergrund- und Lüftergeräusche')}</div>
                  </div>
                  <input type="checkbox" id="checkNs" ${this._audioNoiseSuppression ? 'checked' : ''} style="transform: scale(1.3); cursor: pointer;" />
                </div>

                <div class="dsp-row">
                  <div>
                    <div class="dsp-label">${caT('Automatische Pegelanpassung (AGC)')}</div>
                    <div class="dsp-desc">${caT('Hält die Lautstärke von leisen und lauten Stimmen konstant')}</div>
                  </div>
                  <input type="checkbox" id="checkAgc" ${this._audioAutoGain ? 'checked' : ''} style="transform: scale(1.3); cursor: pointer;" />
                </div>
              </div>

              <div style="background: var(--ca-surface-2); border: 1px solid var(--ca-border); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-weight: 600; font-size: 0.85rem; margin-bottom: 4px;"><ha-icon class="ca-i" icon="mdi:microphone"></ha-icon> ${caT('4-Sekunden-Echoprobe (Loopback)')}</div>
                <div style="font-size: 0.75rem; color: var(--ca-subtext); margin-bottom: 10px;">
                  ${caT('Nimmt 4s Sprache auf und spielt sie dir sofort vor, um Klang & Lautstärke zu prüfen.')}
                </div>
                <button id="btnStartLoopback" class="btn-video" style="margin: 0 auto; justify-content: center; font-size: 0.82rem; padding: 8px 16px;">
                  <ha-icon icon="mdi:microphone"></ha-icon> ${caT('Mikrofontest starten')}
                </button>
                <div id="loopbackStatusText" class="loopback-status" role="status">${this._loopbackStatus || ''}</div>
              </div>

              <div style="display: flex; gap: 8px; margin-top: 6px;">
                <button id="btnSaveAudioDsp" class="btn-success" style="width: 100%; justify-content: center; font-size: 0.82rem;">
                  <ha-icon icon="mdi:content-save-outline"></ha-icon> ${caT('Einstellungen speichern & Schließen')}
                </button>
              </div>
            </div>
          </div>
        ` : ''}

        ${this._isPrivacyModalOpen ? this._privacyModalHtml() : ''}

        ${this._activeSnapshotModal ? `
          <div class="modal-backdrop" id="snapshotModalBackdrop">
            <div class="modal-box" style="max-width: 520px;">
              <div class="modal-title">
                <span><ha-icon class="ca-i" icon="mdi:camera-iris"></ha-icon> ${caT('Besucher-Schnappschuss')}</span>
                <button id="btnCloseSnapshotModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              </div>
              <div style="font-size: 0.82rem; color: var(--ca-subtext); margin-top: -6px;">
                ${this._escape(this._activeSnapshotModal.peerName)} • ${new Date(this._activeSnapshotModal.timestamp).toLocaleString([], { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
              </div>

              <div style="width: 100%; border-radius: 12px; overflow: hidden; background: #000; display: flex; justify-content: center; align-items: center; max-height: 380px; border: 1px solid rgba(255, 255, 255, 0.1);">
                <img src="${this._snapshotSrc(this._activeSnapshotModal)}" style="max-width: 100%; max-height: 380px; object-fit: contain;" alt="${caT('Schnappschuss')}" />
              </div>

              <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 4px;">
                <span class="history-badge ${this._activeSnapshotModal.status}">
                  ${this._activeSnapshotModal.status === 'missed' ? caT('Verpasst') : this._activeSnapshotModal.status === 'no_answer' ? caT('Nicht erreicht') : (this._activeSnapshotModal.status === 'rejected' ? caT('Abgelehnt') : (this._activeSnapshotModal.status === 'quick_reply' ? caT('Schnellantwort') : caT('Angenommen')))}
                  ${this._activeSnapshotModal.duration > 0 ? ` (${caDuration(this._activeSnapshotModal.duration)})` : ''}
                </span>
                <div style="display: flex; gap: 8px;">
                  <a href="${this._snapshotSrc(this._activeSnapshotModal)}" download="visitor_${Number(this._activeSnapshotModal.timestamp) || 0}.jpg" class="chip-btn" style="text-decoration: none; display: inline-flex; align-items: center; gap: 4px; padding: 6px 12px;">
                    ${caT('⬇️ Speichern')}
                  </a>
                  <button id="btnDeleteSnapshotModal" class="chip-btn" style="color: var(--ca-amber-text); padding: 6px 12px;">
                    <ha-icon icon="mdi:delete-outline"></ha-icon> ${caT('Löschen')}
                  </button>
                </div>
              </div>
            </div>
          </div>
        ` : ''}
      `);

      const messengerSlot = this.shadowRoot.getElementById('caMessengerSlot');
      if (messengerSlot && this._messengerEl) {
        messengerSlot.replaceWith(this._messengerEl);
        if (this._messengerFocus) this._messengerFocus.focus();
      }
      this._messengerFocus = null;
      const bridgeSlot = this.shadowRoot.getElementById('caBridgeSlot');
      const bridgeView = bridgeSlot && this._bridgeView(this._currentTab.slice(12));
      if (bridgeView) bridgeSlot.replaceWith(bridgeView);
      void this._mountXploraChat();
      this._bindHome(container, transcriptFocus);
      // Keep the active tab visible in the scrolling tab row, without moving the page
      const activeTab = this.shadowRoot.querySelector('.ca-tab.active');
      const tabRow = activeTab && activeTab.parentElement;
      if (tabRow && (activeTab.offsetLeft < tabRow.scrollLeft || activeTab.offsetLeft + activeTab.offsetWidth > tabRow.scrollLeft + tabRow.clientWidth)) {
        tabRow.scrollLeft = activeTab.offsetLeft - (tabRow.clientWidth - activeTab.offsetWidth) / 2;
      }

      const babyphone = this.shadowRoot.getElementById('btnBabyphone');
      if (babyphone) babyphone.onclick = () => this._babyphoneController().menu();
      const babyStart = this.shadowRoot.getElementById('btnBabyphoneStart');
      if (babyStart) babyStart.onclick = () => this._babyphoneController().quickStart();

      const btnBc = this.shadowRoot.getElementById('btnBroadcastCall');
      if (btnBc) {
        btnBc.onclick = () => this._startCall('all', caT('Alle Stationen (Rundumruf)'), 'video');
      }

      const confBtn = this.shadowRoot.getElementById('btnJoinHauskonferenz');
      if (confBtn) {
        confBtn.onclick = () => this._startConference('hauskonferenz');
      }
      const reloadBtn = this.shadowRoot.getElementById('btnReloadCard');
      if (reloadBtn) reloadBtn.onclick = () => window.location.reload();
      const rejoinBtn = this.shadowRoot.getElementById('btnRejoinConf');
      if (rejoinBtn) {
        rejoinBtn.onclick = () => {
          let cid = 'hauskonferenz';
          try {
            const parsed = JSON.parse(sessionStorage.getItem('chatassistant_rejoin_conf') || '{}');
            if (parsed && parsed.conferenceId) cid = parsed.conferenceId;
            sessionStorage.removeItem('chatassistant_rejoin_conf');
          } catch (_e) {}
          this._startConference(cid);
        };
      }

      const btnDoorMessages = this.shadowRoot.getElementById('btnDoorMessages');
      if (btnDoorMessages) btnDoorMessages.onclick = () => this._openDoorSign('openMessages');
      const btnMore = this.shadowRoot.getElementById('btnHistoryMore');
      if (btnMore) {
        btnMore.onclick = () => {
          this._historyShown = (this._historyShown || 50) + 100;
          this._updateView();
        };
      }

      const btnClr = this.shadowRoot.getElementById('btnClearHistory');
      if (btnClr) {
        btnClr.onclick = () => this._clearCallHistory();
      }

      container.querySelectorAll('.btn-del-log').forEach((btn) => {
        btn.onclick = async (e) => {
          e.stopPropagation();
          const recId = btn.dataset.recId;
          if (!recId || !this._hass) return;
          const ok = await caDialog(this.shadowRoot, {
            title: caT('Anruf-Eintrag löschen?'),
            message: caT('Dein eigener Eintrag wird dauerhaft aus dem Home-Assistant-Anrufbuch entfernt (DSGVO Art. 17).'),
            confirmText: caT('Löschen'),
            danger: true,
          });
          if (!ok) return;
          try {
            const res = await this._hass.callWS({
              type: 'chatassistant/call_log/delete_own',
              record_id: recId,
              station_id: this._stationId,
            });
            if (res && res.removed) {
              await this._loadCallLog();
              caToast(this.shadowRoot, caT('Eintrag gelöscht.'), 'success', 3000);
            }
          } catch (err) {
            caToast(this.shadowRoot, caT('Eintrag konnte nicht gelöscht werden.'), 'error');
          }
        };
      });

      container.querySelectorAll('.btn-transcript').forEach((btn) => {
        btn.onclick = (e) => {
          e.stopPropagation();
          const found = (this._callHistory || []).find((h) => h.id === btn.dataset.id);
          this._openTranscript(found);
        };
      });

      container.querySelectorAll('.history-thumb-wrap, .btn-snap-view').forEach((btn) => {
        btn.onclick = (e) => {
          e.stopPropagation();
          const snapId = btn.dataset.snapId;
          const found = (this._callHistory || []).find((h) => h.id === snapId);
          if (found) {
            this._activeSnapshotModal = found;
            this._updateView();
          }
        };
      });

      const closeSnapModal = this.shadowRoot.getElementById('btnCloseSnapshotModal');
      if (closeSnapModal) closeSnapModal.onclick = () => {
        this._activeSnapshotModal = null;
        this._updateView();
      };

      const snapModalBackdrop = this.shadowRoot.getElementById('snapshotModalBackdrop');
      if (snapModalBackdrop) snapModalBackdrop.onclick = (e) => {
        if (e.target === snapModalBackdrop) {
          this._activeSnapshotModal = null;
          this._updateView();
        }
      };

      const deleteSnapBtn = this.shadowRoot.getElementById('btnDeleteSnapshotModal');
      if (deleteSnapBtn) deleteSnapBtn.onclick = () => {
        const snap = this._activeSnapshotModal;
        caDialog(this.shadowRoot, {
          title: caT('Schnappschuss löschen?'),
          message: caT('Das Bild wird endgültig entfernt.'),
          confirmText: caT('Löschen'),
          danger: true,
        }).then((ok) => { if (ok) this._deleteSnapshot(snap); });
      };

      container.querySelectorAll('[data-video]').forEach((btn) => {
        btn.onclick = () => this._startCall(btn.dataset.video, btn.dataset.name, 'video');
      });
      container.querySelectorAll('[data-chat]').forEach((btn) => {
        btn.onclick = () => this._openDirectChat(
          btn.dataset.chat,
          btn.dataset.name,
          btn.dataset.chatRoom === '1'
        );
      });
      const addFriend = this.shadowRoot.getElementById('btnAddFriend');
      if (addFriend) addFriend.onclick = () => this._addFriend();
      const saveRoomFriend = this.shadowRoot.getElementById('btnSaveRoomFriend');
      if (saveRoomFriend) saveRoomFriend.onclick = () => this._saveRoomFriend();
      container.querySelectorAll('[data-room-connect]').forEach((btn) => {
        btn.onclick = () => this._connectRoomFriend(btn.dataset.roomConnect);
      });
      container.querySelectorAll('[data-room-call]').forEach((btn) => {
        btn.onclick = () => this._startCall('room_partner', this._roomName || btn.dataset.name, btn.dataset.roomCall);
      });
      container.querySelectorAll('[data-friend-menu]').forEach((btn) => {
        btn.onclick = () => this._friendMenu(btn.dataset.friendMenu);
      });
      container.querySelectorAll('[data-contact-mute]').forEach((btn) => {
        btn.onclick = () => this._muteContactPrompt(btn.dataset.contactMute, btn.dataset.name);
      });
      container.querySelectorAll('[data-audio]').forEach((btn) => {
        btn.onclick = () => this._startCall(btn.dataset.audio, btn.dataset.name, 'audio');
      });

      const pingBtn = this.shadowRoot.getElementById('btnPingRemote');
      if (pingBtn && remoteStations.length > 0) {
        pingBtn.onclick = async () => {
          // The button keeps its label and icon; the result is a notice
          const partner = remoteStations[0].name;
          pingBtn.disabled = true;
          try {
            const res = await this._hass.connection.sendMessagePromise({
              type: 'chatassistant/ping_remote',
            });
            if (res && res.success) {
              caToast(this.shadowRoot, caT('{0} ist online und erreichbar.', partner), 'success');
            } else {
              caToast(this.shadowRoot, caT('{0} ist gerade nicht erreichbar.', partner), 'error');
            }
          } catch (e) {
            caToast(this.shadowRoot, caT('Die Verbindung konnte nicht geprüft werden.'), 'error');
          }
          pingBtn.disabled = false;
          this._updateView();
        };
      }

      this._bindMyAddresses();
      const copyBtn = this.shadowRoot.getElementById('btnCopyUrl');
      if (copyBtn) {
        copyBtn.onclick = () => {
          caCopy(this.shadowRoot, this._myNabuUrl || '', caT('Adresse'));
        };
      }

      const btnRoomAudio = this.shadowRoot.getElementById('btnCallRoomAudio');
      if (btnRoomAudio) {
        btnRoomAudio.onclick = () => this._startCall('room_partner', this._roomName || caT('Kumpel (Raum)'), 'audio');
      }

      const btnRoomVideo = this.shadowRoot.getElementById('btnCallRoomVideo');
      if (btnRoomVideo) {
        btnRoomVideo.onclick = () => this._startCall('room_partner', this._roomName || caT('Kumpel (Raum)'), 'video');
      }

      const btnOpenModal = this.shadowRoot.getElementById('btnOpenRoomModal');
      if (btnOpenModal) {
        btnOpenModal.onclick = () => {
          this._isRoomModalOpen = true;
          this._updateView();
        };
      }

      const btnCloseModal = this.shadowRoot.getElementById('btnCloseRoomModal');
      if (btnCloseModal) {
        btnCloseModal.onclick = () => {
          this._isRoomModalOpen = false;
          this._updateView();
        };
      }

      const btnGenRoom = this.shadowRoot.getElementById('btnGenerateRoomId');
      if (btnGenRoom) {
        btnGenRoom.onclick = () => {
          const inp = this.shadowRoot.getElementById('inputRoomId');
          if (inp) inp.value = caRoomCode();
        };
      }

      const btnSwitchRole = this.shadowRoot.getElementById('btnModalSwitchRole');
      if (btnSwitchRole) {
        btnSwitchRole.onclick = () => {
          if (this._roomClient) {
            this._roomClient.switchRole();
          } else {
            const currentR = safeGetStorage(`ca_role_${this._roomId}`, '1');
            safeSetStorage(`ca_role_${this._roomId}`, currentR === '1' ? '2' : '1');
          }
          this._updateView();
        };
      }

      const btnCopyInv = this.shadowRoot.getElementById('btnCopyInvite');
      if (btnCopyInv) {
        btnCopyInv.onclick = () => {
          const inp = this.shadowRoot.getElementById('inputRoomId');
          const code = (inp && inp.value.trim()) || this._roomId;
          const myRole = this._roomClient ? this._roomClient._role : (safeGetStorage(`ca_role_${code}`, '1'));
          const friendRole = myRole === '1' ? '2' : '1';
          const inviteText = caT('Hallo! Lass uns privat über Home Assistant ChatAssistant telefonieren.\nRaum-Code: {0}\n(Ich bin Seite {1}, bitte stelle bei dir Seite {2} ein.)', code, myRole, friendRole);
          caCopy(this.shadowRoot, inviteText, caT('Einladung'));
        };
      }

      const btnSaveRoom = this.shadowRoot.getElementById('btnSaveRoom');
      if (btnSaveRoom) {
        btnSaveRoom.onclick = () => {
          const inpId = this.shadowRoot.getElementById('inputRoomId');
          const inpName = this.shadowRoot.getElementById('inputRoomName');
          const newRoomId = (inpId && inpId.value.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '')) || '';
          const newRoomName = (inpName && inpName.value.trim()) || caT('Kumpel (Raum)');
          this._roomId = newRoomId;
          this._roomName = newRoomName;
          safeSetStorage('chatassistant_room_id', this._roomId);
          safeSetStorage('chatassistant_room_name', this._roomName);
          this._isRoomModalOpen = false;
          this._initRoomClient();
          this._updateView();
          if (newRoomId && newRoomId.length < 10) {
            // Short codes are easy to guess on the public relay
            caToast(this.shadowRoot, caT('Kurzer Raum-Code: Fremde könnten ihn erraten. Mit „Neu“ entsteht ein sicherer Code.'), 'info', 7000);
          }
        };
      }

      const btnDnd = this.shadowRoot.getElementById('btnToggleDnd');
      if (btnDnd) {
        btnDnd.onclick = () => this._toggleDnd();
      }
      const badgeBtn = this.shadowRoot.getElementById('stationBadge');
      if (badgeBtn) badgeBtn.onclick = () => this._startRename();

      const btnTxTest = this.shadowRoot.getElementById('btnTxTest');
      if (btnTxTest) btnTxTest.onclick = () => this._openTxTest();
      const btnOpenAudio = this.shadowRoot.getElementById('btnOpenAudioModal');
      if (btnOpenAudio) {
        btnOpenAudio.onclick = () => {
          this._isAudioModalOpen = true;
          this._loopbackStatus = '';
          this._updateView();
        };
      }
      const globalRingDialog = this.shadowRoot.getElementById('globalRingDialog');
      if (globalRingDialog) {
        const opener = this.shadowRoot.getElementById('btnOpenGlobalRing');
        opener.onclick = () => globalRingDialog.showModal();
        if (previousRingDialog) {
          opener.focus({ preventScroll: true });
          globalRingDialog.showModal();
          const focus = ringFocus?.dataset.globalRing
            ? globalRingDialog.querySelector(`[data-global-ring="${ringFocus.dataset.globalRing}"]`)
            : this.shadowRoot.getElementById(ringFocus?.id);
          focus?.focus({ preventScroll: true });
          globalRingDialog.scrollTop = previousRingDialog.scrollTop;
        }
        this.shadowRoot.getElementById('btnCloseGlobalRing').onclick = () => globalRingDialog.close();
      }
      this.shadowRoot.querySelectorAll('[data-global-ring]').forEach((checkbox) => {
        checkbox.onchange = () => {
          const prefs = caGlobalReachability(this._stationId);
          prefs[checkbox.dataset.globalRing] = checkbox.checked;
          safeSetStorage(CA_GLOBAL_REACHABILITY_KEY, JSON.stringify(prefs));
          this.shadowRoot.getElementById('globalRingSummary').textContent = this._globalRingSummary(prefs);
          this.shadowRoot.getElementById('globalRingOptions').disabled = !prefs.enabled;
          this._rt?.updateStationTabs();
          if (prefs.enabled) void caStartGlobalDoorbellRuntime(this._hass);
        };
      });

      const doorStatus = this.shadowRoot.getElementById('doorStatus');
      const refreshDoorStatus = async () => {
        if (!doorStatus || !this._hass?.user?.is_admin || doorStatus.hasAttribute('aria-busy')) return;
        doorStatus.setAttribute('aria-busy', 'true');
        try {
          const profiles = await this._hass.callWS({ type: 'chatassistant/door_flow', action: 'status' });
          if (doorStatus.isConnected) doorStatus.innerHTML = caDoorStatus(profiles);
        } catch {
          doorStatus.textContent = caT('Türassistent nicht verfügbar');
        } finally {
          doorStatus.removeAttribute('aria-busy');
        }
      };
      const doorbellSetup = this.shadowRoot.getElementById('btnDoorbellSetup');
      if (doorbellSetup) doorbellSetup.onclick = () => this._openDoorbellSetup();
      const doorSigns = this.shadowRoot.getElementById('btnDoorSigns');
      if (doorSigns) doorSigns.onclick = () => this._openDoorSign('openSigns');
      if (doorStatus && !doorStatus.closest('.ca-set-panel').hidden) void refreshDoorStatus();
      const subtabs = [...this.shadowRoot.querySelectorAll('[data-set-tab]')];
      const showSetTab = (id, focus = false) => {
        if (id === 'door') void refreshDoorStatus();
        safeSetStorage(CA_SETTINGS_TAB_KEY, id);
        subtabs.forEach((b) => {
          const on = b.dataset.setTab === id;
          b.classList.toggle('active', on);
          b.setAttribute('aria-selected', String(on));
          b.tabIndex = on ? 0 : -1;
          if (on && focus) b.focus();
        });
        this.shadowRoot.querySelectorAll('.ca-set-panel').forEach((pnl) => { pnl.hidden = pnl.id !== `setPanel-${id}`; });
      };
      subtabs.forEach((b, i) => {
        b.onclick = () => showSetTab(b.dataset.setTab);
        b.onkeydown = (ev) => {
          const step = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
          if (!step) return;
          ev.preventDefault();
          showSetTab(subtabs[(i + step + subtabs.length) % subtabs.length].dataset.setTab, true);
        };
      });
      const report = this.shadowRoot.getElementById('btnErrorReport');
      if (report) report.onclick = () => caErrorReport(this.shadowRoot, this._hass);
      const btnOpenIntegration = this.shadowRoot.getElementById('btnOpenIntegration');
      if (btnOpenIntegration) {
        btnOpenIntegration.onclick = () => {
          window.history.pushState(null, '', '/config/integrations/integration/chatassistant');
          window.dispatchEvent(new Event('location-changed'));
        };
      }
      const btnSystemCheck = this.shadowRoot.getElementById('btnSystemCheck');
      if (btnSystemCheck) btnSystemCheck.onclick = () => this._openSystemCheck();
      const btnCameraSaver = this.shadowRoot.getElementById('btnCameraSaver');
      if (btnCameraSaver) {
        btnCameraSaver.onclick = () => {
          safeSetStorage(CA_CAMERA_SAVER_KEY, btnCameraSaver.getAttribute('aria-pressed') === 'true' ? '0' : '1');
          this._updateView();
        };
      }
      const btnSidebarUnread = this.shadowRoot.getElementById('btnSidebarUnread');
      if (btnSidebarUnread) {
        btnSidebarUnread.onclick = () => {
          caSidebarUnread.setEnabled(!caSidebarUnread.enabled);
          this._updateView();
        };
      }
      const btnRingPhoto = this.shadowRoot.getElementById('btnRingPhoto');
      if (btnRingPhoto) {
        btnRingPhoto.onclick = () => {
          safeSetStorage(CA_RING_PHOTO_KEY, caRingPhotoEnabled() ? '0' : '1');
          this._updateView();
        };
      }
      const btnRingStyle = this.shadowRoot.getElementById('btnRingStyle');
      if (btnRingStyle) {
        btnRingStyle.onclick = () => {
          caSetRingStyle(caRingStyle() === 'full' ? 'card' : 'full');
          btnRingStyle.textContent = caRingStyle() === 'full' ? caT('Kleine Karte') : caT('Vollbild');
          this.shadowRoot.getElementById('ringStyleDescription').textContent = this._ringStyleDescription();
        };
      }

      const btnOpenPrivacy = this.shadowRoot.getElementById('btnOpenPrivacyModal');
      if (btnOpenPrivacy) {
        btnOpenPrivacy.onclick = () => {
          this._isPrivacyModalOpen = true;
          this._privacyOverview = null;
          this._updateView();
          this._loadPrivacyOverview();
        };
      }
      if (this._isPrivacyModalOpen) {
        this._bindPrivacyModal();
      }

      const btnCloseAudio = this.shadowRoot.getElementById('btnCloseAudioModal');
      if (btnCloseAudio) {
        btnCloseAudio.onclick = () => {
          this._loopback.stop();
          this._stopDevicePreview();
          this._stopRingPreview();
          this._isAudioModalOpen = false;
    this._isPrivacyModalOpen = false;
    this._privacyOverview = null;
    this._autoSnapshotOnCall = false;
    this._icePrivacyMode = 'no_google';
          this._updateView();
        };
      }

      if (this._isAudioModalOpen) {
        this._fillDeviceSelects();
        this.shadowRoot.getElementById('selVoiceQuality').value = String(caVoiceBitrate(this._hass));
        this.shadowRoot.querySelectorAll('.ca-dev-select:not(#selVoiceQuality)').forEach((sel) => {
          sel.onchange = () => {
            sel.dataset.touched = '1';
            if (this._devPreview && sel.id !== 'selOut') this._startDevicePreview();
          };
        });
        const btnPrev = this.shadowRoot.getElementById('btnDevPreview');
        if (btnPrev) btnPrev.onclick = () => (this._devPreview ? this._stopDevicePreview() : this._startDevicePreview());
        const btnTone = this.shadowRoot.getElementById('btnTestTone');
        if (btnTone) btnTone.onclick = () => this._playTestTone();
        this._bindRingtones();
      } else {
        this._stopDevicePreview();
      }

      const btnStartLoopback = this.shadowRoot.getElementById('btnStartLoopback');
      if (btnStartLoopback) {
        btnStartLoopback.onclick = async () => {
          btnStartLoopback.disabled = true;
          const statusEl = this.shadowRoot.getElementById('loopbackStatusText');
          try {
            const micSel = this.shadowRoot.getElementById('selMic');
            const outSel = this.shadowRoot.getElementById('selOut');
            this._stopDevicePreview(); // some headsets open only once
            const blob = await this._loopback.record(4, (sec) => {
              if (statusEl) statusEl.innerText = caT('Aufnahme läuft … bitte sprechen ({0} s)', sec);
            }, micSel ? micSel.value : '');
            if (statusEl) statusEl.innerText = caT('Deine Stimme wird abgespielt …');
            this._loopback.play(blob, () => {
              if (statusEl) statusEl.innerText = caT('Test fertig. Klang alles sauber?');
              btnStartLoopback.disabled = false;
            }, outSel ? outSel.value : '');
          } catch (err) {
            if (statusEl) statusEl.innerText = caT('Fehler: {0}', err.message);
            btnStartLoopback.disabled = false;
          }
        };
      }

      const btnSaveAudio = this.shadowRoot.getElementById('btnSaveAudioDsp');
      if (btnSaveAudio) {
        btnSaveAudio.onclick = () => {
          this._loopback.stop();
          this._stopDevicePreview();
          this._stopRingPreview();
          for (const [kind, id] of [['audioinput', 'selMic'], ['videoinput', 'selCam'], ['audiooutput', 'selOut']]) {
            const sel = this.shadowRoot.getElementById(id);
            if (!sel || (!sel.dataset.touched && sel.value === (caDevicePref(kind) || ''))) continue;
            const opt = sel.selectedOptions[0];
            caSetDevicePref(kind, sel.value, opt ? opt.textContent.replace(/ \(nicht angeschlossen\)$/, '') : '');
          }
          const quality = this.shadowRoot.getElementById('selVoiceQuality');
          safeSetStorage(caVoiceQualityKey(this._hass), quality.value);
          const checkAec = this.shadowRoot.getElementById('checkAec');
          const checkNs = this.shadowRoot.getElementById('checkNs');
          const checkAgc = this.shadowRoot.getElementById('checkAgc');

          this._audioEchoCancellation = checkAec ? checkAec.checked : true;
          this._audioNoiseSuppression = checkNs ? checkNs.checked : true;
          this._audioAutoGain = checkAgc ? checkAgc.checked : true;

          safeSetStorage('ca_dsp_aec', this._audioEchoCancellation ? 'true' : 'false');
          safeSetStorage('ca_dsp_ns', this._audioNoiseSuppression ? 'true' : 'false');
          safeSetStorage('ca_dsp_agc', this._audioAutoGain ? 'true' : 'false');

          this._isAudioModalOpen = false;
    this._isPrivacyModalOpen = false;
    this._privacyOverview = null;
    this._autoSnapshotOnCall = false;
    this._icePrivacyMode = 'no_google';
          this._updateView();
        };
      }

      const btnLeaveRoom = this.shadowRoot.getElementById('btnLeaveRoom');
      if (btnLeaveRoom) {
        btnLeaveRoom.onclick = async () => {
          const ok = await caDialog(this.shadowRoot, {
            title: caT('Raum verlassen?'),
            message: caT('Du kannst später über den Einladungslink wieder beitreten.'),
            confirmText: caT('Verlassen'),
            danger: true,
          });
          if (ok) {
            this._roomId = '';
            safeSetStorage('chatassistant_room_id', '');
            if (this._roomClient) {
              this._roomClient.disconnect();
              this._roomClient = null;
            }
            this._roomPartnerOnline = false;
            this._isRoomModalOpen = false;
            this._updateView();
          }
        };
      }

    } else if (this._call.state === 'calling') {
      container.innerHTML = ConsentDialog.renderCalling(this._escape(this._call.peerName));
      const cancelBtn = this.shadowRoot.getElementById('btnCancelCall');
      if (cancelBtn) cancelBtn.onclick = () => this._terminateCall();

    } else if (this._call.state === 'ringing') {
      container.innerHTML = ConsentDialog.renderIncomingCall(this._call.peerName, this._call.mode, this._call.is_doorbell)
        + caRingNotificationButton(this._rt);
      caWireRingNotification(container, this._rt);
      const vBtn = this.shadowRoot.getElementById('btnAcceptVideo');
      if (vBtn) vBtn.onclick = () => this._acceptCall(true);
      const aBtn = this.shadowRoot.getElementById('btnAcceptAudio');
      if (aBtn) aBtn.onclick = () => this._acceptCall(false);
      const rBtn = this.shadowRoot.getElementById('btnReject');
      if (rBtn) rBtn.onclick = () => this._rejectCall();
      // Keyboard and screen reader users land on "answer" – unless they are
      // busy typing somewhere else on the dashboard (v2.11.35)
      const answer = vBtn || aBtn;
      const active = document.activeElement;
      if (answer && (!active || active === document.body || active === this)) {
        try { answer.focus({ preventScroll: true }); } catch (e) { /* old browsers */ }
      }

      container.querySelectorAll('[data-reply]').forEach((btn) => {
        btn.onclick = () => {
          const text = btn.dataset.reply;
          this._sendQuickReply(text);
        };
      });

    } else if (this._call.state === 'connected') {
      if (this._isConference) {
        container.innerHTML = `
          <div class="stage conference-stage">
            <div class="e2ee-tag"><ha-icon class="ca-i" icon="mdi:lock"></ha-icon> DTLS-SRTP E2EE Mesh • ${this._confHost ? caT('Konferenz bei {0}', this._escape(this._confHost)) : caT('Hauskonferenz')} <span id="confCount">${this._conferenceCountLabel()}</span></div>
            ${this._mediaNoticeHtml()}
            ${this._muteTagsHtml()}
            <div class="door-toast" id="doorToast" style="display: none;"><ha-icon class="ca-i" icon="mdi:lock-open-variant"></ha-icon> ${caT('Haustür entriegelt! ✓')}</div>
            <div class="door-toast" id="snapToast" style="display: none; background: rgba(30, 64, 175, 0.9);"><ha-icon class="ca-i" icon="mdi:camera-iris"></ha-icon> ${caT('Schnappschuss archiviert! ✓')}</div>

            <div class="conference-grid count-${Math.min(this._remoteStreams.size + 1, 6)}" id="conferenceGrid">
              <div class="conf-tile conf-local-tile">
                <video class="conf-video" id="localVideo" autoplay playsinline muted></video>
                <div class="conf-tile-badge"><ha-icon class="ca-i" icon="mdi:map-marker"></ha-icon> ${this._escape(this._shownName())} (${caT('Ich')})<ha-icon class="ca-i ca-tile-mute" id="selfTileMute" icon="mdi:microphone-off"${this._isMuted ? '' : ' hidden'}></ha-icon></div>
              </div>
              ${Array.from(this._remoteStreams.entries()).map(([pid, info]) => this._confTileHtml(pid, info)).join('')}
            </div>

            <div class="subtitles-box" id="subtitlesContainer"></div>

            ${this._faceFxTrayHtml()}
            <div class="action-more" id="actionMore"${this._moreOpen ? '' : ' hidden'}>
              ${this._devBtnHtml()}
              ${this._faceFxBtnHtml()}
              ${this._txBtnHtml()}
              <button class="circle-btn" id="btnSnapshot" title="${caT('Schnappschuss aufnehmen & archivieren')}" aria-label="${caT('Schnappschuss aufnehmen & archivieren')}"><ha-icon icon="mdi:camera-iris"></ha-icon></button>
              ${!this._confHost && this._inviteableFriends().length ? `<button class="circle-btn" id="btnInviteFriend" title="${caT('Freund einladen')}" aria-label="${caT('Freund in die Konferenz einladen')}"><ha-icon icon="mdi:account-plus"></ha-icon></button>` : ''}
              ${this._isConfHost ? `<button class="circle-btn" id="btnMuteAllOthers" title="${caT('Alle anderen stummschalten')}" aria-label="${caT('Alle anderen Teilnehmer stummschalten')}"><ha-icon icon="mdi:microphone-off"></ha-icon></button>` : ''}
            </div>
            <div class="action-bar">
              ${this._muteBtnHtml()}
              ${this._cameraBtnHtml()}
              ${this._flipBtnHtml()}
              ${caScreenShareButton('btnScreenShare', 'circle-btn')}
              ${this._config.door_entity ? `
                <button class="circle-btn door-btn" id="btnDoorUnlock" title="${caT('Haustür öffnen')}" aria-label="${caT('Haustür öffnen')}"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon></button>
              ` : ''}
              ${this._chatBtnHtml()}
              ${this._moreBtnHtml()}
              <button class="circle-btn hangup" id="btnHangup" title="${caT('Konferenz verlassen')}" aria-label="${caT('Konferenz verlassen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
            </div>

            ${this._chatDrawerHtml({ title: caT('Konferenz-Chat & Medien'), placeholder: caT('Nachricht an alle …') })}
          </div>
        `;
      } else {
        container.innerHTML = `
          <div class="stage">
            <div class="e2ee-tag"><ha-icon class="ca-i" icon="mdi:lock"></ha-icon> DTLS-SRTP E2EE ${this._call.is_room ? caT('(Raum-P2P)') : caT('(Lokal)')}</div>
            <div class="call-peer"><span class="call-peer-name">${this._escape(this._call.peerName || '')}</span>${caVersionChip(this._peerVersionCompat(this._call.peerId, this._call.is_room))}<span class="call-clock" id="callClock">${this._callClockText()}</span></div>
            <div class="ca-screen-share-status" role="status"></div>
            ${this._call.mode !== 'video' ? `
              <div class="audio-avatar"><div class="audio-avatar-circle" style="background: ${caMsgAvatarColor(this._call.peerName || '')};">${this._escape(caMsgInitials(this._call.peerName))}</div></div>
            ` : ''}
            ${this._mediaNoticeHtml()}
            ${this._muteTagsHtml()}
            <div class="door-toast" id="doorToast" style="display: none;"><ha-icon class="ca-i" icon="mdi:lock-open-variant"></ha-icon> ${caT('Haustür entriegelt! ✓')}</div>
            <div class="door-toast" id="snapToast" style="display: none; background: rgba(30, 64, 175, 0.9);"><ha-icon class="ca-i" icon="mdi:camera-iris"></ha-icon> ${caT('Schnappschuss archiviert! ✓')}</div>

            <video id="remoteVideo" autoplay playsinline></video>
            ${this._call.mode === 'video' ? `
              <video id="localVideo" autoplay playsinline muted></video>
            ` : ''}

            <div class="subtitles-box" id="subtitlesContainer"></div>

            ${this._call.mode === 'video' ? this._faceFxTrayHtml() : ''}
            <div class="action-more" id="actionMore"${this._moreOpen ? '' : ' hidden'}>
              ${this._devBtnHtml()}
              ${this._call.mode === 'video' ? this._faceFxBtnHtml() : ''}
              ${this._txBtnHtml()}
              ${this._call.mode === 'video' ? `<button class="circle-btn" id="btnSnapshot" title="${caT('Schnappschuss aufnehmen & archivieren')}" aria-label="${caT('Schnappschuss aufnehmen & archivieren')}"><ha-icon icon="mdi:camera-iris"></ha-icon></button>` : ''}
            </div>
            <div class="action-bar">
              ${this._muteBtnHtml()}
              ${this._call.mode === 'video' ? `${this._cameraBtnHtml()}${this._flipBtnHtml()}${caScreenShareButton('btnScreenShare', 'circle-btn')}` : ''}
              ${this._config.door_entity ? `
                <button class="circle-btn door-btn" id="btnDoorUnlock" title="${caT('Haustür öffnen')}" aria-label="${caT('Haustür öffnen')}"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon></button>
              ` : ''}
              ${this._chatBtnHtml()}
              ${this._moreBtnHtml()}
              <button class="circle-btn hangup" id="btnHangup" title="${caT('Auflegen')}" aria-label="${caT('Auflegen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
            </div>

            ${this._chatDrawerHtml({ title: caT('Chat & Medien · E2EE'), allowCamera: this._call.mode === 'video', secure: true })}
          </div>
        `;
        this._startCallClock();
      }

      this._bindMediaElements();
      this._updateSubtitles();
      this._updateChatList();

      const txBtn = this.shadowRoot.getElementById('btnTranscribe');
      if (txBtn) txBtn.onclick = () => this._onTxButton();
      this._renderTxUi();
      const muteBtn = this.shadowRoot.getElementById('btnMute');
      if (muteBtn) muteBtn.onclick = () => this._toggleMute();
      const devBtn = this.shadowRoot.getElementById('btnDevices');
      if (devBtn) devBtn.onclick = (ev) => { ev.stopPropagation(); this._toggleDeviceMenu(); };
      const moreBtn = this.shadowRoot.getElementById('btnMore');
      if (moreBtn) moreBtn.onclick = () => this._toggleMore();
      const flipBtn = this.shadowRoot.getElementById('btnFlipCamera');
      if (flipBtn) flipBtn.onclick = () => this._flipCamera();
      const camBtn = this.shadowRoot.getElementById('btnCamera');
      if (camBtn) camBtn.onclick = () => this._toggleVideo();
      const shareBtn = this.shadowRoot.getElementById('btnScreenShare');
      if (shareBtn) shareBtn.onclick = () => this._toggleScreenShare();
      const faceFxBtn = this.shadowRoot.getElementById('btnFaceFx');
      if (faceFxBtn) faceFxBtn.onclick = () => this._toggleFaceFxTray();
      this._bindFaceFxTray();
      const snapBtnCall = this.shadowRoot.getElementById('btnSnapshot');
      if (snapBtnCall) {
        snapBtnCall.onclick = () => {
          const remoteVideo = this.shadowRoot.getElementById('remoteVideo');
          const localVideo = this.shadowRoot.getElementById('localVideo');
          const confVideo = this.shadowRoot.querySelector('.conf-video');
          const targetVideo = (remoteVideo && remoteVideo.videoWidth > 0) ? remoteVideo : (confVideo && confVideo.videoWidth > 0 ? confVideo : localVideo);
          if (targetVideo) {
            this._captureAndSaveSnapshot(targetVideo, 'manual');
            const toast = this.shadowRoot.getElementById('snapToast');
            if (toast) {
              toast.style.display = 'block';
              setTimeout(() => { if (toast) toast.style.display = 'none'; }, 2200);
            }
          }
        };
      }
      const doorBtn = this.shadowRoot.getElementById('btnDoorUnlock');
      if (doorBtn) doorBtn.onclick = () => this._triggerDoorOpen();
      const chatBtn = this.shadowRoot.getElementById('btnChatToggle');
      if (chatBtn) chatBtn.onclick = () => this._toggleChat();
      const hangBtn = this.shadowRoot.getElementById('btnHangup');
      if (hangBtn) hangBtn.onclick = () => this._terminateCall();
      const inviteBtn = this.shadowRoot.getElementById('btnInviteFriend');
      if (inviteBtn) inviteBtn.onclick = () => this._inviteFriendToConference();
      const muteAllBtn = this.shadowRoot.getElementById('btnMuteAllOthers');
      if (muteAllBtn && this._hass) {
        muteAllBtn.onclick = async () => {
          try {
            const res = await this._hass.callWS({ type: 'chatassistant/conference/mute_all', station_id: this._stationId });
            caToast(this.shadowRoot, caT('{0} Teilnehmer stummgeschaltet.', res && res.muted_count ? res.muted_count : caT('Andere')), 'success', 3000);
          } catch (err) {
            caToast(this.shadowRoot, (err && err.message) || caT('Stummschalten fehlgeschlagen.'), 'error');
          }
        };
      }

      this._bindChatControls();
    }
  }

