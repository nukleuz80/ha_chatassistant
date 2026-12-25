  _hideToast() {
    // Only the progress notice ("Wird gesendet …") goes away early
    if (this._infoToast) this._infoToast.remove();
    this._infoToast = null;
  }

  _toast(text, info = false) {
    // Same notices as the rest of the card (stack, close button, screen reader)
    const toast = caToast(this.shadowRoot, text, info ? 'info' : 'error', 4000);
    if (info) {
      if (this._infoToast) this._infoToast.remove();
      this._infoToast = toast;
    }
  }

  _autoGrow(el) {
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }

  _loadMessageMedia(box) {
    box.querySelectorAll('img.photo, video.msg-gif').forEach((el) => this._loadMedia(el));
  }

  async _loadMedia(el) {
    const path = el.dataset.media || el._caPath;
    if (!path || !this._hass) return;
    el._caPath = path; // the chat list drops data-media
    // Pictures arrive after the first scroll; stay at the end if we were there
    const avatar = el.classList.contains('chat-avatar-photo');
    if (!avatar) {
      el.addEventListener(el.tagName === 'VIDEO' ? 'loadedmetadata' : 'load', () => {
        if (this._stick && !this._jumped) this._scrollEnd();
      }, { once: true });
    }
    el.onerror = () => {
      this._mediaUrls.delete(path);
      if (avatar) { el.remove(); return; }
      const note = document.createElement('div');
      note.className = 'media';
      note.textContent = el.classList.contains('msg-gif') ? caT('GIF nicht verfügbar')
        : el.classList.contains('msg-sticker') ? caT('Sticker nicht verfügbar') : caT('📷 Foto nicht verfügbar');
      el.replaceWith(note);
    };
    try {
      const url = await this._signedMedia(path);
      if (this.shadowRoot.contains(el)) el.src = url;
    } catch (err) {
      el.onerror();
    }
  }

  _moduleBadge(module) {
    const info = CA_MESSENGER_MODULES[module] || { label: module, icon: '💬', color: 'var(--primary-color)' };
    return `<span class="badge" style="background:${info.color}" title="${caEscape(info.label)}">${info.icon}</span>`;
  }

  _chatAvatar(chat, withBadge = false) {
    const id = chat.avatar_id;
    const path = (chat.module === 'matrix' || chat.module === 'signal') && /^avatar-[a-f0-9]{24}$/.test(id || '')
      ? this._mediaPath({ module: chat.module, chat_id: chat.id, id })
      : '';
    const photo = path ? `<img class="chat-avatar-photo" alt="" loading="lazy" data-media="${caEscape(path)}">` : '';
    return `<span class="avatar" aria-hidden="true" style="background:${caMsgAvatarColor(chat.name)}">${caEscape(caMsgInitials(chat.name))}${photo}${withBadge ? this._moduleBadge(chat.module) : ''}</span>`;
  }

  _statusHtml() {
    const lines = [];
    if (this._notice) lines.push(caEscape(this._notice));
    const modules = this._shownModules();
    if (!modules.length && !this._notice) {
      lines.push(caT('Kein Messenger aktiv. Einschalten unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren.'));
    }
    for (const m of modules) {
      const name = caEscape(m.name || m.key);
      if (m.status === 'starting') lines.push(caT('{0} verbindet …', name));
      else if (m.status === 'unauthorized' && m.error === 'choose_account') lines.push(caT('{0}: Die Signal-App hat mehrere Konten. Wähle eines aus unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Signal.', name));
      else if (m.status === 'unauthorized' && m.error === 'not_registered') lines.push(caT('{0}: Die Nummer ist noch nicht registriert – bitte in den ChatAssistant-Optionen registrieren oder koppeln.', name));
      else if (m.status === 'unauthorized') lines.push(caT('{0}: bitte in den ChatAssistant-Optionen anmelden.', name));
      else if (m.status === 'pairing') {
        const qr = this._qr[m.key];
        lines.push(`<div class="pair"><strong>${caT('{0} koppeln', name)}</strong><br>${caEscape(CA_MESSENGER_PAIR_HINT[m.key] || caT('Am Handy: {0} → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen, dann diesen Code scannen.', m.name || m.key))}${qr ? `<img class="qr" alt="${caT('QR-Code')}" src="${caEscape(qr)}">` : `<br>${caT('QR-Code wird geladen …')}`}</div>`);
      }
      else if (m.status === 'error') lines.push(caT('{0}: Verbindung fehlgeschlagen ({1}).', name, caEscape(m.error || '')));
    }
    for (const [key, err] of Object.entries(this._errors || {})) {
      if (key === 'all') {
        lines.push(caT('Chats konnten nicht geladen werden ({0}).', caEscape(err)));
        continue;
      }
      if (this._only && key !== this._only) continue;
      const mod = this._modules.find((m) => m.key === key);
      const label = caEscape((mod && mod.name) || key);
      lines.push(caT('{0}: Chats konnten gerade nicht geladen werden ({1}).{2}', label, caEscape(err), modules.length > 1 ? caT(' Die anderen Messenger sind unten zu sehen.') : ''));
    }
    return lines.map((l) => `<div>${l}</div>`).join('');
  }

