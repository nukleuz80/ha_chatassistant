  _editedLabel(m) {
    if (!m.edited_at) return '';
    const stamp = new Date(m.edited_at);
    const label = caT('bearbeitet');
    const title = Number.isNaN(stamp.getTime()) ? label : caT('Bearbeitet am {0}', caFmt({
      dateStyle: 'medium', timeStyle: 'short',
    }).format(stamp));
    return `<span class="edited" title="${caEscape(title)}">${caEscape(label)}</span>`;
  }

  _linkPreviewHtml(url, preview) {
    const title = preview.title || preview.site_name || new URL(url).hostname;
    // link_preview.py returns a base64-encoded image data URL or null.
    const image = /^data:image\/[a-z0-9][a-z0-9.+-]*;base64,[A-Za-z0-9+/]+={0,2}$/i.test(preview.image)
      ? preview.image : '';
    return `
      <a class="link-preview" href="${caEscape(url)}" target="_blank" rel="noopener noreferrer"
        aria-label="${caEscape(caT('{0} – Linkvorschau, öffnet in einem neuen Tab', title))}">
        ${image ? `<img alt="" src="${caEscape(image)}" loading="lazy">` : ''}
        <span class="link-preview-text">
          <strong class="link-preview-title">${caEscape(title)}</strong>
          ${preview.site_name ? `<span class="link-preview-site">${caEscape(preview.site_name)}</span>` : ''}
          ${preview.description ? `<span class="preview-desc">${caEscape(preview.description)}</span>` : ''}
        </span>
      </a>`;
  }

  _getLinkPreview(url) {
    const cached = this._linkPreviewCache.get(url);
    if (cached) return cached.promise;
    const entry = { url };
    entry.promise = new Promise((resolve) => { entry.resolve = resolve; });
    this._linkPreviewCache.set(url, entry);
    this._linkPreviewQueue.push(entry);
    this._pumpLinkPreviews();
    return entry.promise;
  }

  _pumpLinkPreviews() {
    while (this._linkPreviewActive < 3 && this._linkPreviewQueue.length) {
      this._fetchLinkPreview(this._linkPreviewQueue.shift());
    }
  }

  async _fetchLinkPreview(entry) {
    this._linkPreviewActive += 1;
    let result = null;
    try {
      const preview = await this._hass.callWS({ type: 'chatassistant/messenger/link_preview', url: entry.url });
      if (preview?.enabled === true) result = preview;
    } catch (err) {
      // Cache failed requests too. The message and its text link still work.
    }
    entry.result = result;
    entry.resolve(result);
    this._linkPreviewActive -= 1;
    this._pumpLinkPreviews();
  }

  _msgLinkSlot(m) {
    const url = m.deleted ? '' : caMsgFirstHttpUrl(m.text);
    const result = url ? this._linkPreviewCache.get(url)?.result : null;
    const pending = url && result === undefined;
    return `<span class="msg-link"${pending ? ` data-url="${caEscape(url)}"` : ''}>${result ? this._linkPreviewHtml(url, result) : ''}</span>`;
  }

  _observeMessageLinks(scope) {
    const slots = scope.querySelectorAll('.msg-link[data-url]');
    if (!slots.length || !('IntersectionObserver' in window)) return;
    this._linkPreviewObserver ??= new IntersectionObserver((entries, observer) => {
      for (const { target, isIntersecting } of entries) {
        if (!isIntersecting || !target.isConnected) continue;
        observer.unobserve(target);
        const slot = target.querySelector('.msg-link[data-url]');
        if (slot) this._showMessageLink(slot);
      }
    });
    for (const slot of slots) this._linkPreviewObserver.observe(slot.parentElement);
  }

  async _showMessageLink(slot) {
    const url = slot.dataset.url;
    const result = await this._getLinkPreview(url);
    if (!result || !this._started || slot.getRootNode() !== this.shadowRoot) return;
    slot.innerHTML = this._linkPreviewHtml(url, result);
    if (this._stick && !this._jumped && !this._menuMsg) this._scrollEnd();
  }

  _clearDraftLink() {
    if (!this._draftLink) return;
    clearTimeout(this._draftLink.timer);
    this._draftLink = null;
    this.shadowRoot.querySelector('.draft-link-preview').hidden = true;
    this.shadowRoot.querySelector('.draft-link-content').replaceChildren();
  }

  _syncDraftLink(text) {
    if (this._draftLink?.text === text) return;
    const url = caMsgFirstHttpUrl(text);
    const bar = this.shadowRoot.querySelector('.draft-link-preview');
    if (url && this._draftLink?.url === url && !bar.hidden) {
      this._draftLink.text = text;
      return;
    }
    this._clearDraftLink();
    if (!url) return;
    const draft = { text, url };
    this._draftLink = draft;
    draft.timer = setTimeout(async () => {
      const result = await this._getLinkPreview(url);
      if (!result || this._draftLink !== draft) return;
      bar.hidden = false;
      bar.querySelector('.draft-link-content').innerHTML = this._linkPreviewHtml(url, result);
      if (this._stick && !this._jumped) this._scrollEnd();
    }, 600);
  }

