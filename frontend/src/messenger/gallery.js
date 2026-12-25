  async _loadGallery() {
    const g = this._gallery;
    if (!g || g.loading || g.done) return;
    g.loading = true;
    g.error = '';
    this._renderGallery();
    try {
      const req = { type: 'chatassistant/messenger/media', module: g.chat.module, chat_id: String(g.chat.id), kind: g.kind, limit: 60 };
      if (g.next !== null && g.next !== undefined) req.before = g.next;
      const res = await this._hass.callWS(req);
      if (this._gallery !== g) return;
      const known = new Set(g.items.map((m) => String(m.id)));
      (res.items || []).forEach((m) => {
        if (!known.has(String(m.id)) && !m.deleted && !this._isMessageDeleted(m.module, m.chat_id, m.id)) g.items.push(m);
      });
      g.next = res.next ?? null;
      g.done = g.next === null;
      g.scanned += Number(res.scanned) || 0;
    } catch (err) {
      if (this._gallery !== g) return;
      g.error = (err && err.message) || caT('Fehler');
    }
    g.loading = false;
    this._renderGallery();
  }

  _renderGallery() {
    const g = this._gallery;
    const body = this.shadowRoot.querySelector('.g-body');
    if (!g || !body) return;
    const tab = CA_GALLERY_TABS.find((t) => t.kind === g.kind) || CA_GALLERY_TABS[0];
    const groups = [];
    g.items.forEach((m, idx) => {
      const label = caMsgMonthLabel(m.ts);
      if (!groups.length || groups[groups.length - 1].label !== label) groups.push({ label, rows: [] });
      groups[groups.length - 1].rows.push({ m, idx });
    });
    let html = groups.map((grp) => `<div class="g-month">${caEscape(grp.label)}</div>${
      g.kind === 'media'
        ? `<div class="g-grid">${grp.rows.map(({ m, idx }) => this._galleryTileHtml(m, idx)).join('')}</div>`
        : grp.rows.map(({ m, idx }) => (g.kind === 'docs' ? this._galleryDocHtml(m, idx) : this._galleryLinkHtml(m, idx))).join('')
    }`).join('');
    if (g.loading) html += `<div class="hint">${caT('Wird geladen …')}</div>`;
    else if (g.error) html += `<div class="hint">${caT('Konnte nicht geladen werden: {0}', caEscape(g.error))}</div><button type="button" class="g-more" data-g="more">${caT('Nochmal versuchen')}</button>`;
    else if (!g.items.length && g.done) html += `<div class="hint">${caT('{0} in diesem Chat.', caEscape(tab.empty))}</div>`;
    else if (!g.done) {
      const note = g.items.length ? caT('Ältere laden') : caT('Weiter suchen ({0} Nachrichten durchsucht)', g.scanned);
      html += `<button type="button" class="g-more" data-g="more">${caEscape(note)}</button>`;
    }
    body.innerHTML = html;
    this._observeGalleryThumbs(body);
  }

  _galleryTileHtml(m, idx) {
    if (m.media === 'video') {
      return `<button type="button" class="g-tile video" data-idx="${idx}" aria-label="${caT('Video vom {0}', caEscape(caMsgTime(m.ts, true)))}"><ha-icon icon="mdi:play-circle-outline"></ha-icon><span class="g-badge"><ha-icon icon="mdi:video" style="--mdc-icon-size:14px"></ha-icon></span></button>`;
    }
    return `<button type="button" class="g-tile" data-idx="${idx}" aria-label="${caT('Foto vom {0}', caEscape(caMsgTime(m.ts, true)))}"><img alt="" data-src="${caEscape(this._mediaPath(m))}"></button>`;
  }

  _galleryDocHtml(m, idx) {
    const file = m.file || {};
    const name = file.name || (m.media === 'audio' ? caT('Audio') : caT('Datei'));
    const meta = [caMsgSize(file.size), caMsgTime(m.ts, true), m.out ? caT('Du') : (m.sender || '')].filter(Boolean).join(' · ');
    return `<div class="g-row" data-idx="${idx}">
        <div class="g-ico"><ha-icon icon="${caMsgFileIcon(m)}"></ha-icon></div>
        <a class="g-main" href="#" data-g="file" data-media="${caEscape(this._mediaPath(m))}" data-name="${caEscape(file.name || caT('datei'))}">
          <span class="g-name">${caEscape(name)}</span><span class="g-meta">${caEscape(meta)}</span>
        </a>
        <button type="button" class="icon-btn" data-g="jump" title="${caT('Im Chat zeigen')}" aria-label="${caT('Im Chat zeigen')}"><ha-icon icon="mdi:message-arrow-left-outline"></ha-icon></button>
      </div>`;
  }

  _galleryLinkHtml(m, idx) {
    const urls = caMsgLinksOf(m);
    if (!urls.length) return '';
    const url = urls[0];
    const title = (m.link && m.link.url === url && m.link.title) || caMsgHost(url) || url;
    const snip = String(m.text || '').replace(/\s+/g, ' ').trim();
    const extra = urls.length > 1 ? ` (+${urls.length - 1})` : '';
    return `<div class="g-row" data-idx="${idx}">
        <div class="g-ico"><ha-icon icon="mdi:link-variant"></ha-icon></div>
        <a class="g-main" href="${caEscape(url)}" target="_blank" rel="noopener noreferrer">
          <span class="g-name">${caEscape(title)}</span>
          <span class="g-url">${caEscape(url)}${caEscape(extra)}</span>
          ${snip && snip !== url ? `<span class="g-snip">${caEscape(snip)}</span>` : ''}
          <span class="g-meta">${caEscape([caMsgTime(m.ts, true), m.out ? caT('Du') : (m.sender || '')].filter(Boolean).join(' · '))}</span>
        </a>
        <button type="button" class="icon-btn" data-g="jump" title="${caT('Im Chat zeigen')}" aria-label="${caT('Im Chat zeigen')}"><ha-icon icon="mdi:message-arrow-left-outline"></ha-icon></button>
      </div>`;
  }

  // Thumbnails are signed and loaded only when they scroll into view
  _observeGalleryThumbs(body) {
    if (this._galleryObserver) this._galleryObserver.disconnect();
    const imgs = Array.from(body.querySelectorAll('.g-tile img[data-src]'));
    const load = (img) => {
      img.dataset.media = img.dataset.src;
      img.removeAttribute('data-src');
      this._loadMedia(img);
    };
    if (!('IntersectionObserver' in window)) { imgs.forEach(load); return; }
    this._galleryObserver = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return;
        this._galleryObserver.unobserve(e.target);
        load(e.target);
      });
    }, { root: body, rootMargin: '200px' });
    imgs.forEach((img) => this._galleryObserver.observe(img));
  }

  _galleryJump(idx) {
    const g = this._gallery;
    const m = g && g.items[idx];
    if (!m) return;
    this._closeGallery();
    this._jumpTo(m, true);
  }

  // Full-screen viewer with swipe and arrow keys; only photos and videos
  async _openViewer(idx) {
    const g = this._gallery;
    const m = g && g.items[idx];
    if (!m) return;
    const root = this.shadowRoot;
    const viewer = root.querySelector('.g-viewer');
    const stage = viewer.querySelector('.g-stage');
    this._viewerIdx = idx;
    viewer.hidden = false;
    viewer.querySelector('.g-vinfo').innerHTML = `<strong>${caEscape(m.out ? caT('Du') : (m.sender || g.chat.name || ''))}</strong><span>${caEscape(new Date(m.ts).toLocaleString(caLocale(), { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }))}</span>`;
    viewer.querySelector('.g-nav.prev').disabled = idx <= 0;
    viewer.querySelector('.g-nav.next').disabled = idx >= g.items.length - 1 && g.done;
    stage.innerHTML = '<div class="hint">…</div>';
    viewer.focus?.();
    try {
      const url = await this._signedMedia(this._mediaPath(m));
      if (this._viewerIdx !== idx || viewer.hidden) return;
      const el = document.createElement(m.media === 'video' ? 'video' : 'img');
      if (m.media === 'video') { el.controls = true; el.autoplay = true; el.playsInline = true; } else { el.alt = caT('Foto'); }
      el.onerror = () => { this._mediaUrls.delete(this._mediaPath(m)); stage.innerHTML = `<div class="hint">${caT('Nicht verfügbar (zu groß oder nur am Handy)')}</div>`; };
      el._caPath = this._mediaPath(m);
      el.src = url;
      stage.innerHTML = '';
      stage.appendChild(el);
      if (m.text) {
        const cap = document.createElement('div');
        cap.className = 'g-cap';
        cap.textContent = m.text;
        stage.appendChild(cap);
      }
    } catch (err) {
      stage.innerHTML = `<div class="hint">${caT('Konnte nicht geladen werden.')}</div>`;
    }
  }

  _closeViewer(restoreFocus = false) {
    const viewer = this.shadowRoot && this.shadowRoot.querySelector('.g-viewer');
    if (!viewer || viewer.hidden) return;
    viewer.hidden = true;
    viewer.querySelector('.g-stage').innerHTML = '';
    if (restoreFocus) this.shadowRoot.querySelector(`.g-tile[data-idx="${this._viewerIdx}"]`)?.focus();
    this._viewerIdx = null;
  }

  async _viewerStep(delta) {
    const g = this._gallery;
    if (!g || this._viewerIdx === null || this._viewerIdx === undefined) return;
    const next = this._viewerIdx + delta;
    if (next < 0) return;
    if (next >= g.items.length) {
      if (g.done) return;
      await this._loadGallery();
      if (next >= g.items.length) return;
    }
    this._openViewer(next);
  }

  _viewerSave() {
    const g = this._gallery;
    const m = g && g.items[this._viewerIdx];
    if (!m) return;
    const ext = m.media === 'video' ? 'mp4' : 'jpg';
    this._download({ dataset: { media: this._mediaPath(m), name: (m.file && m.file.name) || `${m.media}-${m.id}.${ext}` } });
  }

  _wireGallery() {
    const pane = this.shadowRoot.querySelector('.gallery');
    const body = pane.querySelector('.g-body');
    const viewer = pane.querySelector('.g-viewer');
    pane.addEventListener('click', (ev) => {
      const tab = ev.target.closest('.g-tab');
      if (tab) { if (this._chatInfo?.kind !== tab.dataset.kind) this._galleryTab(tab.dataset.kind); return; }
      const tile = ev.target.closest('.g-tile');
      if (tile) { this._openViewer(Number(tile.dataset.idx)); return; }
      const act = ev.target.closest('[data-g]');
      if (!act) return;
      const name = act.dataset.g;
      const row = act.closest('[data-idx]');
      if (name === 'close') this._closeGallery(true);
      else if (name === 'info-retry') this._loadChatInfo();
      else if (name === 'chat-auto' && this._chatInfo && !this._chatInfo.busy) this._syncChatAuto(this._chatInfo, !this._chatInfo.auto);
      else if (name === 'mute') this._toggleMuteChat(act);
      else if (name === 'chat-timer') this._setChatTimer(act);
      else if (name.startsWith('group-') || name.startsWith('member-')) this._manageGroup(act);
      else if (name === 'more') this._loadGallery();
      else if (name === 'jump' && row) this._galleryJump(Number(row.dataset.idx));
      else if (name === 'file') { ev.preventDefault(); this._download(act); }
      else if (name === 'vclose') this._closeViewer(true);
      else if (name === 'prev') this._viewerStep(-1);
      else if (name === 'next') this._viewerStep(1);
      else if (name === 'vsave') this._viewerSave();
      else if (name === 'vjump') { const i = this._viewerIdx; this._closeViewer(); this._galleryJump(i); }
    });
    pane.addEventListener('keydown', (ev) => {
      if (!viewer.hidden) {
        if (ev.key === 'ArrowLeft') { ev.preventDefault(); this._viewerStep(-1); }
        else if (ev.key === 'ArrowRight') { ev.preventDefault(); this._viewerStep(1); }
        else if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); this._closeViewer(true); }
      } else if (caMsgTabKey(ev)) return;
      else if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); this._closeGallery(true); }
      if (ev.key === 'Tab') {
        const scope = viewer.hidden ? pane : viewer;
        const tabbable = Array.from(scope.querySelectorAll('button:not(:disabled), a[href], video[controls], [tabindex="0"]'))
          .filter((element) => element.tabIndex >= 0 && element.getClientRects().length);
        const boundary = ev.shiftKey ? tabbable[0] : tabbable.at(-1);
        if (ev.target === boundary || ev.target === viewer) {
          ev.preventDefault();
          (ev.shiftKey ? tabbable.at(-1) : tabbable[0])?.focus();
        }
      }
    });
    body.addEventListener('scroll', () => {
      const g = this._gallery;
      if (g && !g.done && !g.loading && !g.error && g.items.length && body.scrollHeight - body.scrollTop - body.clientHeight < 200) this._loadGallery();
    });
    // Swipe left/right in the viewer
    let startX = null;
    viewer.addEventListener('pointerdown', (ev) => { startX = ev.clientX; });
    viewer.addEventListener('pointerup', (ev) => {
      if (startX === null) return;
      const dx = ev.clientX - startX;
      startX = null;
      if (Math.abs(dx) > 50 && !ev.target.closest('video, button')) this._viewerStep(dx < 0 ? 1 : -1);
    });
  }

  // ---- search and jumping -------------------------------------------------

