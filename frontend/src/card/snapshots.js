  // Saves the call history; inline photos (base64) can outgrow the browser's
  // storage, so on a full quota they are dropped, oldest first
  _persistHistory() {
    const list = this._callHistory || [];
    const save = (items) => {
      try {
        window.localStorage.setItem('chatassistant_call_history', JSON.stringify(items));
        return true;
      } catch (e) {
        return false;
      }
    };
    if (typeof window === 'undefined' || !window.localStorage || save(list)) return;
    const slim = list.map((h) => ({ ...h }));
    for (let i = slim.length - 1; i >= 0; i -= 1) {
      if (!slim[i].snapshotData) continue;
      slim[i].snapshotData = null;
      if (save(slim)) {
        this._callHistory = slim;
        return;
      }
    }
    console.warn('[ChatAssistant] Call history could not be saved (browser storage full).');
  }

  _addCallHistory(peerName, mode, status, duration = 0, snapUrl = null, snapData = null) {
    const callId = `call_${Date.now()}`;
    this._activeCallHistoryId = callId;
    const resolvedUrl = snapUrl || this._currentCallSnapshotUrl || null;
    const resolvedData = snapData || (!resolvedUrl ? this._currentCallSnapshot : null) || null;
    const item = {
      id: callId,
      timestamp: Date.now(),
      peerName: peerName || caT('Unbekannt'),
      mode: mode || 'video',
      status: status || 'connected',
      duration: duration || 0,
      snapshotUrl: resolvedUrl,
      snapshotData: resolvedData,
    };
    this._callHistory = [item, ...(this._callHistory || [])].slice(0, 50);
    this._persistHistory();
    this._currentCallSnapshot = null;
    this._currentCallSnapshotUrl = null;
    // Room calls never pass Home Assistant: report them to the call log
    if (this._call && this._call.is_room && this._callLog && this._callLog.enabled && status !== 'quick_reply') {
      this._hass.callWS({ type: 'chatassistant/call_log/add', station_id: this._stationId, source: 'room',
        items: [{ timestamp: item.timestamp - (item.duration || 0) * 1000, peerName: item.peerName, mode: item.mode, status: item.status, duration: item.duration }] }).catch(() => {});
    }
    clearTimeout(this._callLogTimer);
    this._callLogTimer = setTimeout(() => this._loadCallLog(), 1500);
  }

  async _clearCallHistory() {
    const count = (this._callHistory || []).length;
    if (!count) return;
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Verlauf leeren?'),
      message: count === 1 ? caT('Ein Eintrag wird auf diesem Gerät entfernt. Gespeicherte Protokolle und Schnappschüsse bleiben in Home Assistant.') : caT('{0} Einträge werden auf diesem Gerät entfernt. Gespeicherte Protokolle und Schnappschüsse bleiben in Home Assistant.', count),
      confirmText: caT('Leeren'),
      danger: true,
    });
    if (!ok) return;
    this._callHistory = [];
    safeSetStorage('chatassistant_call_history', '[]');
    this._updateView();
  }

  _captureAndSaveSnapshot(videoElement, reason = 'auto') {
    if (!videoElement) return;
    const stream = videoElement.srcObject;
    if (stream && (stream === this._webrtc?.screenStream || this._webrtc?.isRemoteScreen(stream))) return;
    const snap = this._chat ? this._chat.captureSnapshot(videoElement) : null;
    if (!snap) return;
    this._currentCallSnapshot = snap;

    if (this._hass && this._hass.connection) {
      const ts = Date.now();
      const peerName = this._call ? this._call.peerName : caT('Besucher');
      this._hass.connection.sendMessagePromise({
        type: 'chatassistant/save_snapshot',
        station_id: this._stationId,
        image: snap,
        timestamp: ts,
        peer_name: peerName,
      }).then((res) => {
        if (res && res.url) {
          this._currentCallSnapshotUrl = res.url;
          if (this._activeCallHistoryId && this._callHistory) {
            const found = this._callHistory.find((h) => h.id === this._activeCallHistoryId);
            if (found) {
              found.snapshotUrl = res.url;
              found.snapshotData = null; // the server copy replaces the inline one
              this._persistHistory();
              // Taken mid-call: the history is redrawn after hanging up (v2.11.38)
              if (!this._call) this._updateView();
            }
          }
        }
      }).catch((err) => {
        console.warn('[ChatAssistant] Error archiving snapshot to backend:', err);
      });
    }
  }

  async _deleteSnapshot(item) {
    if (!item) return;
    if (item.snapshotUrl && this._hass && this._hass.connection) {
      const filename = item.snapshotUrl.split('/').pop();
      try {
        await this._hass.connection.sendMessagePromise({
          type: 'chatassistant/delete_snapshot',
          station_id: this._stationId,
          filename: filename,
        });
      } catch (err) {
        console.warn('[ChatAssistant] Could not delete snapshot on backend:', err);
      }
    }
    item.snapshotUrl = null;
    item.snapshotData = null;
    this._persistHistory();
    this._activeSnapshotModal = null;
    this._updateView();
  }

  _sendQuickReply(text) {
    if (!this._call) return;
    this._audioSynth.stop();
    const peerId = this._call.peerId;
    const reason = `${CA_QUICK_REPLY_PREFIX}${text}`;
    const chatText = `⚡ ${reason}`;
    if (this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('CHAT', { text: chatText, timestamp: Date.now() });
      this._roomClient.sendSignal('REJECT', { reason });
    } else if (this._signaling) {
      Promise.resolve(this._signaling.sendChatMessage(peerId, chatText)).catch(() => {});
      this._signaling.sendReject(peerId, reason).catch(() => {});
    }
    this._addCallHistory(
      this._call.peerName,
      this._call.mode,
      'quick_reply',
      0,
      this._currentCallSnapshotUrl,
      this._currentCallSnapshot
    );
    caToast(this.shadowRoot, caT('Schnellantwort gesendet:\n„{0}“', text), 'success');
    this._terminateCall();
  }

  async _triggerDoorOpen() {
    const entity = this._config.door_entity;
    if (!entity || !this._hass) return;
    const domain = entity.split('.')[0];
    let service = 'turn_on';
    if (domain === 'lock') service = 'unlock';
    else if (domain === 'button') service = 'press';

    try {
      await this._hass.callService(domain, service, { entity_id: entity });
      const toast = this.shadowRoot.getElementById('doorToast');
      if (toast) {
        toast.style.display = 'block';
        setTimeout(() => { if (toast) toast.style.display = 'none'; }, 2400);
      }
    } catch (err) {
      caToast(this.shadowRoot, caT('Türöffner hat nicht reagiert: {0}', err.message), 'error');
    }
  }

