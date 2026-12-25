  // ---- Message menu (v2.51.0) ----------------------------------------------
  _replyBarInner() {
    if (this._chatEdit) {
      return `<ha-icon class="ca-i" icon="mdi:pencil"></ha-icon><div class="chat-reply-text"><b>${caT('Nachricht bearbeiten')}</b><span>${this._escape(this._chatEdit.text)}</span></div><button type="button" data-reply-cancel title="${caT('Bearbeiten abbrechen')}" aria-label="${caT('Bearbeiten abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
    }
    if (!this._chatReply) return '';
    const { quote, isMe } = this._chatReply;
    const author = isMe ? caT('Du') : quote.name || caT('Partner');
    return `<ha-icon class="ca-i" icon="mdi:reply"></ha-icon><div class="chat-reply-text"><b>${this._escape(author)}</b><span>${this._escape(caChatDisplayText(quote))}</span></div><button type="button" data-reply-cancel title="${caT('Antwort abbrechen')}" aria-label="${caT('Antwort abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
  }

  _renderReplyBar() {
    if (this._broadcastSync('_renderReplyBar')) return;
    const bar = this.shadowRoot && this.shadowRoot.getElementById('chatReplyBar');
    if (!bar) return;
    bar.innerHTML = this._replyBarInner();
    bar.hidden = !this._chatReply && !this._chatEdit;
    const cancel = bar.querySelector('[data-reply-cancel]');
    if (cancel) cancel.onclick = () => this._clearChatReply();
  }

  _clearChatReply() {
    if (!this._chatReply && !this._chatEdit) return;
    const wasEdit = Boolean(this._chatEdit);
    this._chatReply = null;
    this._chatEdit = null;
    this._renderReplyBar();
    if (wasEdit) {
      const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
      if (input && !this._sendingEdit) { input.value = ''; this._syncChatSendState(); }
    }
  }

  /** Sends the edited text instead of a new message (v2.52.0). */
  _sendChatEdit(text) {
    const edit = this._chatEdit;
    const target = this._chatTarget();
    this._sendingEdit = true;
    this._clearChatReply();
    this._sendingEdit = false;
    if (!edit || !target) return;
    const threadId = this._chat._activeThread;
    if (this._chat.applyEdit(threadId, edit.mid, 'me', text)) this._updateChatList();
    this._deliverChatPayload({ text: null, image: null, media: null, edit: { mid: edit.mid, text } }, target)
      .catch(() => caToast(this.shadowRoot, caT('Die Änderung kam nicht an; die Gegenseite sieht noch den alten Text.'), 'error'));
  }

  /** Contacts a message can be forwarded to: the same ones that offer a chat. */
  _forwardTargets() {
    const out = [];
    (this._stations || []).forEach((st) => {
      if (st.station_id === this._stationId) return;
      if (st.friend_id ? st.online === false : !st.public_key) return;
      out.push({ value: st.station_id, label: st.name, room: false });
    });
    if (this._roomPartnerOnline && this._roomClient && this._roomClient._partnerPublicKey) {
      out.push({ value: 'room_partner', label: caT('{0} (Raum)', this._roomName || caT('Kumpel')), room: true });
    }
    return out;
  }

  async _forwardMessage(m) {
    if (this._call || this._isConference) {
      caToast(this.shadowRoot, caT('Weiterleiten geht nach dem Gespräch: Während eines Anrufs bleibt der Chat beim Gesprächspartner.'), 'info', 6000);
      return;
    }
    const targets = this._forwardTargets();
    if (!targets.length) {
      caToast(this.shadowRoot, caT('Gerade ist niemand erreichbar, an den die Nachricht gehen könnte.'), 'info');
      return;
    }
    const choice = await caDialog(this.shadowRoot, {
      title: caT('Weiterleiten an'),
      message: caMessagePreview(m),
      options: targets.map((t) => ({ value: t.value, label: t.label })),
      confirmText: caT('Weiterleiten'),
    });
    if (!choice) return;
    const target = targets.find((t) => t.value === choice);
    if (!target) return;
    // Read a voice message or video before the chat switches
    let file = null;
    if (m.media) {
      try {
        const src = caChatMediaSrc(m.media);
        if (!src) throw new Error();
        const blob = await (await fetch(src)).blob();
        file = new File([blob], m.media.name || m.media.kind || caT('medien'), { type: m.media.mime || blob.type });
      } catch (err) {
        caToast(this.shadowRoot, caT('Die Datei ist nicht mehr verfügbar und kann nicht weitergeleitet werden.'), 'error');
        return;
      }
    }
    if (this._directChat) this._closeDirectChat();
    this._openDirectChat(target.value, target.label, target.room);
    if (file) {
      await this._sendChatMedia(file, { voice: m.media.kind === 'voice', duration: m.media.duration || null, fwd: true });
    } else {
      this._sendChatMessage(m.text || null, caSafeImageSrc(m.image) ? m.image : null, { fwd: true });
    }
    caToast(this.shadowRoot, caT('An {0} weitergeleitet.', target.label), 'success');
  }

  /**
   * Protocol → Brainstorm (v2.61.0): the AI suggests tasks, shopping items,
   * appointments and ideas with a category; the ticked ones go over in one go.
   */
  async _openBrainstormPicker({ filename = null, text = '', agentId = '', title = '', stored = false }) {
    const root = this.shadowRoot;
    if (!root || !this._hass) return;
    caUiStyle(root);
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog ca-tx-dialog ca-bs" role="dialog" aria-modal="true" aria-label="${caT('Nach Brainstorm')}">
      <div class="ca-tx-top"><h3>${caT('💡 Nach Brainstorm')}</h3><button type="button" class="ca-tx-x" data-act="close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <div class="ca-bs-body"><p class="ca-bs-wait" role="status"><ha-icon icon="mdi:creation"></ha-icon> ${stored ? caT('Lädt …') : caT('Der KI-Assistent sucht Aufgaben, Einkäufe, Termine und Ideen …')}</p></div>
      <div class="ca-dialog-actions ca-tx-foot">
        <button type="button" class="ca-btn-text" data-act="close">${caT('Abbrechen')}</button>
        ${stored ? `<button type="button" class="ca-btn-text" data-act="discard" disabled>${caT('Vorschläge verwerfen')}</button>` : ''}
        <button type="button" class="ca-btn-filled" data-act="send" disabled><ha-icon icon="mdi:send"></ha-icon> <span>${caT('Nach Brainstorm')}</span></button>
      </div></div>`;
    const body = back.querySelector('.ca-bs-body');
    const sendBtn = back.querySelector('[data-act="send"]');
    const discardBtn = back.querySelector('[data-act="discard"]');
    const source = { type: 'chatassistant/brainstorm/suggestions', filename, station_id: this._stationId };
    const previousFocus = root.activeElement;
    const close = () => { back.remove(); previousFocus?.focus(); };
    back.addEventListener('click', (ev) => {
      if (ev.target === back || ev.target.closest('[data-act="close"]')) close();
    });
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.stopPropagation();
        close();
      }
      if (ev.key === 'Tab') {
        const controls = [...back.querySelectorAll('button:not(:disabled), input, select')];
        const boundary = ev.shiftKey ? controls[0] : controls.at(-1);
        if (ev.target === boundary) {
          ev.preventDefault();
          (ev.shiftKey ? controls.at(-1) : controls[0]).focus();
        }
      }
    });
    root.appendChild(back);
    back.querySelector('[data-act="close"]').focus();
    let data;
    try {
      const msg = stored ? source : {
        type: 'chatassistant/brainstorm/extract', agent_id: agentId,
        ...(filename ? { filename } : { text }),
      };
      data = await this._hass.callWS(msg);
    } catch (err) {
      body.innerHTML = `<p>${stored ? caT('Vorschläge konnten nicht geladen werden.') : caT('Der KI-Assistent konnte keine Liste erstellen.')}</p><pre class="ca-dialog-pre">${caEscape((err && err.message) || String(err))}</pre>`;
      return;
    }
    const items = (data && data.items) || [];
    const cats = (data && data.categories) || [];
    const people = new Map(((data && data.persons) || []).map((p) => [p.entity_id, p.name]));
    const incomplete = data && data.incomplete ? `<p class="ca-tx-incomplete" role="status">${caEscape(data.incomplete)}</p>` : '';
    if (!items.length) {
      body.innerHTML = `${incomplete}<p>${stored ? caT('Keine gespeicherten Vorschläge vorhanden.') : caT('Im Gespräch wurde nichts gefunden, was man festhalten müsste.')}</p>`;
      if (stored) this._loadTranscripts();
      return;
    }
    const groups = [
      ['task', 'mdi:checkbox-marked-outline', caT('Aufgaben')],
      ['shopping', 'mdi:cart-outline', caT('Einkauf')],
      ['appointment', 'mdi:calendar-clock', caT('Termine')],
      ['idea', 'mdi:lightbulb-outline', caT('Ideen')],
    ];
    const when = (due) => {
      if (!due) return '';
      const d = new Date(due.length <= 10 ? `${due}T00:00` : due);
      if (Number.isNaN(d.getTime())) return due;
      const day = caFmt({ weekday: 'short', day: 'numeric', month: 'numeric' }).format(d);
      return due.length <= 10 ? day : `${day} ${caFmt({ hour: '2-digit', minute: '2-digit' }).format(d)}`;
    };
    const prio = { low: caT('niedrig'), medium: caT('mittel'), high: caT('hoch'), urgent: caT('dringend') };
    const catOptions = (sel) => `<option value="" disabled ${cats.includes(sel) ? '' : 'selected'}>${caT('Kategorie wählen')}</option>`
      + cats.map((c) => `<option value="${caEscape(c)}" ${c === sel ? 'selected' : ''}>${caEscape(c)}</option>`).join('');
    body.innerHTML = `${incomplete}<p class="ca-bs-note">${caT('Zum Übernehmen muss der Datenschutzmodus in Brainstorm aktiv sein. Wähle eine private Kategorie ohne Synchronisierung.')}${cats.length ? '' : ` ${caT('Zurzeit ist keine geeignete Zielkategorie verfügbar.')}`}</p>` + groups.map(([kind, icon, label]) => {
      const list = items.map((it, i) => [it, i]).filter(([it]) => it.kind === kind);
      if (!list.length) return '';
      return `<section class="ca-bs-group">
        <label class="ca-bs-head"><input type="checkbox" data-all="${kind}" ${list.some(([it]) => !it.duplicate) ? 'checked' : ''} />
          <ha-icon icon="${icon}"></ha-icon><span>${label}</span><small>${list.length}</small></label>
        ${list.map(([it, i]) => {
          const meta = [
            it.due ? `📅 ${caEscape(when(it.due))}` : '',
            it.assignee ? `👤 ${caEscape(people.get(it.assignee) || it.assignee)}` : '',
            it.priority ? `⚑ ${prio[it.priority] || it.priority}` : '',
            it.duplicate ? `<span class="ca-tag">${caT('Bereits als offener Eintrag vorhanden')}</span>` : '',
          ].filter(Boolean).join(' · ');
          return `<div class="ca-bs-item ${it.duplicate ? 'dup' : ''} ${it.unsure ? 'unsure' : ''}" data-kind="${kind}">
            <input type="checkbox" data-pick="${i}" ${it.duplicate ? '' : 'checked'} aria-label="${caT('Übernehmen')}" />
            <div class="ca-bs-main">
              <input type="text" class="ca-bs-text" data-text="${i}" value="${caEscape(it.text)}" maxlength="300" aria-label="${caT('Text')}" />
              <div class="ca-bs-row">
                ${cats.length ? `<select data-cat="${i}" aria-label="${caT('Kategorie')}">${catOptions(it.category)}</select>` : ''}
                ${it.unsure ? `<small class="ca-bs-unsure">${caT('Kategorie unsicher – bitte prüfen')}</small>` : ''}
                ${meta ? `<small>${meta}</small>` : ''}
              </div>
              ${it.quote ? `<small class="ca-bs-quote">„${caEscape(it.quote)}“</small>` : ''}
            </div></div>`;
        }).join('')}
      </section>`;
    }).join('');
    const picked = () => [...body.querySelectorAll('[data-pick]')].filter((c) => c.checked).map((c) => Number(c.dataset.pick));
    let saving = false;
    const update = () => {
      const selected = picked();
      const n = selected.length;
      sendBtn.disabled = saving || !n || selected.some((i) => !cats.includes(items[i].category));
      if (discardBtn) discardBtn.disabled = saving;
      sendBtn.querySelector('span').textContent = n ? caT('{0} nach Brainstorm', n) : caT('Nach Brainstorm');
      body.querySelectorAll('[data-all]').forEach((all) => {
        const boxes = [...body.querySelectorAll(`.ca-bs-item[data-kind="${all.dataset.all}"] [data-pick]`)];
        all.checked = boxes.every((b) => b.checked);
        all.indeterminate = !all.checked && boxes.some((b) => b.checked);
      });
    };
    body.addEventListener('change', (ev) => {
      const all = ev.target.closest('[data-all]');
      if (all) {
        body.querySelectorAll(`.ca-bs-item[data-kind="${all.dataset.all}"] [data-pick]`).forEach((b) => { b.checked = all.checked; });
      }
      const cat = ev.target.closest('[data-cat]');
      if (cat) {
        items[Number(cat.dataset.cat)].category = cat.value;
        cat.closest('.ca-bs-item').classList.remove('unsure');
        const hint = cat.parentElement.querySelector('.ca-bs-unsure');
        if (hint) hint.remove();
      }
      update();
    });
    body.addEventListener('input', (ev) => {
      const field = ev.target.closest('[data-text]');
      if (field) items[Number(field.dataset.text)].text = field.value;
    });
    update();
    if (discardBtn) discardBtn.onclick = async () => {
      saving = true;
      update();
      try {
        await this._hass.callWS({ ...source, discard: true });
        close();
        this._loadTranscripts();
      } catch {
        caToast(root, caT('Vorschläge konnten nicht verworfen werden.'), 'error');
      } finally {
        saving = false;
        update();
      }
    };
    sendBtn.onclick = async () => {
      const chosen = picked().map((i) => items[i]).filter((it) => String(it.text || '').trim());
      if (!chosen.length) return;
      saving = true;
      update();
      try {
        const res = await this._hass.callWS({
          type: 'chatassistant/brainstorm/add',
          items: chosen.map(({ text: t, category, priority, due, assignee, quote, suggestion_id }) => (
            stored ? { text: t.trim(), category, suggestion_id }
              : { text: t.trim(), category, priority, due, assignee, quote }
          )),
          source: caT('Protokoll: {0}', String(title || caT('Gespräch')).replace(/^(Protokoll|Transcript) – /, '')).slice(0, 80),
          ...(filename ? { filename } : {}),
          ...(stored ? { station_id: this._stationId } : {}),
        });
        const n = (res && res.added) || 0;
        close();
        const duplicates = res?.duplicates || 0;
        const message = n + duplicates === chosen.length
          ? caT('{0} {1} in Brainstorm angelegt.', n, n === 1 ? caT('Eintrag') : caT('Einträge'))
          : caT('{0} von {1} in Brainstorm angelegt.', n, chosen.length);
        caToast(root, duplicates ? `${message} ${caT('Bereits vorhandene Einträge übersprungen.')}` : message,
          n || duplicates ? 'success' : 'error');
        if (filename) this._loadTranscripts();
      } catch (err) {
        caToast(root, caT('Brainstorm: {0}', (err && err.message) || caT('hat nicht geklappt')), 'error');
      } finally {
        saving = false;
        update();
      }
    };
  }

  /** Echos, to-do lists, Brainstorm, AI – loaded once per page (v2.53.0). */
  async _loadMessageTargets(force = false) {
    if (!this._hass) return;
    // A second caller waits for the running request instead of getting nothing
    if (this._msgTargetsLoading) return this._msgTargetsLoading;
    if (!force && this._msgTargets) return;
    this._msgTargetsLoading = (async () => {
      try {
        this._msgTargets = await this._hass.callWS({ type: 'chatassistant/message/targets' });
      } catch (err) {
        // An older integration without the command: no stage-3 actions
        this._msgTargets = { echos: [], todos: [], brainstorm: false, ai: false, agent: '' };
      } finally {
        this._msgTargetsLoading = null;
      }
    })();
    return this._msgTargetsLoading;
  }

  /** Message menu stage 3: what Home Assistant can do with a text message. */
  _homeActs(m) {
    const t = this._msgTargets;
    if (!t || !m || !m.text) return [];
    const acts = [];
    if (t.echos && t.echos.length) acts.push(['speak', 'mdi:account-voice', caT('Auf Echo vorlesen')]);
    if (t.brainstorm || (t.todos && t.todos.length)) acts.push(['note', 'mdi:notebook-plus-outline', caT('Merken')]);
    if (t.ai) acts.push(['ai', 'mdi:creation-outline', caT('KI-Assistent')]);
    return acts;
  }

  /** Pick from a list, the last choice first (stored per device). */
  async _pickRemembered(key, title, message, items, confirmText) {
    let last = null;
    try { last = localStorage.getItem(key); } catch (e) { /* private mode */ }
    const sorted = [...items].sort((a, b) => (b.value === last) - (a.value === last));
    const choice = await caDialog(this.shadowRoot, { title, message, options: sorted, confirmText });
    if (choice) {
      try { localStorage.setItem(key, choice); } catch (e) { /* private mode */ }
    }
    return choice;
  }

  async _homeAction(act, m) {
    const root = this.shadowRoot;
    const t = this._msgTargets || {};
    const sender = m.isMe ? '' : (m.senderName || '');
    const preview = caMessagePreview(m);
    const call = (action, target = '') => this._hass.callWS({
      type: 'chatassistant/message/act', action, text: m.text, target, sender,
    });
    try {
      if (act === 'speak') {
        const echo = await this._pickRemembered('ca_msg_echo', caT('Auf Echo vorlesen'), preview,
          t.echos.map((e) => ({ value: e.entity_id, label: e.name })), caT('Vorlesen'));
        if (!echo) return;
        await call('speak', echo);
        caToast(root, caT('Der Echo liest die Nachricht vor.'), 'success');
      } else if (act === 'note') {
        const items = [
          ...(t.brainstorm ? [{ value: 'brainstorm', label: caT('💡 Brainstorm-Notiz') }] : []),
          ...(t.todos || []).map((x) => ({ value: x.entity_id, label: `☑️ ${x.name}` })),
        ];
        const where = await this._pickRemembered('ca_msg_note', caT('Merken in'), preview, items, caT('Merken'));
        if (!where) return;
        let category = '';
        const cats = t.brainstorm_categories || [];
        if (where === 'brainstorm' && cats.length) {
          // Category: chosen, or suggested by the AI (v2.61.0)
          category = await this._pickRemembered('ca_msg_note_cat', caT('Brainstorm-Kategorie'), preview, [
            ...(t.ai ? [{ value: 'auto', label: caT('✨ Automatisch (KI schlägt vor)') }] : []),
            ...cats.map((c) => ({ value: c, label: c })),
          ], caT('Merken'));
          if (!category) return;
          if (category === 'auto') caToast(root, caT('Der KI-Assistent sucht die passende Kategorie …'), 'info', 3000);
        }
        const res = await this._hass.callWS({
          type: 'chatassistant/message/act', action: 'note', text: m.text, target: where, sender,
          ...(category ? { category } : {}),
        });
        const label = (items.find((x) => x.value === where) || {}).label || '';
        const cat = (res && res.category) || (category !== 'auto' ? category : '');
        caToast(root, caT('Gemerkt: {0}', `${label.replace(/^\S+\s/, '')}${cat ? ` → ${cat}` : ''}`), 'success');
      } else if (act === 'ai') {
        const kind = await caDialog(root, {
          title: caT('KI-Assistent'),
          message: preview,
          options: [
            { value: 'reply', label: caT('Antwort vorschlagen') },
            { value: 'translate', label: caT('Übersetzen') },
            { value: 'summary', label: caT('Zusammenfassen') },
          ],
          confirmText: 'Los',
        });
        if (!kind) return;
        caToast(root, caT('Der KI-Assistent arbeitet …'), 'info', 4000);
        const res = await call(kind);
        const answer = (res && res.text) || '';
        const titles = { reply: caT('Antwortvorschlag'), translate: caT('Übersetzung'), summary: caT('Zusammenfassung') };
        const canInsert = kind === 'reply' && Boolean(this._chatTarget());
        const ok = await caDialog(root, {
          title: titles[kind],
          pre: answer,
          confirmText: canInsert ? caT('In Eingabe übernehmen') : caT('Kopieren'),
          cancelText: caT('Schließen'),
        });
        if (!ok) return;
        if (canInsert) {
          const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
          if (input) {
            input.value = answer;
            input.focus({ preventScroll: true });
            this._syncChatSendState();
          }
        } else if (await caCopyText(answer)) {
          caToast(root, caT('Kopiert.'), 'success');
        }
      }
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  async _chatMessageAction(act, m) {
    const root = this.shadowRoot;
    const threadId = this._chat._activeThread;
    if (act === 'speak' || act === 'note' || act === 'ai') {
      this._homeAction(act, m);
      return;
    }
    if (act === 'reply') {
      this._chatReply = {
        quote: {
          mid: m.mid || null,
          name: m.isMe ? this._shownName() : m.senderName || '',
          text: caMessagePreview(m),
        },
        isMe: m.isMe,
      };
      this._renderReplyBar();
      const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
      if (input) input.focus({ preventScroll: true });
    } else if (act === 'copy') {
      const ok = await caCopyText(m.text || '');
      caToast(root, ok ? caT('Kopiert.') : caT('Kopieren wird von diesem Browser blockiert.'), ok ? 'success' : 'error');
    } else if (act === 'forward') {
      await this._forwardMessage(m);
    } else if (act === 'save') {
      const stamp = new Date(m.ts || Date.now()).toISOString().slice(0, 16).replace(/[-:T]/g, '');
      if (caSafeImageSrc(m.image)) caDownload(m.image, `chat-foto-${stamp}.jpg`);
      else if (caChatMediaSrc(m.media)) caDownload(m.media.src, m.media.name || `chat-${m.media.kind}-${stamp}`);
    } else if (act === 'info') {
      const when = new Date(m.ts || Date.now()).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
      const how = m.via === 'voice' ? caT('Gesprochen (diktiert)') : (m.via === 'typed' ? caT('Geschrieben') : (m.via === 'camera' ? caT('Live-Kamerabild') : (m.media ? caT('Medien') : '–')));
      const lines = [
        `${m.isMe ? caT('Gesendet') : caT('Empfangen')}: ${when}`,
        caT('Von: {0}', m.isMe ? caT('dir') : (m.senderName || caT('Partner'))),
        `${caT('Art: {0}', how)}${m.fwd ? caT(' · weitergeleitet') : ''}`,
        caT('Verschlüsselung: {0}', m.secure ? caT('Ende-zu-Ende (nur ihr beide könnt sie lesen)') : caT('über Home Assistant (Hauskonferenz)')),
        caT('Status: {0}', m.failed ? caT('Nicht zugestellt') : (m.isMe ? caT('Abgeschickt') : caT('Erhalten'))),
      ];
      if (m.reply) lines.push(caT('Antwort auf: {0}: {1}', m.reply.name, caChatDisplayText(m.reply)));
      const reacts = Object.entries(m.reactions || {});
      if (reacts.length) lines.push(caT('Reaktionen: {0}', reacts.map(([who, e]) => `${e} ${who === 'me' ? caT('du') : who}`).join(', ')));
      caDialog(root, { title: caT('Nachricht'), pre: lines.join('\n'), confirmText: caT('Schließen'), cancelText: '' });
    } else if (act === 'edit' || act === 'unsend' || act === 'pin' || act === 'unpin') {
      const target = this._chatTarget();
      if (!target || !m.mid) return;
      if (!this._chatEditSupported(target)) {
        caToast(root, caT('Die Gegenstelle hat noch eine ältere ChatAssistant-Version. Bearbeiten, Löschen für alle und Anheften gehen erst, wenn beide mindestens 2.52 haben.'), 'info', 7000);
        return;
      }
      if (act === 'edit') {
        this._chatReply = null;
        this._chatEdit = { mid: m.mid, text: caMessagePreview(m) };
        this._renderReplyBar();
        const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
        if (input) {
          input.value = m.text || '';
          input.focus({ preventScroll: true });
          this._syncChatSendState();
        }
        return;
      }
      if (act === 'unsend') {
        const ok = await caDialog(root, {
          title: caT('Für alle löschen?'),
          message: caT('Die Nachricht wird bei dir und bei der Gegenseite durch „Nachricht gelöscht“ ersetzt.'),
          confirmText: caT('Für alle löschen'),
          danger: true,
        });
        if (!ok) return;
        if (this._chat.applyDelete(threadId, m.mid, 'me')) this._updateChatList();
        this._deliverChatPayload({ text: null, image: null, media: null, del: { mid: m.mid } }, target)
          .catch(() => caToast(root, caT('Die Gegenseite war nicht erreichbar; dort steht die Nachricht noch.'), 'error'));
        return;
      }
      const pinMid = act === 'pin' ? m.mid : '';
      this._chat.setPin(threadId, pinMid || null);
      this._updateChatList();
      this._deliverChatPayload({ text: null, image: null, media: null, pin: { mid: pinMid } }, target).catch(() => {});
    } else if (act === 'delete') {
      const ok = await caDialog(root, {
        title: caT('Für dich löschen?'),
        message: caT('Die Nachricht verschwindet nur auf diesem Gerät. Die Gegenseite behält sie.'),
        confirmText: caT('Löschen'),
        danger: true,
      });
      if (ok && this._chat.deleteMessage(threadId, m.key)) this._updateChatList();
    }
  }

  // ---- Chat extras: reactions, live status, dictation (v2.50.0) ----------
  /** Reactions and live status only go to cards that understand them (else empty bubbles). */
  _chatExtrasSupported(target, feature = 'chat_extras', since = '2.50.0') {
    if (!target) return false;
    if (target.id === 'all') return true; // the integration filters the conference
    if (target.room) {
      const v = this._roomPartnerVersion;
      return Boolean(v && Array.isArray(v.features) && v.features.includes(feature));
    }
    const station = (this._stations || []).find((st) => st.station_id === target.id);
    if (!station || !station.version) return false;
    if (Array.isArray(station.features)) return station.features.includes(feature);
    return caCompareVersions(station.version, since) >= 0;
  }

  _chatEditSupported(target) {
    return this._chatExtrasSupported(target, 'chat_edit', '2.52.0');
  }

  async _sendChatReaction(mid, emoji) {
    const target = this._chatTarget();
    if (!target || !mid) return;
    this._chat.applyReaction(target.id, mid, 'me', emoji);
    this._updateChatList();
    if (!this._chatExtrasSupported(target)) {
      caToast(this.shadowRoot, caT('Die Gegenstelle hat noch eine ältere ChatAssistant-Version und sieht Reaktionen erst nach einem Update.'), 'info', 6000);
      return;
    }
    try {
      await this._deliverChatPayload({ text: null, image: null, media: null, react: { mid, emoji } }, target);
    } catch (err) {
      console.warn('[ChatAssistant] Reaction not delivered:', err);
    }
  }

  /** typing | speaking | idle; repeated at most every few seconds, idle once. */
  _sendChatActivity(state) {
    const target = this._chatTarget();
    if (!target || !this._chatExtrasSupported(target)) return;
    const last = this._chatActivitySent;
    const now = Date.now();
    if (state === 'idle') {
      if (!last || last.state === 'idle') return;
    } else if (last && last.state === state && last.target === target.id && now - last.at < CA_CHAT_ACTIVITY_SEND_MS) {
      return;
    }
    this._chatActivitySent = { state, target: target.id, at: now };
    Promise.resolve(this._deliverChatPayload({ text: null, image: null, media: null, act: state }, target))
      .catch(() => {});
  }

  _setChatActivity(threadId, who, name, state) {
    if (!this._chatActivity) this._chatActivity = new Map();
    const key = `${threadId}|${who}`;
    const had = this._chatActivity.has(key);
    if (state === 'idle') {
      if (!had) return;
      this._chatActivity.delete(key);
    } else {
      this._chatActivity.set(key, { threadId: String(threadId), name: name || caT('Partner'), state, until: Date.now() + CA_CHAT_ACTIVITY_MS });
      if (!this._chatActivityTimer) {
        this._chatActivityTimer = setInterval(() => {
          let changed = false;
          for (const [k, v] of this._chatActivity) {
            if (v.until < Date.now()) { this._chatActivity.delete(k); changed = true; }
          }
          if (!this._chatActivity.size) { clearInterval(this._chatActivityTimer); this._chatActivityTimer = null; }
          if (changed) this._renderChatActivity();
        }, 1000);
      }
    }
    this._renderChatActivity();
  }

  _chatActivityText() {
    const target = this._chatTarget();
    if (!target || !this._chatActivity || !this._chatActivity.size) return '';
    const items = [...this._chatActivity.values()].filter((a) => a.threadId === String(target.id) && a.until >= Date.now());
    if (!items.length) return '';
    return items.map((a) => `<span class="chat-activity-item ${a.state}"><ha-icon class="ca-i" icon="mdi:${a.state === 'speaking' ? 'microphone' : 'pencil'}"></ha-icon> ${a.state === 'speaking' ? caT('{0} spricht', this._escape(a.name)) : caT('{0} schreibt', this._escape(a.name))}<span class="chat-dots"><i></i><i></i><i></i></span></span>`).join('');
  }

  _renderChatActivity() {
    if (this._broadcastSync('_renderChatActivity')) return;
    const el = this.shadowRoot && this.shadowRoot.getElementById('chatActivity');
    if (el) el.innerHTML = this._chatActivityText();
  }

  /** Empty input: the round button records a voice message; with text it sends (v2.50.3). */
  _syncChatSendState() {
    const root = this._uiRoot && this._uiRoot();
    const bottom = root && root.getElementById('chatBottom');
    const input = root && root.getElementById('chatInput');
    if (!bottom || !input) return;
    bottom.classList.toggle('has-text', Boolean(input.value.trim()));
    bottom.classList.toggle('recording', Boolean(this._callRec));
  }

  _dictateBtnHtml() {
    const on = Boolean(this._dictation);
    const label = on ? caT('Diktat beenden') : caT('Nachricht diktieren');
    return `<button type="button" id="btnDictate" class="chat-field-btn ${on ? 'rec' : ''}" ${on ? '' : 'hidden'} title="${label}" aria-label="${label}" aria-pressed="${on}"><ha-icon icon="mdi:${on ? 'microphone-off' : 'microphone'}"></ha-icon></button>`;
  }

  _swapDictateBtn() {
    if (this._broadcastSync('_swapDictateBtn')) return;
    const old = this.shadowRoot && this.shadowRoot.getElementById('btnDictate');
    if (!old) return;
    old.outerHTML = this._dictateBtnHtml();
    const btn = this.shadowRoot.getElementById('btnDictate');
    if (btn) btn.onclick = () => this._toggleDictation();
  }

  /** Speech to text into the input; the message is then marked as spoken. */
  async _toggleDictation() {
    if (this._dictation) {
      this._stopDictation();
      return;
    }
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) {
      caToast(this.shadowRoot, caT('Dieser Browser gibt das Mikrofon nicht frei.'), 'error');
      return;
    }
    const engine = new TranscriptionEngine({
      getHass: () => this._hass,
      onChange: () => {},
      onLocal: (text, isFinal) => {
        const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
        if (!input || !this._dictation) return;
        if (isFinal) {
          const clean = String(text || '').trim();
          if (!clean) return;
          input.value = input.value.trim() ? `${input.value.trim()} ${clean}` : clean;
          input.placeholder = caT('Weiter sprechen oder senden …');
          this._chatDictated = true;
          this._syncChatSendState();
        } else {
          input.placeholder = `🎤 ${String(text || '').slice(-60)}`;
        }
        this._sendChatActivity('speaking');
      },
    });
    engine.configure('auto');
    engine.prime();
    let stream = null;
    try {
      stream = await caCapture({ audio: true });
    } catch (err) {
      caToast(this.shadowRoot, caT('Kein Zugriff aufs Mikrofon.'), 'error');
      return;
    }
    this._dictation = { engine, stream };
    this._swapDictateBtn();
    this._sendChatActivity('speaking');
    this._dictation.timer = setInterval(() => this._sendChatActivity('speaking'), CA_CHAT_ACTIVITY_SEND_MS);
    try {
      await engine.start(stream, false, { speaker: 'Ich', hideOutput: true });
    } catch (err) {
      console.warn('[ChatAssistant] Dictation failed:', err);
    }
    if (this._dictation && engine.mode === 'off') {
      this._stopDictation();
      caToast(this.shadowRoot, caT('Keine Spracherkennung verfügbar. Richte in Home Assistant eine Sprache-zu-Text-Engine ein oder nutze einen Browser mit Spracherkennung.'), 'error', 8000);
    }
  }

  _stopDictation() {
    const d = this._dictation;
    if (!d) return;
    this._dictation = null;
    clearInterval(d.timer);
    try { d.engine.stop(); } catch (_e) { /* already stopped */ }
    if (d.stream) d.stream.getTracks().forEach((t) => t.stop());
    const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
    if (input) input.placeholder = caT('Nachricht …');
    this._swapDictateBtn();
    this._sendChatActivity('idle');
  }

  _stopCallVoice(cancel) {
    const rec = this._callRec;
    if (!rec) return;
    rec.cancel = cancel;
    try {
      if (rec.recorder.state !== 'inactive') rec.recorder.stop();
    } catch (err) {
      rec.stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      this._callRec = null;
    }
  }

  _updateChatList() {
    if (this._broadcastSync('_updateChatList')) return;
    const list = this.shadowRoot.getElementById('chatList');
    if (list && this._chat) this._chat.renderMessages(list);
  }

  _updateSubtitles() {
    if (this._broadcastSync('_updateSubtitles')) return;
    const container = this.shadowRoot.getElementById('subtitlesContainer');
    if (container && this._transcription) this._transcription.renderSubtitles(container);
  }

