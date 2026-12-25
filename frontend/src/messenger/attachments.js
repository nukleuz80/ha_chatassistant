  _richAttachmentSupported(kind) {
    const chat = this._open;
    if (!chat || String(chat.id).startsWith('import_')
      || this._hass?.user?.is_admin === false) return false;
    const mod = this._modules.find(({ key }) => key === chat.module);
    if (mod?.status !== 'connected') return false;
    if (kind === 'poll') return mod.capabilities?.includes('polls') || CA_MSG_POLL_MODULES.includes(mod.key);
    const capability = { contact: 'contact_send', sticker: 'sticker_send', gif: 'media_send' }[kind];
    return !!mod.capabilities?.includes(capability);
  }

  _canSendLocation() {
    return this._supports('location') && this._hass?.user?.is_admin !== false;
  }

  _hasAttachmentMenu() {
    return this._canSendLocation() || ['contact', 'poll', 'sticker', 'gif'].some((kind) => this._richAttachmentSupported(kind));
  }

  _openAttachPop(last = false) {
    const pop = this.shadowRoot.querySelector('.attach-pop');
    if (!pop) return;
    const canLoc = this._canSendLocation();
    const zones = !canLoc ? [] : Object.values(this._hass?.states || {})
      .filter((s) => s && String(s.entity_id || '').startsWith('zone.') && s.attributes && Number.isFinite(Number(s.attributes.latitude)) && Number.isFinite(Number(s.attributes.longitude)))
      .slice(0, 8);
    const canSticker = this._richAttachmentSupported('sticker');
    const canGif = this._richAttachmentSupported('gif');
    const option = (act, icon, label, extra = '') => `<button type="button" role="menuitem" tabindex="-1" class="attach-opt" data-loc="${act}"${extra}><ha-icon icon="mdi:${icon}"></ha-icon><span>${caEscape(label)}</span></button>`;
    pop.innerHTML = `
      ${this._supports('media_send') ? option('file', 'paperclip', caT('Foto, Video oder Datei senden')) : ''}
      ${this._richAttachmentSupported('contact') ? option('contact', 'card-account-phone-outline', caT('Kontakt teilen')) : ''}
      ${this._richAttachmentSupported('poll') ? option('poll', 'poll', caT('Umfrage erstellen')) : ''}
      ${canSticker || canGif ? option('animation', 'sticker-emoji', this._animationTitle(canSticker, canGif)) : ''}
      ${canLoc ? option('gps', 'crosshairs-gps', caT('Meinen Standort senden')) : ''}
      ${zones.map((z) => option('zone', 'home-map-marker', caT('Zone senden: {0}', z.attributes.friendly_name || z.entity_id),
        ` data-entity="${caEscape(z.entity_id)}"`)).join('')}`;
    pop.hidden = false;
    this._attachPop = true;
    this.shadowRoot.querySelector('.attach').setAttribute('aria-expanded', 'true');
    const items = pop.querySelectorAll('button');
    (last ? items[items.length - 1] : items[0])?.focus();
  }

  _closeAttachPop(restoreFocus = false) {
    const pop = this.shadowRoot.querySelector('.attach-pop');
    if (pop) { pop.hidden = true; pop.innerHTML = ''; }
    this._attachPop = false;
    const trigger = this.shadowRoot.querySelector('.attach');
    if (trigger?.hasAttribute('aria-haspopup')) trigger.setAttribute('aria-expanded', 'false');
    if (restoreFocus) trigger?.focus();
  }

  _animationTitle(sticker, gif) {
    if (sticker && gif) return caT('Sticker oder GIF senden');
    return sticker ? caT('Sticker senden') : caT('GIF senden');
  }

  _openRichAttachment(kind) {
    const chat = this._open;
    const dialog = this.shadowRoot.querySelector('.rich-attachment');
    const sticker = this._richAttachmentSupported('sticker');
    const gif = this._richAttachmentSupported('gif');
    const accept = [sticker && '.webp', sticker && chat?.module === 'telegram' && '.tgs', gif && '.gif'].filter(Boolean).join(',');
    const title = { contact: caT('Kontakt teilen'), poll: caT('Umfrage erstellen'), animation: this._animationTitle(sticker, gif) }[kind];
    const fields = {
      contact: `
        <label class="contact-book" hidden>${caT('Telefonbuch')}
          <select name="contact_id"><option value="">${caT('Kontakt manuell eingeben')}</option></select>
        </label>
        <div class="contact-manual">
          <label>${caT('Name')}<input name="name" maxlength="200" required autofocus></label>
          <label>${caT('Telefonnummer')}<input name="number" type="tel" maxlength="80" required></label>
        </div>`,
      poll: `
        <label>${caT('Frage')}<input name="question" maxlength="300" required autofocus></label>
        <div class="poll-fields"></div>
        <button type="button" class="ca-btn-text add-poll-option">${caT('Antwort hinzufügen')}</button>
        <label class="rich-check"><input name="multiple_answers" type="checkbox">${caT('Mehrfachauswahl erlauben')}</label>`,
      animation: `<label>${caT('Datei auswählen')} (${accept})<input name="file" type="file" accept="${accept}" required autofocus></label>`,
    };
    dialog.innerHTML = `
      <form class="ca-dialog" aria-labelledby="rich-attachment-title">
        <h3 id="rich-attachment-title">${caEscape(title)}</h3>
        <fieldset>${fields[kind]}</fieldset>
        <p class="rich-attachment-error" role="alert"></p>
        <div class="ca-dialog-actions">
          <button type="button" class="ca-btn-text" data-cancel>${caT('Abbrechen')}</button>
          <button type="submit" class="ca-btn-filled">${caT('Senden')}</button>
        </div>
      </form>`;
    const form = dialog.querySelector('form');
    dialog.setAttribute('aria-labelledby', 'rich-attachment-title');
    if (kind === 'animation') {
      const preview = document.createElement('div');
      form.querySelector('fieldset').append(preview);
      form.elements.file.onchange = () => {
        const file = form.elements.file.files[0];
        preview.innerHTML = file ? caFileMeter(file.size, this._uploadLimit()) : '';
        form.querySelector('[type=submit]').disabled = file?.size > this._uploadLimit();
      };
    }
    if (kind === 'contact') this._loadContactChoices(form);
    if (kind === 'poll') this._wirePollFields(form);
    form.querySelector('[data-cancel]').onclick = () => dialog.close();
    form.onsubmit = (ev) => {
      ev.preventDefault();
      this._submitRichAttachment(dialog, form, kind, chat);
    };
    dialog.oncancel = (ev) => { if (form.dataset.sending) ev.preventDefault(); };
    dialog.onclose = () => {
      if (dialog.open) return;
      dialog.replaceChildren();
      if (this._open === chat && this.isConnected) this.shadowRoot.querySelector('.attach').focus();
    };
    dialog.showModal();
  }

  async _loadContactChoices(form) {
    const select = form.elements.contact_id;
    const manual = form.querySelector('.contact-manual');
    select.onchange = () => {
      manual.hidden = !!select.value;
      form.elements.name.disabled = manual.hidden;
      form.elements.number.disabled = manual.hidden;
    };
    try {
      const { contacts = [] } = await this._hass.callWS({ type: 'chatassistant/phone/contacts' });
      if (!form.isConnected) return;
      for (const contact of contacts) {
        if (contact.id) select.add(new Option(`${contact.name} · ${contact.number}`, contact.id));
      }
      select.closest('label').hidden = select.options.length === 1;
    } catch (err) {
      // Manual sharing is also available on installations without a phone book.
    }
  }

  _wirePollFields(form) {
    const fields = form.querySelector('.poll-fields');
    const add = form.querySelector('.add-poll-option');
    const refresh = () => {
      [...fields.children].forEach((row, i) => {
        row.querySelector('span').textContent = caT('Antwort {0}', i + 1);
        const remove = row.querySelector('button');
        remove.hidden = fields.children.length <= 2;
        remove.setAttribute('aria-label', caT('Antwort {0} entfernen', i + 1));
      });
      add.hidden = fields.children.length >= 12;
    };
    const append = () => {
      const row = document.createElement('div');
      row.className = 'poll-field';
      row.innerHTML = '<label><span></span><input name="options" maxlength="120" required></label>'
        + '<button type="button" class="icon-btn"><ha-icon icon="mdi:close"></ha-icon></button>';
      const input = row.querySelector('input');
      row.querySelector('button').onclick = () => {
        const neighbor = row.nextElementSibling || row.previousElementSibling;
        row.remove();
        refresh();
        neighbor?.querySelector('input').focus();
      };
      fields.append(row);
      refresh();
      return input;
    };
    append();
    append();
    add.onclick = () => append().focus();
  }

  async _submitRichAttachment(dialog, form, kind, chat) {
    if (this._open !== chat || this._sending || form.dataset.sending) return;
    const values = new FormData(form);
    const file = values.get('file');
    const isGif = kind === 'animation' && /\.gif$/i.test(file?.name || '');
    const error = form.querySelector('.rich-attachment-error');
    const reportError = (text) => { error.textContent = text; };
    if (!this._richAttachmentSupported(kind === 'animation' ? (isGif ? 'gif' : 'sticker') : kind)) {
      reportError(caT('Dieser Anhang wird in diesem Chat nicht unterstützt.'));
      return;
    }
    let command;
    let fields;
    if (kind === 'contact') {
      command = 'send_contact';
      const contact_id = values.get('contact_id');
      if (contact_id) fields = { contact_id };
      else {
        const name = values.get('name').trim();
        const number = values.get('number').trim();
        if (!name || !/^[+0-9(). /#*xX-]{1,80}$/.test(number) || !/\d/.test(number)) {
          reportError(caT('Gib einen Namen und eine gültige Telefonnummer ein.'));
          return;
        }
        fields = { name, numbers: [number] };
      }
    } else if (kind === 'poll') {
      command = 'poll_create';
      const question = values.get('question').trim();
      const options = values.getAll('options').map((option) => option.trim());
      if (!question || options.some((option) => !option)) {
        reportError(caT('Gib eine Frage ein und fülle alle Antworten aus.'));
        return;
      }
      fields = { question, options, multiple_answers: values.has('multiple_answers') };
    } else {
      if (!file?.size || !form.elements.file.accept.split(',').some((ext) => file.name.toLowerCase().endsWith(ext))) {
        reportError(caT('Wähle eine Datei in einem der angegebenen Formate.'));
        return;
      }
      if (file.size > this._uploadLimit()) {
        reportError(caT('Die Datei ist zu groß (höchstens {0}).', caUploadSize(this._uploadLimit())));
        return;
      }
      command = 'send_sticker';
    }
    error.textContent = '';
    form.dataset.sending = '1';
    form.setAttribute('aria-busy', 'true');
    form.querySelectorAll('fieldset, button').forEach((el) => { el.disabled = true; });
    const reply = this._reply;
    try {
      if (isGif) {
        const gif = file.type === 'image/gif' ? file : new File([file], file.name, { type: 'image/gif' });
        if (!await this._upload(gif, { reportError })) return;
      } else {
        this._sending = true;
        this._renderComposer();
        if (kind === 'animation') {
          const data = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () => reject(reader.error);
            reader.readAsDataURL(file);
          });
          if (this._open !== chat || !form.isConnected) return;
          fields = { filename: file.name, content_base64: data.slice(data.indexOf(',') + 1) };
        }
        const res = await this._hass.callWS({
          type: `chatassistant/messenger/${command}`, module: chat.module, chat_id: String(chat.id), ...fields,
          ...(reply && kind !== 'poll' ? { reply_to: String(reply.id) } : {}),
        });
        if (kind !== 'poll' && this._open === chat && this._reply === reply) this._setReply(null);
        if (res?.message?.id != null) this._onEvent({ type: 'sent', module: chat.module, message: res.message });
      }
      if (form.isConnected) dialog.close();
    } catch (err) {
      reportError(caT('Senden fehlgeschlagen: {0}', err?.message || ''));
    } finally {
      if (!isGif) {
        this._sending = false;
        this._renderComposer();
      }
      delete form.dataset.sending;
      form.removeAttribute('aria-busy');
      form.querySelectorAll('fieldset, button').forEach((el) => { el.disabled = false; });
      if (dialog.open && form.isConnected) form.querySelector('[type="submit"]').focus();
    }
  }

  async _sendLocationCoords(lat, lon, name) {
    const chat = this._open;
    if (!chat || this._sending) return;
    this._sending = true;
    this._renderComposer();
    try {
      const req = {
        type: 'chatassistant/messenger/send_location',
        module: chat.module,
        chat_id: String(chat.id),
        lat,
        lon,
        ...(name ? { name } : {}),
        ...(this._reply ? { reply_to: String(this._reply.id) } : {}),
      };
      const res = await this._hass.callWS(req);
      this._setReply(null);
      if (res && res.message && res.message.id != null) {
        this._onEvent({ type: 'sent', module: chat.module, message: res.message });
      }
    } catch (err) {
      this._toast(caT('Standort senden fehlgeschlagen: {0}', (err && err.message) || ''));
    } finally {
      this._sending = false;
      this._renderComposer();
    }
  }

  async _sendBrowserLocation() {
    if (!navigator.geolocation) {
      this._toast(caT('Dieser Browser unterstützt keine Standortabfrage.'));
      return;
    }
    const ok = await caConfirm(this.shadowRoot, {
      title: caT('Standort senden?'),
      text: caT('Dein aktueller Standort wird an diesen Chat gesendet.'),
      okText: caT('Senden'),
    });
    if (!ok) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => this._sendLocationCoords(pos.coords.latitude, pos.coords.longitude, ''),
      () => this._toast(caT('Standort konnte nicht ermittelt werden.')),
      { enableHighAccuracy: false, timeout: 10000 }
    );
  }

  async _sendZoneLocation(entityId) {
    const state = this._hass && this._hass.states && this._hass.states[entityId];
    if (!state || !state.attributes) return;
    const lat = Number(state.attributes.latitude);
    const lon = Number(state.attributes.longitude);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
    await this._sendLocationCoords(lat, lon, state.attributes.friendly_name || entityId);
  }

