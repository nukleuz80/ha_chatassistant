  _syncQr() {
    const pairing = this._modules.filter((m) => m.status === 'pairing');
    for (const key of Object.keys(this._qr)) {
      if (!pairing.some((m) => m.key === key)) delete this._qr[key];
    }
    if (!pairing.length || !this._started) {
      clearInterval(this._qrTimer);
      this._qrTimer = null;
      return;
    }
    if (!this._qrTimer) {
      // WhatsApp renews the code about every 20 seconds
      this._qrTimer = setInterval(() => this._fetchQr(), 15000);
      this._fetchQr();
    }
  }

  async _fetchQr() {
    for (const m of this._modules.filter((x) => x.status === 'pairing')) {
      try {
        const res = await this._hass.callWS({ type: 'chatassistant/messenger/qr', module: m.key });
        if (res && res.qr && caSafeImageSrc(res.qr)) this._qr[m.key] = res.qr;
      } catch (err) {
        /* next try in 15 s */
      }
    }
    this.shadowRoot.querySelector('.status').innerHTML = this._statusHtml();
  }

  async _newChat() {
    const modules = this._shownModules().filter((m) => m.new_chat && m.status === 'connected');
    if (!modules.length) return;
    let module = modules[0];
    if (modules.length > 1) {
      const pick = await caDialog(this.shadowRoot, {
        title: caT('Neuer Chat'),
        message: caT('Über welchen Messenger?'),
        confirmText: caT('Weiter'),
        options: modules.map((m) => ({ value: m.key, label: m.name || m.key })),
      });
      if (!pick) return;
      module = modules.find((m) => m.key === pick);
      if (!module) return;
    }
    const contact = await this._pickNewChatContact(module);
    if (contact === false) return;
    if (contact) {
      await this._startNewChat(module, contact);
      return;
    }
    const isMatrix = module.key === 'matrix';
    const isDiscord = module.key === 'discord';
    const address = await caDialog(this.shadowRoot, {
      title: caT('Neuer {0}-Chat', module.name || module.key),
      message: isMatrix ? caT('Matrix-ID, z. B. @name:matrix.org') : (isDiscord ? caT('Benutzer-ID (Discord: Entwicklermodus an, Rechtsklick auf die Person → „ID kopieren“). Die Person muss einen Server mit dem Bot teilen.') : caT('Telefonnummer mit Ländervorwahl')),
      confirmText: caT('Chat starten'),
      input: { type: isMatrix ? 'text' : (isDiscord ? 'text' : 'tel'), value: isMatrix ? '@' : (isDiscord ? '' : '+49') },
    });
    if (!address || address.trim().length < 4) return;
    await this._startNewChat(module, address.trim());
  }

  // Known contacts of the messenger to pick from (v2.75.9). Returns the contact id,
  // null for "enter a number" and false when the dialog was cancelled.
  async _pickNewChatContact(module) {
    let contacts = [];
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/contacts', module: module.key });
      contacts = (res && Array.isArray(res.contacts) ? res.contacts : []).filter((c) => c && c.id);
    } catch {
      return null;
    }
    if (!contacts.length) return null;
    const selected = await caDialog(this.shadowRoot, {
      title: caT('Neuer {0}-Chat', module.name || module.key),
      confirmText: caT('Chat starten'),
      choices: {
        items: [
          ...contacts.map((c) => ({ label: String(c.name || c.id), detail: String(c.detail || '') })),
          { label: caT('Telefonnummer eingeben'), detail: '' },
        ],
        search: caT('Kontakte suchen'), label: caT('Verfügbare Kontakte'), empty: caT('Keine passenden Kontakte'),
      },
    });
    if (selected === null) return false;
    return selected < contacts.length ? String(contacts[selected].id) : null;
  }

  async _startNewChat(module, address) {
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/new_chat', module: module.key, address });
      const chat = res && res.chat;
      if (!chat) return;
      if (!this._findChat(chat.module, chat.id)) this._chats.unshift(chat);
      await this._openChat(chat.module, chat.id);
    } catch (err) {
      this._toast(caT('Chat konnte nicht gestartet werden: {0}', (err && err.message) || ''));
    }
  }

  _groupCreateModules() {
    return this._hass?.user?.is_admin === true ? this._shownModules().filter((module) =>
      module.status === 'connected' && module.capabilities?.includes('group_create')) : [];
  }

  _directChats(module) {
    return this._chats.filter((chat) => chat.module === module && chat.kind === 'user'
      && !String(chat.id).startsWith('import_'));
  }

  async _groupContacts(module) {
    const chats = this._directChats(module);
    if (module !== 'matrix') return chats;
    // Matrix invitations use participant IDs, while the chat list contains room IDs.
    const rooms = await Promise.allSettled(chats.map(({ id }) => this._hass.callWS({
      type: 'chatassistant/messenger/participants', module, chat_id: String(id),
    })));
    if (rooms.length && rooms.every(({ status }) => status === 'rejected')) throw rooms[0].reason;
    return rooms.flatMap(({ value }) => value?.participants || []);
  }

  _newGroup() {
    const modules = this._groupCreateModules();
    const dialog = this.shadowRoot.querySelector('.group-create-dialog');
    if (!modules.length || dialog.open || this._groupCreatePending) return;
    dialog.innerHTML = `
      <form class="ca-dialog">
        <h3 id="group-create-title">${caT('Neue Gruppe')}</h3>
        <fieldset class="group-create-fields">
          ${modules.length > 1 ? `<label>${caT('Messenger')}
            <select name="module">${modules.map(({ key, name }) =>
              `<option value="${caEscape(key)}">${caEscape(name || key)}</option>`).join('')}</select>
          </label>` : `<input type="hidden" name="module" value="${caEscape(modules[0].key)}">`}
          <label>${caT('Name')}<input name="name" maxlength="120" required autofocus></label>
          <label>${caT('Beschreibung (optional)')}<textarea name="description" rows="2" maxlength="1000"></textarea></label>
          <fieldset>
            <legend>${caT('Mitglieder')}</legend>
            <p class="group-create-status" role="status"></p>
            <div class="group-create-contacts"></div>
          </fieldset>
        </fieldset>
        <p class="group-create-error" role="alert"></p>
        <div class="ca-dialog-actions">
          <button type="button" class="ca-btn-text" data-cancel>${caT('Abbrechen')}</button>
          <button type="submit" class="ca-btn-filled" disabled>${caT('Gruppe anlegen')}</button>
        </div>
      </form>`;
    const form = dialog.querySelector('form');
    const module = form.elements.module;
    const contacts = form.querySelector('.group-create-contacts');
    const status = form.querySelector('.group-create-status');
    const error = form.querySelector('.group-create-error');
    const submit = form.querySelector('[type="submit"]');
    const cancel = form.querySelector('[data-cancel]');
    const updateSubmit = () => {
      const count = contacts.querySelectorAll('input:checked').length;
      error.textContent = count > 50 ? caT('Wähle höchstens 50 Mitglieder aus.') : '';
      submit.disabled = !form.elements.name.value.trim() || count < 1 || count > 50;
    };
    let contactRequest;
    const loadContacts = async () => {
      const key = module.value;
      const request = this._groupContacts(key);
      contactRequest = request;
      const isCurrent = () => dialog.open && form.isConnected && contactRequest === request;
      contacts.replaceChildren();
      status.textContent = caT('Wird geladen …');
      updateSubmit();
      try {
        const people = await request;
        if (!isCurrent()) return;
        const unique = new Map(people.filter(({ id }) => id != null && String(id).trim() && String(id).trim().length <= 200)
          .map(({ id, name }) => [String(id), name || String(id)]));
        contacts.innerHTML = [...unique].map(([id, name]) =>
          `<label class="group-create-contact"><input type="checkbox" name="member" value="${caEscape(id)}">
            <span>${caEscape(name)}</span></label>`).join('');
        status.textContent = unique.size ? '' : caT('Keine Kontakte verfügbar.');
      } catch {
        if (isCurrent()) status.textContent = caT('Kontakte konnten nicht geladen werden.');
      }
    };
    form.oninput = updateSubmit;
    module.onchange = loadContacts;
    cancel.onclick = () => dialog.close();
    dialog.oncancel = (ev) => { if (this._groupCreatePending) ev.preventDefault(); };
    dialog.onclose = () => { if (!dialog.open) dialog.replaceChildren(); };
    form.onsubmit = async (ev) => {
      ev.preventDefault();
      updateSubmit();
      if (this._groupCreatePending || submit.disabled) return;
      if (!this._groupCreateModules().some(({ key }) => key === module.value)) {
        error.textContent = caT('Gruppen können in diesem Messenger gerade nicht angelegt werden.');
        return;
      }
      const values = new FormData(form);
      const key = module.value;
      const name = values.get('name').trim();
      const description = values.get('description').trim();
      const fields = form.querySelector('.group-create-fields');
      fields.disabled = submit.disabled = cancel.disabled = this._groupCreatePending = true;
      status.textContent = caT('Gruppe wird angelegt …');
      let result;
      let failure;
      try {
        result = await this._hass.callWS({
          type: 'chatassistant/messenger/group_create', module: key, name,
          member_ids: values.getAll('member'), ...(description ? { description } : {}),
        });
      } catch (err) {
        failure = err?.code === 'timeout' ? caT('Der Messenger hat nicht geantwortet.')
          : caT('Die Gruppe konnte nicht angelegt werden.');
      } finally {
        fields.disabled = cancel.disabled = this._groupCreatePending = false;
        status.textContent = '';
        updateSubmit();
      }
      if (failure) error.textContent = failure;
      if (!result || !this._started) return;
      const active = dialog.open && form.isConnected;
      if (active) dialog.close();
      if (!result.chat_id) {
        if (active) this._toast(caT('Der Messenger hat keine Chat-ID zurückgegeben.'));
        return;
      }
      const id = String(result.chat_id);
      if (!this._findChat(key, id)) {
        this._chats.unshift({ module: key, id, name: result.name || name, kind: 'group', unread: 0 });
      }
      if (active) await this._openChat(key, id);
      else this._renderList();
    };
    dialog.showModal();
    loadContacts();
  }

