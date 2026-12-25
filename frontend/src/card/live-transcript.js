  _attachTranscript(event) {
    if (!event || !event.filename) return;
    const history = this._callHistory || [];
    if (event.is_conference && !event.partial) {
      // Left early, got the part so far: now the whole conference (v2.11.50)
      const early = history.find((h) => h.conference && h.transcriptPartial && Date.now() - h.timestamp < 24 * 3600 * 1000);
      if (early) {
        caKeywords.attach(this._hass?.user?.id, event.filename, early.transcriptFile);
        early.transcriptFile = event.filename;
        early.transcriptLines = event.lines || 0;
        early.transcriptPartial = false;
        this._persistHistory();
        if (!this._call) this._updateView();
        return;
      }
    }
    caKeywords.attach(this._hass?.user?.id, event.filename);
    // The file arrives right after the call: newest entry without a transcript,
    // preferably the same partner, from the last few minutes
    const recent = history.filter((h) => !h.transcriptFile && Date.now() - h.timestamp < 10 * 60 * 1000);
    const names = String(event.peer_name || '').toLowerCase();
    // Conference transcripts belong to the conference entry, never to an
    // earlier call with one of its participants (v2.11.25)
    const target = event.is_conference
      ? recent.find((h) => h.conference)
      : (recent.find((h) => !h.conference && h.peerName && names.includes(String(h.peerName).toLowerCase()))
        || recent.find((h) => !h.conference));
    if (target) {
      target.transcriptFile = event.filename;
      target.transcriptLines = event.lines || 0;
      target.transcriptPartial = Boolean(event.partial);
    } else {
      // No matching entry (e.g. conference): add one so the transcript is reachable
      const item = {
        id: `call_${Date.now()}`,
        timestamp: Date.now(),
        peerName: event.peer_name || caT('Gespräch'),
        mode: 'audio',
        status: 'connected',
        duration: 0,
        transcriptFile: event.filename,
        transcriptLines: event.lines || 0,
        transcriptPartial: Boolean(event.partial),
        conference: Boolean(event.is_conference),
      };
      this._callHistory = [item, ...history].slice(0, 50);
    }
    this._persistHistory();
    if (!this._call) this._updateView();
  }

  async _openTranscript(item) {
    if (!item || !item.transcriptFile || !this._hass) return;
    let text;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/transcript/get', filename: item.transcriptFile });
      text = res && res.text;
    } catch (err) {
      const gone = err && err.code === 'not_found';
      caToast(this.shadowRoot, gone
        ? caT('Dieses Protokoll gibt es nicht mehr (Home Assistant behält die neuesten 200).')
        : caT('Protokoll konnte nicht geladen werden.'), 'error');
      if (gone) {
        caKeywords.set(this._hass?.user?.id, item.transcriptFile, '');
        item.transcriptFile = null;
        this._persistHistory();
        this._updateView();
      }
      return;
    }
    this._showTranscriptDialog({
      title: caT('Protokoll – {0}{1}', item.peerName || caT('Gespräch'), item.transcriptPartial ? caT(' (bis zum Verlassen)') : ''),
      text: text || '',
      filename: item.transcriptFile,
      timestamp: item.timestamp,
      find: item.find,
    });
  }

  /**
   * Try the transcription without a call (v2.60.0): speak or type, switch
   * between up to three people and save it as a protocol, which can then be
   * evaluated like a real one.
   */
  async _openTxTest() {
    const root = (this._uiRoot && this._uiRoot()) || this.shadowRoot;
    if (!root || !this._hass) return;
    caUiStyle(root);
    const names = [caT('Ich'), caT('Person 2'), caT('Person 3')];
    try {
      const own = (this._hass.user && this._hass.user.name) || '';
      if (own) names[0] = own.split(' ')[0];
    } catch (e) { /* keep default */ }
    const st = { speaker: 0, count: 2, lines: [], live: '', stream: null, engine: null, running: false };
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog ca-tx-dialog ca-txt" role="dialog" aria-modal="true" aria-label="${caT('Transkription testen')}">
      <div class="ca-tx-top"><h3>${caT('Transkription testen')}</h3><button type="button" class="ca-tx-x" data-act="close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <p>${caT('Wähle, wer gerade spricht, und sprich oder tippe. Gespeichert landet es unter „Protokolle“ und lässt sich dort auswerten.')}</p>
      <div class="ca-tx-label">${caT('Personen')}</div>
      <div class="ca-txt-people"></div>
      <div class="ca-txt-lines" aria-live="polite"></div>
      <div class="ca-txt-status"></div>
      <div class="ca-tx-tools">
        <button type="button" class="ca-btn-filled" data-act="mic"><ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Sprechen')}</span></button>
        <input type="text" class="ca-txt-input" placeholder="${caT('Oder hier tippen und Enter')}" enterkeyhint="send" />
      </div>
      <div class="ca-dialog-actions ca-tx-foot">
        <button type="button" class="ca-btn-text" data-act="clear">${caT('Leeren')}</button>
        <button type="button" class="ca-btn-filled" data-act="save" disabled><ha-icon icon="mdi:content-save-outline"></ha-icon><span>${caT('Als Protokoll speichern')}</span></button>
      </div></div>`;
    const $ = (sel) => back.querySelector(sel);
    const people = $('.ca-txt-people');
    const list = $('.ca-txt-lines');
    const status = $('.ca-txt-status');
    const colors = ['var(--ca-primary)', 'var(--ca-green, #22c55e)', 'var(--ca-orange, #f59e0b)'];
    const renderPeople = () => {
      people.innerHTML = names.slice(0, st.count).map((n, i) => `
        <div class="ca-txt-person ${i === st.speaker ? 'active' : ''}" style="--who:${colors[i]}">
          <button type="button" data-speaker="${i}" aria-pressed="${i === st.speaker}" title="${caT('{0} spricht', caEscape(n))}"><ha-icon icon="mdi:account-voice"></ha-icon></button>
          <input type="text" data-name="${i}" value="${caEscape(n)}" maxlength="40" aria-label="${caT('Name Person {0}', i + 1)}" />
        </div>`).join('') + (st.count < 3
        ? `<button type="button" class="ca-txt-add" data-act="add" title="${caT('Dritte Person')}"><ha-icon icon="mdi:account-plus-outline"></ha-icon></button>`
        : `<button type="button" class="ca-txt-add" data-act="remove" title="${caT('Dritte Person entfernen')}"><ha-icon icon="mdi:account-minus-outline"></ha-icon></button>`);
    };
    const renderLines = () => {
      const color = (who) => colors[Math.max(0, names.indexOf(who))] || colors[0];
      list.innerHTML = (st.lines.length || st.live ? '' : `<div class="ca-txt-empty">${caT('Noch nichts gesagt.')}</div>`)
        + st.lines.map((l, i) => `<div class="ca-txt-line" style="--who:${color(l.sender)}"><b>${caEscape(l.sender)}:</b> <span>${caEscape(l.text)}</span><button type="button" data-del="${i}" aria-label="${caT('Zeile löschen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>`).join('')
        + (st.live ? `<div class="ca-txt-line live" style="--who:${colors[st.speaker]}"><b>${caEscape(names[st.speaker])}:</b> <span>${caEscape(st.live)} …</span></div>` : '');
      list.scrollTop = list.scrollHeight;
      $('[data-act="save"]').disabled = !st.lines.length;
    };
    const add = (text) => {
      const clean = String(text || '').trim();
      if (!clean) return;
      st.lines.push({ sender: names[st.speaker] || caT('Person {0}', st.speaker + 1), text: clean, time: Date.now() / 1000 });
      st.live = '';
      renderLines();
    };
    const stopMic = () => {
      st.running = false;
      if (st.engine) { st.engine.stop(); st.engine = null; }
      if (st.stream) { st.stream.getTracks().forEach((t) => t.stop()); st.stream = null; }
      st.live = '';
      const btn = $('[data-act="mic"]');
      btn.innerHTML = `<ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Sprechen')}</span>`;
      btn.classList.remove('rec');
      renderLines();
    };
    const startMic = async () => {
      const btn = $('[data-act="mic"]');
      btn.disabled = true;
      try {
        const mic = await caResolveDevice('audioinput');
        st.stream = await caCapture({
          audio: mic.id ? { deviceId: { exact: mic.id } } : true,
        });
      } catch (err) {
        btn.disabled = false;
        status.textContent = window.isSecureContext === false
          ? caT('Ohne HTTPS gibt der Browser das Mikrofon nicht frei. Tippen geht trotzdem.')
          : caT('Mikrofon nicht verfügbar oder nicht erlaubt. Tippen geht trotzdem.');
        return;
      }
      const engine = new TranscriptionEngine({
        getHass: () => this._hass,
        onLocal: (text, isFinal) => {
          if (isFinal) add(text);
          else { st.live = String(text || '').trim(); renderLines(); }
        },
        onChange: () => {},
      });
      engine.configure((this._originConfig && this._originConfig.transcription) || this._config.transcription || 'auto');
      engine.prime();
      st.engine = engine;
      st.running = true;
      await engine.start(st.stream, false, { speaker: names[st.speaker], hideOutput: true });
      btn.disabled = false;
      if (!st.running) return;
      if (engine.mode === 'off') {
        status.textContent = caT('Keine Spracherkennung verfügbar (weder Home Assistant noch Browser). Tippen geht trotzdem.');
        stopMic();
        return;
      }
      status.textContent = engine.mode === 'ha'
        ? caT('Erkennung: {0}', engine.engineName)
        : caT('Erkennung: Spracherkennung des Browsers');
      btn.innerHTML = `<ha-icon icon="mdi:stop"></ha-icon><span>${caT('Stopp')}</span>`;
      btn.classList.add('rec');
    };
    const close = () => { stopMic(); back.remove(); };
    back.addEventListener('click', async (ev) => {
      if (ev.target === back) { close(); return; }
      const sp = ev.target.closest('[data-speaker]');
      if (sp) {
        st.speaker = Number(sp.dataset.speaker);
        if (st.engine) st.engine._speaker = names[st.speaker];
        renderPeople();
        renderLines();
        return;
      }
      const del = ev.target.closest('[data-del]');
      if (del) { st.lines.splice(Number(del.dataset.del), 1); renderLines(); return; }
      const act = ev.target.closest('[data-act]');
      if (!act) return;
      const what = act.dataset.act;
      if (what === 'close') close();
      else if (what === 'add') { st.count = 3; renderPeople(); }
      else if (what === 'remove') { st.count = 2; if (st.speaker > 1) st.speaker = 0; renderPeople(); }
      else if (what === 'clear') { st.lines = []; st.live = ''; renderLines(); }
      else if (what === 'mic') { if (st.running) stopMic(); else startMic(); }
      else if (what === 'save') {
        act.disabled = true;
        try {
          const res = await this._hass.callWS({ type: 'chatassistant/transcript/save_test', station_id: this._stationId, lines: st.lines });
          if (!res || !res.filename) throw new Error('not saved');
          close();
          caToast(this.shadowRoot, caT('Testgespräch als Protokoll gespeichert.'), 'success');
          this._loadTranscripts();
          this._openTranscript({ transcriptFile: res.filename, peerName: caT('Testgespräch'), timestamp: Date.now() });
        } catch (err) {
          act.disabled = false;
          caToast(this.shadowRoot, err && err.code === 'transcripts_disabled'
            ? caT('Protokolle speichern ist ausgeschaltet (Integration → Konfigurieren → Datenschutz).')
            : caT('Speichern hat nicht geklappt.'), 'error');
        }
      }
    });
    back.addEventListener('input', (ev) => {
      const field = ev.target.closest('[data-name]');
      if (!field) return;
      const i = Number(field.dataset.name);
      const old = names[i];
      names[i] = field.value.trim().slice(0, 40) || caT('Person {0}', i + 1);
      st.lines.forEach((l) => { if (l.sender === old) l.sender = names[i]; });
      if (st.engine && i === st.speaker) st.engine._speaker = names[i];
      renderLines();
    });
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') { close(); return; }
      if (ev.key === 'Enter' && !ev.isComposing && ev.target.classList.contains('ca-txt-input')) {
        add(ev.target.value);
        ev.target.value = '';
      }
    });
    renderPeople();
    renderLines();
    root.appendChild(back);
    $('.ca-txt-input').focus();
  }

  _downloadText(text, name) {
    try {
      const blob = new Blob([text || ''], { type: 'text/plain;charset=utf-8' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    } catch (err) {
      caToast(this.shadowRoot, caT('Herunterladen ist in diesem Browser nicht möglich.'), 'error');
    }
  }

  _fileStamp(ts) {
    const d = new Date(ts || Date.now());
    const p2 = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}_${p2(d.getHours())}${p2(d.getMinutes())}`;
  }

  // Lines so far: from Home Assistant (everyone in the call), in room calls
  // from what this card has seen itself
  async _liveTranscriptText() {
    let entries = null;
    if (this._signaling && !(this._call && this._call.is_room)) {
      try {
        const res = await this._signaling.currentTranscript();
        if (res && res.active) entries = res.entries || [];
      } catch (err) {
        entries = null;
      }
    }
    if (!entries) entries = this._transcription ? this._transcription.log : [];
    const clock = (t) => {
      const n = Number(t);
      if (!n) return '--:--:--';
      return new Date(n > 1e12 ? n : n * 1000).toLocaleTimeString(caLocale());
    };
    return entries.map((e) => `[${clock(e.time)}] ${e.sender}: ${e.text}`).join('\n');
  }

  _openLiveTranscript() {
    const who = this._isConference ? caT('Hauskonferenz') : ((this._call && this._call.peerName) || caT('Gespräch'));
    this._showTranscriptDialog({ title: caT('Verlauf – {0}', who), live: true, timestamp: Date.now() });
  }

  // Transcript viewer: read, download, let a conversation agent work on it
  // (summary, tasks, minutes, translation or an own question; v2.11.50)
  async _showTranscriptDialog({ title, text = '', filename = null, timestamp = Date.now(), live = false, find = '' }) {
    const root = this.shadowRoot;
    if (!root) return;
    caUiStyle(root);
    const prev = root.querySelector('.ca-tx-backdrop');
    if (prev && prev._close) prev._close();
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop ca-tx-backdrop';
    const user = this._hass?.user?.id;
    const slot = user && (live ? `live:${this._callStartTime}` : filename);
    back.innerHTML = `<div class="ca-dialog ca-tx-dialog" role="dialog" aria-modal="true" aria-label="${caEscape(title)}">
      <div class="ca-tx-top"><h3>${caEscape(title)}</h3><button type="button" class="ca-tx-x" data-act="close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      ${live ? `<p>${caT('Wird laufend ergänzt. Das vollständige Protokoll steht nach dem Gespräch unter „Protokolle“.')}</p>` : ''}
      <pre class="ca-dialog-pre ca-tx-text" tabindex="0"></pre>
      ${slot ? `<label class="ca-tx-label" for="caTxKeywords">${caT('Deine Stichworte')}</label>
      <textarea id="caTxKeywords" class="ca-tx-keywords" rows="2" maxlength="${CA_KEYWORDS_MAX}" aria-describedby="caTxKeywordsHint" placeholder="${caT('z. B. Angebot bis Freitag, Werkstatt zurückrufen')}"></textarea>
      <p class="ca-tx-hint" id="caTxKeywordsHint">${caKeywordsHint()}</p>` : ''}
      <div class="ca-tx-label">${caT('KI-Assistent')}</div>
      <div class="ca-tx-tools">
        <select class="ca-tx-action" aria-label="${caT('Was soll der KI-Assistent tun?')}">
          <option value="summary">${caT('Zusammenfassen')}</option>
          <option value="tasks">${caT('Aufgaben &amp; Termine')}</option>
          <option value="minutes">${caT('Protokoll mit Beschlüssen')}</option>
          <option value="translate">${caT('Ins Englische übersetzen')}</option>
          <option value="custom">${caT('Eigene Frage …')}</option>
        </select>
        <select class="ca-tx-agent" aria-label="${caT('KI-Assistent')}" hidden></select>
        <button type="button" class="ca-btn-filled" data-act="ai"><ha-icon icon="mdi:creation"></ha-icon> ${caT('Auswerten')}</button>
      </div>
      <input type="text" class="ca-tx-prompt" placeholder="${caT('Frage oder Anweisung an den KI-Assistenten')}" hidden />
      <div class="ca-tx-result" hidden>
        <p class="ca-tx-result-head"></p>
        <pre class="ca-dialog-pre" tabindex="0"></pre>
      </div>
      <div class="ca-dialog-actions ca-tx-foot">
        <button type="button" class="ca-btn-text" data-act="dl-result" hidden>${caT('Ergebnis laden')}</button>
        <span class="ca-tx-dl-group">
        <select class="ca-tx-format" aria-label="${caT('Dateiformat')}">
          <option value="txt">${caT('Text (.txt)')}</option>
          <option value="md">${caT('Markdown (.md)')}</option>
          <option value="vtt">${caT('Untertitel (.vtt)')}</option>
        </select>
        <button type="button" class="ca-btn-filled" data-act="dl"><ha-icon icon="mdi:download"></ha-icon> ${caT('Herunterladen')}</button>
        </span>
      </div></div>`;
    const q = (sel) => back.querySelector(sel);
    const textEl = q('.ca-tx-text');
    const actionSel = q('.ca-tx-action');
    const agentSel = q('.ca-tx-agent');
    const promptEl = q('.ca-tx-prompt');
    const aiBtn = q('[data-act="ai"]');
    const resultBox = q('.ca-tx-result');
    const resultHead = q('.ca-tx-result-head');
    const resultPre = q('.ca-tx-result pre');
    const dlResult = q('[data-act="dl-result"]');
    const keywordsEl = q('.ca-tx-keywords');
    if (keywordsEl) {
      keywordsEl.value = caKeywords.get(user, slot);
      let warned = false;
      keywordsEl.oninput = () => {
        if (caKeywords.set(user, slot, keywordsEl.value) || warned) return;
        warned = true;
        caToast(root, caT('Dieser Browser speichert deine Stichworte nicht. Sie gelten nur, solange dieses Fenster offen ist.'), 'error');
      };
    }
    let current = text;
    let result = '';
    let timer = null;
    const base = `Gespraech_${this._fileStamp(timestamp)}`;
    const show = (value) => {
      current = value;
      const atBottom = textEl.scrollHeight - textEl.scrollTop - textEl.clientHeight < 24;
      textEl.textContent = value || (live ? caT('Noch nichts mitgeschrieben – sobald jemand spricht, erscheint es hier.') : caT('(leer)'));
      if (live && atBottom) textEl.scrollTop = textEl.scrollHeight;
      if (find && value) {
        // Not in the title line, the search skips it as well
        const body = Math.max(value.indexOf('\n'), 0);
        textEl.innerHTML = caEscape(value.slice(0, body)) + caMsgHighlight(value.slice(body), find);
      }
    };
    const close = () => {
      clearInterval(timer);
      back.remove();
    };
    back._close = close;
    show(text);
    if (live) {
      show(await this._liveTranscriptText());
      timer = setInterval(async () => {
        if (!back.isConnected) { clearInterval(timer); return; }
        show(await this._liveTranscriptText());
      }, 3000);
    }
    actionSel.onchange = () => {
      promptEl.hidden = actionSel.value !== 'custom';
      if (!promptEl.hidden) promptEl.focus();
    };
    aiBtn.onclick = async () => {
      const action = actionSel.value;
      const prompt = promptEl.value.trim();
      if (action === 'custom' && !prompt) {
        promptEl.focus();
        return;
      }
      if (!current.trim()) {
        caToast(root, caT('Es gibt noch nichts auszuwerten.'), 'info');
        return;
      }
      if (action === 'brainstorm') {
        this._openBrainstormPicker({
          filename: filename && !live ? filename : null, text: current, agentId: agentSel.value || '', title,
        });
        return;
      }
      aiBtn.disabled = true;
      resultBox.hidden = false;
      dlResult.hidden = true;
      resultHead.textContent = caT('{0} – der Assistent arbeitet …', actionSel.selectedOptions[0].textContent);
      // The backend evaluates longer transcripts part by part (long_transcripts.py)
      resultPre.textContent = current.length > 20000 ? caT('Das Gespräch ist lang und wird in Abschnitten ausgewertet. Das dauert länger.') : '';
      const msg = { type: 'chatassistant/transcript/process', action, prompt, agent_id: agentSel.value || '' };
      if (filename && !live) msg.filename = filename;
      else msg.text = current;
      const keywords = action === 'translate' ? '' : (keywordsEl?.value.trim() || '');
      if (keywords) msg.keywords = keywords;
      try {
        const res = await this._hass.callWS(msg);
        result = (res && res.text) || '';
        resultHead.textContent = `${actionSel.selectedOptions[0].textContent}${agentSel.hidden ? '' : ` · ${agentSel.selectedOptions[0].textContent}`}${keywords ? ` · ${caT('mit deinen Stichworten')}` : ''}`;
        resultPre.textContent = result;
        dlResult.hidden = !result;
      } catch (err) {
        resultHead.textContent = caT('Der KI-Assistent konnte das nicht erledigen.');
        resultPre.textContent = (err && err.message) || String(err);
      } finally {
        aiBtn.disabled = false;
      }
    };
    back.addEventListener('click', (ev) => {
      if (ev.target === back) { close(); return; }
      const act = ev.target.closest('[data-act]');
      if (!act) return;
      if (act.dataset.act === 'close') close();
      else if (act.dataset.act === 'dl') {
        const fmt = q('.ca-tx-format').value;
        safeSetStorage('chatassistant_tx_format', fmt);
        this._downloadText(this._transcriptExport(current, fmt, title), `${base}.${fmt}`);
      }
      else if (act.dataset.act === 'dl-result') this._downloadText(result, `${base}_${actionSel.value}.txt`);
    });
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') close();
      if (ev.key === 'Enter' && ev.target === promptEl && !ev.isComposing) aiBtn.click();
    });
    const fmtSel = q('.ca-tx-format');
    const lastFmt = safeGetStorage('chatassistant_tx_format', 'txt');
    if (['txt', 'md', 'vtt'].includes(lastFmt)) fmtSel.value = lastFmt;
    root.appendChild(back);
    q('[data-act="dl"]').focus();
    const mark = textEl.querySelector('mark');
    if (mark) textEl.scrollTop += mark.getBoundingClientRect().top - textEl.getBoundingClientRect().top - textEl.clientHeight / 3;
    // Brainstorm installed: one more choice in the list (v2.61.1)
    this._loadMessageTargets().then(() => {
      if (!this._msgTargets || !this._msgTargets.brainstorm || actionSel.querySelector('[value="brainstorm"]')) return;
      const opt = document.createElement('option');
      opt.value = 'brainstorm';
      opt.textContent = caT('Nach Brainstorm (mit Kategorien)');
      actionSel.insertBefore(opt, actionSel.querySelector('[value="custom"]'));
    });
    // Several conversation agents installed: let the user pick one
    if (this._hass) {
      try {
        const res = await this._hass.callWS({ type: 'conversation/agent/list' });
        // The built-in Home Assistant agent only knows device commands
        const agents = ((res && res.agents) || []).filter((a) => !['homeassistant', 'conversation.home_assistant'].includes(a.id));
        if (agents.length) {
          // Preselect: the user's last choice, else the default from the options (D5)
          await this._loadMessageTargets();
          const preset = (this._msgTargets && this._msgTargets.agent) || '';
          agentSel.innerHTML = agents.map((a) => `<option value="${caEscape(a.id)}">${caEscape(a.name || a.id)}${a.id === preset ? caT(' (Standard)') : ''}</option>`).join('');
          const last = safeGetStorage('chatassistant_tx_agent', '');
          if (agents.some((a) => a.id === last)) agentSel.value = last;
          else if (agents.some((a) => a.id === preset)) agentSel.value = preset;
          agentSel.hidden = agents.length < 2;
          agentSel.onchange = () => safeSetStorage('chatassistant_tx_agent', agentSel.value);
        }
      } catch (err) {
        agentSel.hidden = true;
      }
    }
  }

