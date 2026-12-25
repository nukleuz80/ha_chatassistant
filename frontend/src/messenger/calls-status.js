  async _loadCalls() {
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/calls' });
      this._calls = Array.isArray(res?.calls) ? res.calls : [];
    } catch (_err) {
      this._calls = [];
    }
    this._renderCalls();
  }

  _onMessengerCall(event) {
    const known = this._calls.some((c) => c.module === event.module && c.id === event.id);
    this._calls = this._calls.filter((c) => c.module !== event.module || c.id !== event.id);
    if (event.state === 'ringing') {
      this._calls.push(event);
      if (!known) {
        const chat = this._findChat(event.module, event.chat_id)
          || { module: event.module, id: event.chat_id, name: event.name || caT('Unbekannt'), kind: 'user' };
        this.onIncomingMessage?.({ sender: event.name || chat.name, text: this._callText(event) }, chat);
      }
    }
    this._renderCalls();
  }

  _callText(call) {
    const label = CA_MESSENGER_MODULES[call.module]?.label || call.module;
    return call.video ? caT('Videoanruf über {0} – annehmen geht nur am Handy', label)
      : caT('Anruf über {0} – annehmen geht nur am Handy', label);
  }

  _renderCalls() {
    const bar = this.shadowRoot.querySelector('.call-bar');
    if (!bar) return;
    bar.hidden = !this._calls.length;
    bar.innerHTML = this._calls.map((call, index) => `<div class="call-row">
      <ha-icon icon="mdi:${call.video ? 'video' : 'phone'}-outline" aria-hidden="true"></ha-icon>
      <div class="bar-text"><strong>${caEscape(call.name || caT('Unbekannt'))}</strong><span>${caEscape(this._callText(call))}</span></div>
      ${call.can_reject ? `<button type="button" class="call-reject" data-call="${index}">${caT('Ablehnen')}</button>` : ''}
    </div>`).join('');
  }

  async _rejectCall(button) {
    const call = this._calls[Number(button.dataset.call)];
    if (!call) return;
    button.disabled = true;
    try {
      await this._hass.callWS({ type: 'chatassistant/messenger/call_reject', module: call.module, call_id: call.id });
    } catch (err) {
      button.disabled = false;
      this._toast(caT('Der Anruf konnte nicht abgelehnt werden. {0}', err?.message || ''));
    }
  }

  // ---- status updates and stories (F21) ------------------------------

  _statusModules(capability = 'status') {
    return this._shownModules().filter((m) => m.status === 'connected' && m.capabilities?.includes(capability));
  }

  async _openStatus() {
    const dialog = this.shadowRoot.querySelector('.status-dialog');
    if (!dialog || dialog.open || !this._statusModules().length) return;
    dialog.innerHTML = `<div class="ca-dialog">
      <h3 id="status-title">${caT('Status')}</h3>
      <p class="status-hint">${caT('Ansehen sendet keine Lesebestätigung. Status verschwinden nach 24 Stunden.')}</p>
      <div class="status-form" hidden></div>
      <div class="status-items" aria-live="polite"></div>
      <div class="ca-dialog-actions">
        <button type="button" class="ca-btn-text" data-status="new">${caT('Neuer Status')}</button>
        <button type="button" class="ca-btn-filled" data-status="close">${caT('Schließen')}</button>
      </div></div>`;
    dialog.querySelector('[data-status="new"]').hidden = !this._statusModules('status_photo').length;
    dialog.onclick = (ev) => {
      if (ev.target === dialog) { dialog.close(); return; }
      const play = ev.target.closest('.play');
      if (play) { this._play(play); return; }
      const act = ev.target.closest('[data-status]');
      if (!act) return;
      if (act.dataset.status === 'close') dialog.close();
      else if (act.dataset.status === 'new') this._statusForm(dialog);
      else if (act.dataset.status === 'publish') this._publishStatus(dialog, act);
      else if (act.dataset.status === 'delete') this._deleteStatus(dialog, act);
      else if (act.dataset.status === 'reload') this._loadStatus(dialog);
    };
    dialog.onclose = () => { dialog.innerHTML = ''; };
    dialog.showModal();
    await this._loadStatus(dialog);
  }

  async _loadStatus(dialog) {
    const box = dialog.querySelector('.status-items');
    if (!box) return;
    box.innerHTML = `<div class="hint">${caT('Wird geladen …')}</div>`;
    let res;
    try {
      res = await this._hass.callWS({ type: 'chatassistant/messenger/status_list' });
    } catch (err) {
      if (box.isConnected) box.innerHTML = `<div class="hint">${caEscape(err?.message || caT('Fehler'))}</div>
        <button type="button" class="ca-btn-text" data-status="reload">${caT('Nochmal versuchen')}</button>`;
      return;
    }
    if (!box.isConnected) return;
    const shown = new Set(this._statusModules().map((m) => m.key));
    const groups = new Map();
    for (const item of (res.items || []).filter((i) => shown.has(i.module))) {
      const key = `${item.module}|${item.out ? '' : item.author_id}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    }
    const failed = (res.errors || []).filter((key) => shown.has(key)).map((key) => CA_MESSENGER_MODULES[key]?.label || key);
    box.innerHTML = (failed.length ? `<div class="hint">${caEscape(caT('Nicht erreichbar: {0}', failed.join(', ')))}</div>` : '')
      + ([...groups.values()].sort((a, b) => Number(b[0].out) - Number(a[0].out)).map((items) => {
        const name = items[0].out ? caT('Mein Status') : items[0].author || caT('Unbekannt');
        return `<section class="status-group">
          <h4>${this._chatAvatar({ module: items[0].module, name }, true)} <span>${caEscape(name)}</span></h4>
          ${items.map((item) => `<div class="status-item">
            ${this._mediaHtml(item)}
            ${item.text ? `<p>${caEscape(item.text)}</p>` : ''}
            <div class="status-meta"><span>${caEscape(caMsgTime(item.ts, true))}</span>
              ${item.out ? `<button type="button" class="icon-btn" data-status="delete" data-module="${caEscape(item.module)}" data-id="${caEscape(item.id)}" title="${caT('Status löschen')}" aria-label="${caT('Status löschen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>` : ''}</div>
          </div>`).join('')}
        </section>`;
      }).join('') || (failed.length ? '' : `<div class="hint">${caT('Keine Status in den letzten 24 Stunden.')}</div>`));
    this._loadMessageMedia(box);
  }

  _statusForm(dialog) {
    const form = dialog.querySelector('.status-form');
    form.hidden = !form.hidden;
    if (form.hidden) { form.innerHTML = ''; return; }
    const modules = this._statusModules('status_photo');
    form.innerHTML = `
      <label>${caT('Messenger')}<select>${modules.map((m) => `<option value="${caEscape(m.key)}">${caEscape(m.name || m.key)}</option>`).join('')}</select></label>
      <label>${caT('Text')}<textarea rows="3" maxlength="700"></textarea></label>
      <label>${caT('Foto (JPEG oder PNG)')}<input type="file" accept="image/jpeg,image/png"></label>
      <div class="status-error" role="alert"></div>
      <button type="button" class="ca-btn-filled" data-status="publish">${caT('Veröffentlichen …')}</button>`;
    form.oninput = () => { form.querySelector('.status-error').textContent = ''; };
    form.querySelector('select').focus();
  }

  async _publishStatus(dialog, button) {
    const form = dialog.querySelector('.status-form');
    const module = this._statusModules('status_photo').find((m) => m.key === form.querySelector('select').value);
    const text = form.querySelector('textarea').value.trim();
    const file = form.querySelector('input').files[0];
    const error = form.querySelector('.status-error');
    error.textContent = '';
    if (!module) { error.textContent = caT('Messenger nicht erreichbar.'); return; }
    if (!file && !module.capabilities.includes('status_text')) {
      error.textContent = caT('{0} braucht ein Foto.', module.name);
      return;
    }
    if (!file && !text) { error.textContent = caT('Bitte gib einen Text ein oder wähle ein Foto.'); return; }
    if (file && file.size > CA_MSG_UPLOAD_MAX) {
      error.textContent = caT('Die Datei ist zu groß (höchstens {0}).', caUploadSize(CA_MSG_UPLOAD_MAX));
      return;
    }
    button.disabled = true;
    try {
      const ok = await caDialog(dialog, {
        title: caT('Status veröffentlichen?'),
        message: caT('Deine {0}-Kontakte können ihn 24 Stunden lang sehen.', module.name),
        confirmText: caT('Veröffentlichen'), focusCancel: true,
      });
      if (!ok) return;
      if (file) {
        const data = new FormData();
        data.append('file', file, file.name || 'status.jpg');
        if (text) data.append('caption', text);
        data.append('status', '1');
        const resp = await this._hass.fetchWithAuth(
          `/api/chatassistant/messenger/upload/${encodeURIComponent(module.key)}/status`, { method: 'POST', body: data }
        );
        if (!resp.ok) throw new Error((await resp.json().catch(() => null))?.message || `HTTP ${resp.status}`);
      } else {
        await this._hass.callWS({ type: 'chatassistant/messenger/status_send', module: module.key, text });
      }
      form.hidden = true;
      form.innerHTML = '';
      await this._loadStatus(dialog);
    } catch (err) {
      error.textContent = caT('Senden fehlgeschlagen: {0}', err?.message || '');
    } finally {
      button.disabled = false;
    }
  }

  async _deleteStatus(dialog, button) {
    const { module, id } = button.dataset;
    const ok = await caDialog(dialog, {
      title: caT('Status löschen'), message: caT('Der Status verschwindet bei allen Kontakten.'),
      confirmText: caT('Löschen'), danger: true, focusCancel: true,
    });
    if (!ok) return;
    button.disabled = true;
    try {
      await this._hass.callWS({ type: 'chatassistant/messenger/status_delete', module, status_id: id });
      await this._loadStatus(dialog);
    } catch (err) {
      button.disabled = false;
      caToast(dialog, caT('Der Status konnte nicht gelöscht werden. {0}', err?.message || ''), 'error', 6000);
    }
  }

