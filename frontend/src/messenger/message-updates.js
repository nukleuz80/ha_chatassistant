  _mediaHtml(m) {
    if (!m.media) return '';
    // Opening it here would use up the only look the sender allowed
    if (m.view_once) {
      return `<div class="media"><ha-icon class="ca-i" icon="mdi:numeric-1-circle-outline"></ha-icon> ${caT('Einmal ansehen (nur am Handy)')}</div>`;
    }
    const path = caEscape(this._mediaPath(m));
    const mime = m.file?.mime || '';
    if (m.kind === 'gif' || mime === 'image/gif') {
      const label = caT('GIF');
      if (mime !== 'image/gif' && (m.media === 'video' || mime.startsWith('video/'))) {
        return `<video class="msg-gif" data-media="${path}" aria-label="${label}" autoplay muted loop playsinline controls disablepictureinpicture></video>`;
      }
      return `<img class="photo msg-gif" alt="${label}" loading="lazy" data-media="${path}">`;
    }
    const sticker = m.kind === 'sticker' || m.media === 'sticker';
    const tgs = sticker && (mime === 'application/x-tgsticker' || /\.tgs$/i.test(m.file?.name || ''));
    if (!tgs && (m.media === 'photo' || sticker)) {
      return `<img class="photo${sticker ? ' msg-sticker' : ''}" alt="${sticker ? caT('Sticker') : caT('Foto')}" loading="lazy" data-media="${path}">`;
    }
    // Inside the bubble the MDI icons speak; the emoji stay for text previews
    const label = (CA_MSG_MEDIA_LABELS[m.media] || caT('📎 Anhang')).replace(/^\S+\s/, '');
    if (m.media === 'voice' || m.media === 'audio' || m.media === 'video') {
      const name = m.media === 'audio' && m.file && m.file.name ? ` · ${caEscape(m.file.name)}` : '';
      return `<button type="button" class="play" data-media="${path}" data-kind="${m.media === 'video' ? 'video' : 'audio'}" data-label="${caEscape(label)}"><ha-icon icon="mdi:play"></ha-icon> ${caEscape(label)}${name}</button>`
        + `<div class="tr-slot" role="status">${this._transcriptInner(m)}</div>`;
    }
    const file = m.file || {};
    const name = tgs ? caT('Sticker herunterladen') : file.name || label;
    const size = caMsgSize(file.size);
    return `<a class="file${tgs ? ' sticker-download' : ''}" href="#" data-media="${path}" data-name="${caEscape(file.name || (tgs ? 'sticker.tgs' : caT('datei')))}"><ha-icon class="ca-i" icon="mdi:paperclip"></ha-icon> <span>${caEscape(name)}</span>${size ? ` <small>${caEscape(size)}</small>` : ''} <ha-icon class="ca-i" icon="mdi:download"></ha-icon></a>`;
  }

  _canReact(m) {
    const module = this._modules.find((mod) => mod.key === this._open?.module);
    return module?.status === 'connected' && module.capabilities?.includes('reactions')
      && !String(this._open.id).startsWith('import_') && !String(m.cursor).startsWith('arch:')
      && m.reaction_allowed !== false && !m.deleted;
  }

  _canEdit(m) {
    const module = this._modules.find((mod) => mod.key === this._open?.module);
    return module?.status === 'connected' && module.capabilities?.includes('edit')
      && m.out && !!m.text && m.edit_allowed === true && !m.deleted && !m.archived
      && !String(this._open.id).startsWith('import_')
      && (m.edit_until == null || Date.now() < m.edit_until);
  }

  _canDelete(m) {
    const module = this._modules.find((mod) => mod.key === this._open?.module);
    return module?.status === 'connected' && module.capabilities?.includes('delete_for_all')
      && m.out && m.delete_allowed === true && !m.deleted && !m.archived
      && !String(this._open.id).startsWith('import_')
      && (m.delete_until == null || Date.now() < m.delete_until);
  }

  _canForward(m) {
    const module = this._modules.find((mod) => mod.key === this._open?.module);
    return module?.status === 'connected' && m.id != null && !m.deleted && !m.archived
      && !String(this._open.id).startsWith('import_')
      && !(module.key === 'matrix' && m.reaction_allowed === false)
      && (!!m.text || !!m.media || module.capabilities?.includes('forward'));
  }

  _deletionKey(module, chat, id) {
    const mid = module === 'whatsapp' ? String(id).split('_', 3).join('_') : String(id);
    return this._trKey(module, chat ?? '', mid);
  }

  _isMessageDeleted(module, chat, id) {
    if (id == null) return false;
    const marked = (cid, mid) => this._messageDeletions.has(this._deletionKey(module, cid, mid));
    if (marked(chat, id)) return true;
    if (module === 'telegram') return Number(chat) >= -1e12 && marked('', id);
    if (module !== 'whatsapp') return false;
    const parts = String(id).split('_', 3);
    if (parts.length === 3) return marked(chat, `_${parts[1]}_${parts[2]}`);
    return ['true', 'false', ''].some((direction) => marked(chat, `${direction}_${chat}_${id}`));
  }

  _clearDeletedMessage(m) {
    for (const key of Object.keys(m)) {
      if (!['module', 'chat_id', 'id', 'ts', 'out', 'sender', 'read', 'sort', 'cursor', 'anchor', 'archived'].includes(key)) {
        delete m[key];
      }
    }
    m.deleted = true;
  }

  _onMessageDelete(event) {
    const { module, chat_id: chat, message_id: id } = event;
    const key = this._deletionKey(module, chat, id);
    this._messageDeletions.add(key);
    this._reader.forget((it) => this._isMessageDeleted(it.module, it.chatId, it.msg));
    const deleted = (m) => this._isMessageDeleted(m.module, m.chat_id, m.id);
    for (const path of this._mediaUrls.keys()) {
      if (this._isMessageDeleted(...path.split('/').slice(-3))) this._mediaUrls.delete(path);
    }
    const root = this.shadowRoot;
    const open = this._open;
    if (this._globalSearch) {
      const hits = this._globalSearch.hits.filter((hit) => !this._isMessageDeleted(hit.module, hit.chat_id, hit.message_id));
      if (hits.length !== this._globalSearch.hits.length) {
        this._globalSearch.hits = hits;
        this._renderGlobalSearch();
      }
    }
    if (open && this._isMessageDeleted(open.module, open.id, id)) {
      for (const [mid] of this._messageEdits) {
        if (this._isMessageDeleted(open.module, open.id, mid)) this._messageEdits.delete(mid);
      }
      if (this._menuMsg && deleted(this._menuMsg)) this._closeMsgMenu(true);
      if (this._reply && this._isMessageDeleted(open.module, open.id, this._reply.id)) this._setReply(null);
      for (const m of this._messages) {
        const row = root.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"]`);
        if (deleted(m)) {
          const tr = this._trKey(m.module, m.chat_id, m.id);
          this._trPending.delete(tr);
          delete this._trErrors[tr];
          this._reactionUpdates.delete(String(m.id));
          this._clearDeletedMessage(m);
          if (!row) continue;
          const focused = row.contains(root.activeElement);
          row.querySelectorAll('audio, video').forEach((el) => el.pause());
          this._linkPreviewObserver?.unobserve(row);
          const album = row.closest('.album');
          row.outerHTML = this._msgHtml(m, open.kind === 'group');
          if (album) {
            // Keep the deletion marker in sequence, preserving loaded images.
            const rows = [...album.children];
            album.replaceWith(...rows);
            rows.forEach((item) => this._joinAlbum(item));
          }
          if (focused) root.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"]`)?.focus({ preventScroll: true });
        } else if (m.reply && this._isMessageDeleted(m.module, m.chat_id, m.reply.id)) {
          m.reply = { ...m.reply, deleted: true, text: '' };
          const text = row?.querySelector('.quote span');
          if (text) text.textContent = caT('Nachricht gelöscht');
        }
      }
      if (this._selection && !this._selection.busy) this._syncSelection();
      this._trQueue = this._trQueue.filter((m) => !m.deleted);
      if (this._search?.indexResults) {
        this._search.indexResults = this._search.indexResults.filter((m) => !deleted(m));
        this._updateSearchResults(this._search);
        this._renderResults();
      }
      if (this._gallery?.items.some(deleted)) {
        root.querySelector('.g-stage video')?.pause();
        this._closeViewer();
        this._gallery.items = this._gallery.items.filter((m) => !deleted(m));
        this._renderGallery();
      }
    }
    const archived = [...root.querySelectorAll('.arch-hit')].filter((el) =>
      this._isMessageDeleted(el.dataset.module, el.dataset.id, el.dataset.messageId));
    if (archived.length) {
      archived.forEach((el) => el.remove());
      if (!root.querySelector('.arch-hit')) this._runArchiveSearch();
    }
    for (const c of this._chats) {
      if (this._isMessageDeleted(c.module, c.id, c.last_message_id)) {
        c.last_text = '';
        c.last_deleted = true;
      }
    }
    this._renderList();
  }

  _mergeMessageEdit(m, event) {
    if (m.deleted) return false;
    if (Date.parse(m.edit_updated_at || m.edited_at) > Date.parse(event.edit_updated_at || event.edited_at)) return false;
    m.text = event.text;
    m.edited_at = event.edited_at;
    m.edit_updated_at = event.edit_updated_at;
    if ('link' in event) m.link = event.link;
    if ('links' in event) m.links = event.links;
    if ('edit_allowed' in event && !m.archived) m.edit_allowed = event.edit_allowed;
    return true;
  }

  _applyMessageUpdates(messages, pollRevision = 0) {
    for (const message of messages) {
      const { module, chat_id: chat, id, reply } = message;
      if (message.deleted || this._isMessageDeleted(module, chat, id)) {
        this._messageDeletions.add(this._deletionKey(module, chat, id));
        this._clearDeletedMessage(message);
        continue;
      }
      if (reply && this._isMessageDeleted(module, chat, reply.id)) {
        message.reply = { ...reply, deleted: true, text: '' };
      }
      const event = this._messageEdits.get(String(message.id));
      if (event) this._mergeMessageEdit(message, event);
      const update = this._pollUpdates.get(String(id));
      if (update?.revision > pollRevision) message.poll = update.poll;
    }
  }

  _onMessageEdit(event) {
    const id = String(event.message_id);
    if (this._isMessageDeleted(event.module, event.chat_id, id)) return;
    const chat = this._findChat(event.module, event.chat_id);
    let updated = null;
    if (this._isOpen(event.module, event.chat_id)) {
      const previous = this._messageEdits.get(id);
      if (previous && Date.parse(previous.edit_updated_at || previous.edited_at)
        > Date.parse(event.edit_updated_at || event.edited_at)) return;
      this._messageEdits.delete(id);
      this._messageEdits.set(id, event);
      if (this._messageEdits.size > 200) {
        this._messageEdits.delete(this._messageEdits.keys().next().value);
      }
      const m = this._msgById(id);
      if (m && this._mergeMessageEdit(m, event)) {
        updated = m;
        const row = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(id)}"]`);
        if (row) {
          const body = row.querySelector('.msg-text');
          body.innerHTML = caMsgFormatText(m.text, m.links);
          body.hidden = !m.text;
          delete m.translation;
          this._updateTranslation(m);
          this._linkPreviewObserver?.unobserve(row);
          row.querySelector('.msg-link').outerHTML = this._msgLinkSlot(m);
          this._observeMessageLinks(row);
          row.querySelector('.msg-edit-info').innerHTML = this._editedLabel(m);
          if (this._stick && !this._jumped && !this._menuMsg) this._scrollEnd();
        }
      }
      if (this._search) {
        const search = this._search;
        if (search.indexResults) {
          this._updateSearchResults(search);
          this._renderResults();
        }
        clearTimeout(this._searchRefresh);
        this._searchRefresh = setTimeout(() => {
          if (this._search === search) this._runSearch(search.query, true);
        }, 150);
      }
    }
    if (chat && (String(chat.last_message_id) === id
      || (updated && !this._jumped && updated === this._messages.at(-1)
        && updated.ts === chat.last_ts))) {
      chat.last_text = updated ? this._msgPreview(updated) : event.text;
      this._renderList();
    }
  }

