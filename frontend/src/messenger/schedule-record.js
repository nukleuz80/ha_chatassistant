  async _confirmSched() {
    const chat = this._open;
    const textarea = this.shadowRoot.querySelector('textarea');
    const input = this.shadowRoot.querySelector('.sched-input');
    const text = (textarea.value || '').trim();
    if (!chat || !text || !input) return;
    const due = new Date(input.value);
    if (!input.value || Number.isNaN(due.getTime())) { this._toast(caT('Bitte Datum und Uhrzeit wählen.')); return; }
    if (due.getTime() < Date.now() + 30000) { this._toast(caT('Der Zeitpunkt liegt in der Vergangenheit.')); return; }
    if (text.length > CA_MSG_TEXT_MAX) { this._toast(caT('Die Nachricht ist zu lang: {0} von höchstens {1} Zeichen.', text.length, CA_MSG_TEXT_MAX)); return; }
    try {
      await this._hass.callWS({ type: 'chatassistant/messenger/schedule', module: chat.module, chat_id: String(chat.id), chat_name: chat.name || '', text, due: due.toISOString() });
      this._draftLinkDismissed.delete(this._chatKey(chat.module, chat.id));
      textarea.value = '';
      this._autoGrow(textarea);
      this._closeSchedPop();
      this._renderComposer();
      this._toast(caT('Geplant: {0}', caSchedLabel(due.getTime())), true);
      setTimeout(() => this._hideToast(), 2500);
    } catch (err) {
      this._toast(caT('Planen fehlgeschlagen: {0}', (err && err.message) || ''));
    }
  }

  async _schedAction(name, el) {
    if (name === 'sched-toggle') { this._schedOpen = !this._schedOpen; this._renderSched(); return; }
    if (name === 'sched-close') { this._closeSchedPop(); return; }
    if (name === 'sched-confirm') { this._confirmSched(); return; }
    if (name === 'sched-chip') {
      const input = this.shadowRoot.querySelector('.sched-input');
      if (input) input.value = el.dataset.due;
      this._confirmSched();
      return;
    }
    const action = name === 'sched-now' ? 'send_now' : 'cancel';
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/schedule_update', schedule_id: el.dataset.id, action });
      if (action === 'send_now' && res && res.item && res.item.status === 'failed') this._toast(caT('Senden fehlgeschlagen: {0}', res.item.error || ''));
    } catch (err) {
      this._toast(caT('Das hat nicht geklappt: {0}', (err && err.message) || ''));
    }
  }

  async _startRec() {
    if (this._rec || this._sending || !this._open || !this._supports('voice_send')) return;
    if (!this._canRecord()) { this._toast(caT('Aufnehmen wird von diesem Browser nicht unterstützt.')); return; }
    const chat = this._open;
    let stream;
    try {
      stream = await caCapture({ audio: true });
    } catch (err) {
      this._toast(caT('Kein Zugriff auf das Mikrofon (Freigabe im Browser/der App erlauben).'));
      return;
    }
    if (this._rec || this._open !== chat) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    let recording;
    try {
      recording = caVoiceRecorder(stream, this._hass);
    } catch (err) {
      stream.getTracks().forEach((t) => t.stop());
      this._toast(caT('Aufnahme konnte nicht gestartet werden.'));
      return;
    }
    const { recorder, type } = recording;
    const rec = { recorder, stream, chunks: [], start: performance.now(), cancel: false, timer: null };
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      if (this._rec === rec) this._rec = null;
      this._renderComposer();
      if (rec.cancel || !rec.chunks.length || this._open !== chat) return;
      const mime = (recorder.mimeType || type || 'audio/webm').split(';')[0];
      const ext = mime.includes('mp4') ? 'm4a' : (mime.includes('ogg') ? 'ogg' : 'webm');
      this._upload(new File(rec.chunks, `voice.${ext}`, { type: mime }), { voice: true });
    };
    this._rec = rec;
    this._renderComposer();
    const started = caTrackVoice(rec, this._hass, () => this._uploadLimit(), CA_MSG_REC_MAX_MS / 1000, (sec, html) => {
      const clock = this.shadowRoot.querySelector('.rec-time');
      if (clock) clock.innerHTML = caVoiceTime(sec) + html;
    }, () => this._stopRec(false));
    if (!started) this._toast(caT('Aufnahme konnte nicht gestartet werden.'));
  }

  _stopRec(cancel) {
    const rec = this._rec;
    if (!rec) return;
    rec.cancel = cancel;
    try {
      if (rec.recorder.state !== 'inactive') rec.recorder.stop();
    } catch (err) {
      rec.stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      this._rec = null;
      this._renderComposer();
    }
  }

  // ---- media playback and downloads ---------------------------------------

