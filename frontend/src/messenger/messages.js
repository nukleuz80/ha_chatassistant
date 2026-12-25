  _msgLocationHtml(m) {
    const loc = m && m.location;
    const url = caLocationUrl(loc);
    if (!url || m.deleted) return '';
    const title = loc.name || caT('Standort');
    const coords = `${Number(loc.lat).toFixed(4)}, ${Number(loc.lon).toFixed(4)}`;
    return `
        <a class="preview loc-card" href="${caEscape(url)}" target="_blank" rel="noopener noreferrer">
          <span class="loc-head"><ha-icon icon="mdi:map-marker"></ha-icon><span>${caEscape(title)}</span></span>
          ${loc.zone ? `<span class="loc-zone"><ha-icon icon="mdi:home-map-marker"></ha-icon>${caEscape(loc.zone)}</span>` : ''}
          ${loc.address ? `<span class="preview-desc">${caEscape(loc.address)}</span>` : ''}
          <span class="preview-desc">${caEscape(coords)}</span>
        </a>`;
  }

  // Only consecutive photos can share a grid. Day dividers and deletion
  // markers stay in their original positions. The adapter scopes album_id
  // to the sender's numeric ID, independently of the visible display name.
  _joinAlbum(row) {
    const prev = row.previousElementSibling;
    if (!row.dataset.album || !prev) return;
    let album = prev.matches('.album') ? prev : null;
    const last = album ? album.lastElementChild : prev;
    if (last.dataset.album !== row.dataset.album || last.dataset.chat !== row.dataset.chat
        || last.classList.contains('out') !== row.classList.contains('out')) return;
    if (!album) {
      album = document.createElement('div');
      album.className = last.classList.contains('out') ? 'album out' : 'album';
      album.setAttribute('role', 'group');
      album.setAttribute('aria-label', caT('Fotoalbum'));
      last.before(album);
      album.append(last);
    }
    album.append(row);
  }

  // One message bubble; shared by the full render and by appending (D9)
  _msgHtml(m, showSender) {
    const albumId = m.module === 'telegram' && m.chat_id != null && m.media === 'photo'
      && !m.deleted && !m.view_once && !m.kind && m.album_id;
    const group = albumId ? ` data-album="${caEscape(albumId)}" data-chat="${caEscape(String(m.chat_id))}"` : '';
    const media = m.contact ? this._contactHtml(m.contact) : this._mediaHtml(m);
    const sticker = !m.deleted && (m.media === 'sticker' || m.kind === 'sticker');
    const text = m.poll && m.text === m.poll.question ? '' : m.text;
    const quote = m.reply && m.reply.id != null ? `
        <div class="quote" data-reply="${caEscape(String(m.reply.id))}" role="button" tabindex="0">
          <strong>${caEscape(m.reply.sender || caT('Antwort auf'))}</strong><span>${caEscape(m.reply.deleted ? caT('Nachricht gelöscht') : m.reply.text || caT('Nachricht'))}</span>
        </div>` : '';
    const ticks = m.out ? (m.read ? ' <span class="read">✓✓</span>' : ' ✓') : '';
    return `
        <div class="msg ${m.out ? 'out' : ''}${m.deleted ? ' deleted' : ''}${sticker ? ' sticker-message' : ''}${m.mentioned_me && !m.deleted ? ' mentioned-me' : ''}" data-id="${caEscape(String(m.id))}"${group}${m.deleted ? ' tabindex="-1"' : this._canReact(m) || this._canEdit(m) || this._canDelete(m) || this._canForward(m) || this._canStar(m) ? ' tabindex="0" aria-haspopup="menu" aria-keyshortcuts="Shift+F10"' : ''}>
          ${showSender && !m.out && m.sender ? `<div class="sender" style="color:color-mix(in srgb, ${caMsgAvatarColor(m.sender)} 70%, var(--primary-text-color))">${caEscape(m.sender)}</div>` : ''}
          ${quote}
          ${m.forwarded && !m.deleted ? `<div class="edited forwarded">${caT('Weitergeleitet')}</div>` : ''}
          ${albumId ? `<button type="button" class="album-photo">${media}</button>` : media}
          ${m.poll ? this._pollHtml(m) : ''}
          ${this._msgLocationHtml(m)}
          <span class="msg-text"${text || m.deleted ? '' : ' hidden'}>${m.deleted ? caEscape(caT('Nachricht gelöscht')) : caMsgFormatMentions(text, m.links, m.mentions)}</span>
          <div class="tl-slot" role="status">${this._translationInner(m)}</div>
          ${this._msgLinkSlot(m)}
          <span class="meta">${m.starred && !m.deleted ? `<span class="msg-star" title="${caT('Markiert')}" aria-label="${caT('Markiert')}">⭐</span>` : ''}<span class="msg-edit-info">${this._editedLabel(m)}</span>${caEscape(caMsgTime(m.ts, false))}${ticks}</span>
          <div class="msg-reactions">${this._reactionBar(m)}</div>
          ${m.deleted ? '' : `<button type="button" class="msg-actions" aria-haspopup="menu" aria-expanded="false"
            title="${caT('Nachrichtenmenü')}" aria-label="${caT('Nachrichtenmenü')}"><ha-icon icon="mdi:dots-horizontal"></ha-icon></button>`}
        </div>`;
  }

  _renderMessages(scrollToEnd) {
    const box = this.shadowRoot.querySelector('.msgs');
    const composer = this.shadowRoot.querySelector('.composer');
    this._linkPreviewObserver?.disconnect();
    if (!this._open) {
      box.innerHTML = `<div class="empty">${caT('Wähle links einen Chat aus.')}</div>`;
      composer.style.display = 'none';
      return;
    }
    composer.style.display = this._open.kind === 'channel' ? 'none' : '';
    this._renderComposer();
    const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    const showSender = this._open.kind === 'group';
    let lastDay = '';
    const parts = [];
    for (const m of this._messages) {
      const d = m.ts ? new Date(m.ts) : null;
      const day = d ? d.toDateString() : '';
      if (day && day !== lastDay) {
        parts.push(`<div class="day">${caEscape(caMsgDayLabel(d))}</div>`);
        lastDay = day;
      }
      parts.push(this._msgHtml(m, showSender));
    }
    box.innerHTML = parts.join('') || `<div class="empty">${caT('Noch keine Nachrichten.')}</div>`;
    if (this._open.module === 'telegram') {
      box.querySelectorAll('.msg[data-album]').forEach((row) => this._joinAlbum(row));
    }
    if (this._selection) this._syncSelection();
    this._loadMessageMedia(box);
    if (scrollToEnd) this._stick = true;
    if (scrollToEnd || atBottom || this._stick) box.scrollTop = box.scrollHeight;
    this._observeMessageLinks(box);
    this._autoTranscribe();
  }

  // ---- voice message transcripts --------------------------------------

