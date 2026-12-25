  _mediaPath(m) {
    return `/api/chatassistant/messenger/media/${m.module}/${m.chat_id}/${m.id}`;
  }

  async _signedMedia(path) {
    const target = path.split('/').slice(-3);
    if (this._isMessageDeleted(...target)) throw new Error();
    const urls = this._mediaUrls;
    const url = await urls.get(this._hass, path, 86400);
    if (this._isMessageDeleted(...target)) {
      urls.delete(path);
      throw new Error();
    }
    return url;
  }

  // Visible pictures stay as they are. Lazy ones further down and unfinished
  // players would still ask for the old URL and get a new one.
  _renewMedia(ready) {
    for (const el of this.shadowRoot.querySelectorAll('img, audio, video')) {
      if (!el._caPath || !el.getAttribute('src')) continue;
      if (el.tagName === 'IMG') {
        if (el.complete && el.naturalWidth) continue;
        el.removeAttribute('src');
        this._loadMedia(el);
      } else if (ready && !caFullyBuffered(el)) this._renewPlayer(el);
    }
  }

  async _renewPlayer(el) {
    try {
      const url = await this._signedMedia(el._caPath);
      const { currentTime, paused, ended } = el;
      if (el.controls && (paused || ended)) el.autoplay = false;
      el.src = url;
      if (currentTime && !ended) el.currentTime = currentTime;
      if (!paused && !ended) await el.play();
    } catch (err) {
      console.debug('[ChatAssistant] Player not renewed:', err);
    }
  }

  async _copyArrival(m, row) {
    const card = this.getRootNode().host;
    const { user, connection } = this._hass;
    if (m.media !== 'voice' || this._arrivalBusy || !user.is_admin || !card?._xploraTabAvailable?.()) return;
    this._arrivalBusy = true;
    try {
      const { threads } = await this._hass.callWS({ type: 'chatassistant/xplora/threads' });
      const watches = threads.filter(thread => thread.status === 'ready');
      if (!watches.length) { this._toast(caT('Keine Xplora-Uhr gefunden.')); return; }
      const watch = watches.length === 1 ? watches[0].entity_id : await caDialog(this.shadowRoot, {
        title: caT('Xplora-Uhr'),
        options: watches.map(thread => ({ value: thread.entity_id, label: thread.name })),
        confirmText: caT('Für Ankunft übernehmen'),
      });
      if (!watch || !row.isConnected || this._hass.connection !== connection || this._hass.user.id !== user.id) return;
      const response = await fetch(await this._signedMedia(this._mediaPath(m)));
      if (!response.ok) throw new Error();
      const blob = await response.blob();
      if (blob.size > 12000000) throw new Error();
      if (!row.isConnected || this._hass.connection !== connection || this._hass.user.id !== user.id) return;
      card._xploraLinkedWatch = watch;
      card._arrivalClip = { blob, watch, connection, owner: user.id };
      card._goHomeTab('xplora');
    } catch {
      this._toast(caT('Konnte nicht geladen werden.'));
    } finally {
      this._arrivalBusy = false;
    }
  }

  async _play(button) {
    const path = button.dataset.media;
    button.disabled = true;
    try {
      const url = await this._signedMedia(path);
      if (!button.isConnected) return;
      const el = document.createElement(button.dataset.kind === 'video' ? 'video' : 'audio');
      el.controls = true;
      el.autoplay = true;
      el.preload = 'auto';
      if (el.tagName === 'VIDEO') { el.playsInline = true; el.className = 'video'; } else { el.className = 'audio'; }
      el.onerror = () => {
        this._mediaUrls.delete(path);
        const note = document.createElement('div');
        note.className = 'media';
        note.textContent = caT('{0} nicht verfügbar (zu groß oder nur am Handy)', button.dataset.label || caT('Anhang'));
        el.replaceWith(note);
      };
      el._caPath = path;
      el.src = url;
      button.replaceWith(el);
    } catch (err) {
      button.disabled = false;
      this._toast(caT('Konnte nicht geladen werden.'));
    }
  }

  async _download(link) {
    try {
      const url = await this._signedMedia(link.dataset.media);
      if (link.isConnected === false) return;
      const a = document.createElement('a');
      a.href = url;
      a.download = link.dataset.name || caT('datei');
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      this._toast(caT('Datei konnte nicht geladen werden.'));
    }
  }

  // ---- chat info and gallery ---------------------------------------------

