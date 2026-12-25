  _messageText(m) {
    if (!m) return '';
    const transcript = typeof m.transcript === 'string' ? m.transcript : '';
    const file = (m.file && m.file.name) || '';
    return String(m.text || transcript || file || '').trim();
  }

  _messageCopyText(m) {
    // Preserve whitespace and prefer even a collapsed voice transcript.
    const transcript = typeof m.transcript === 'string' ? m.transcript : '';
    if (m.media === 'voice' && transcript.trim()) return transcript;
    if (m.text?.trim()) return m.text;
    if (transcript.trim()) return transcript;
    return caMsgLinksOf(m).join('\n') || m.file?.name || '';
  }

  _canStar(m) {
    return !!m && !m.deleted && m.id != null && String(m.id) !== '';
  }

  _canSelectMessage(m) {
    return this._hass?.user?.is_admin && this._canStar(m) && !m.group_event
      && (this._canDelete(m) || this._canForward(m));
  }

  _toggleSelection(m) {
    if (!this._canSelectMessage(m) || this._selection?.busy) return;
    if (!this._selection) {
      this._closeSearch();
      this._selection = { ids: new Set(), busy: false };
    }
    const selection = this._selection;
    const id = String(m.id);
    if (!selection.ids.delete(id)) {
      if (selection.ids.size >= 50) {
        this._toast(caT('Du kannst höchstens 50 Nachrichten auswählen.'));
        return;
      }
      selection.ids.add(id);
    }
    this._syncSelection();
  }

  _syncSelection() {
    const bar = this.shadowRoot.querySelector('.selection-bar');
    const selection = this._selection;
    if (!selection && bar.hidden) return;
    const selectable = new Map();
    if (selection) {
      for (const m of this._messages) {
        if (this._canSelectMessage(m)) selectable.set(String(m.id), m);
      }
    }
    const messages = selection ? [...selection.ids].map((id) => selectable.get(id)).filter(Boolean) : [];
    if (!messages.length) this._selection = null;
    bar.hidden = !this._selection;
    if (this._selection) {
      selection.ids = new Set(messages.map((m) => String(m.id)));
      bar.querySelector('[role="status"]').textContent = caT('{0} ausgewählt', messages.length);
      bar.querySelector('[data-batch="delete"]').disabled = selection.busy || !messages.every((m) => this._canDelete(m));
      bar.querySelector('[data-batch="forward"]').disabled = selection.busy || !messages.every((m) => this._canForward(m));
      bar.querySelector('[data-batch="cancel"]').disabled = selection.busy;
    }
    for (const row of this.shadowRoot.querySelectorAll('.msgs .msg[data-id]')) {
      if (this._selection && selectable.has(row.dataset.id)) {
        row.setAttribute('role', 'checkbox');
        row.setAttribute('aria-checked', String(selection.ids.has(row.dataset.id)));
        row.removeAttribute('aria-haspopup');
        row.setAttribute('aria-keyshortcuts', 'Space Enter');
      } else if (row.hasAttribute('aria-checked')) {
        row.removeAttribute('role');
        row.removeAttribute('aria-checked');
        row.setAttribute('aria-haspopup', 'menu');
        row.setAttribute('aria-keyshortcuts', 'Shift+F10');
      }
    }
  }

  async _batchAction(action) {
    const selection = this._selection;
    if (!selection || selection.busy) return;
    const chat = this._open;
    // Send in conversation order, independent of the order of the taps.
    const ids = [...new Set(this._messages.map((m) => String(m.id)).filter((id) => selection.ids.has(id)))];
    const deleting = action === 'delete';
    const allowed = () => this._selection === selection && this._open === chat && ids.length
      && ids.every((id) => {
        const m = this._msgById(id);
        return this._canSelectMessage(m) && (deleting ? this._canDelete(m) : this._canForward(m));
      });
    selection.busy = true;
    try {
      if (action === 'cancel') {
        this._selection = null;
        return;
      }
      if (!allowed()) {
        if (deleting) this._toast(caT('Diese Nachricht kann nicht mehr für alle gelöscht werden.'));
        return;
      }
      const choice = deleting ? await caDialog(this.shadowRoot, {
        title: caT('Ausgewählte Nachrichten für alle löschen? ({0})', ids.length),
        confirmText: caT('Für alle löschen'), danger: true, focusCancel: true,
      }) : await this._chooseForwardTarget(ids.map((id) => this._msgById(id)));
      if (!choice) return;
      if (!allowed()) {
        if (this._open === chat) this._toast(caT('Die Auswahl hat sich geändert. Bitte prüfe sie erneut.'));
        return;
      }
      this._syncSelection();
      const { results } = await this._hass.callWS({
        type: deleting ? 'chatassistant/messenger/delete_many' : 'chatassistant/messenger/forward_many',
        module: chat.module, chat_id: String(chat.id), message_ids: ids,
        ...(deleting ? {} : { target_module: choice.target.module, target_chat_id: String(choice.target.id) }),
      });
      const done = new Set(results.filter((item) => item.ok).map((item) => String(item.id)));
      for (const id of ids) {
        if (!done.has(id)) continue;
        selection.ids.delete(id);
        if (deleting) this._onMessageDelete({ module: chat.module, chat_id: String(chat.id), message_id: id });
      }
      if (this._open === chat) {
        this._toast(deleting ? caT('{0} von {1} gelöscht.', done.size, ids.length)
          : caT('{0} von {1} weitergeleitet.', done.size, ids.length), done.size === ids.length);
      }
    } catch {
      if (this._open === chat) this._toast(caT('Aktion fehlgeschlagen. Prüfe den Chat vor einem erneuten Versuch.'));
    } finally {
      selection.busy = false;
      if (this._open === chat && (!this._selection || this._selection === selection)) {
        this._syncSelection();
        const id = this._selection?.ids.values().next().value ?? ids[0];
        this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
      }
    }
  }

  _openMsgMenu(el, trigger = el) {
    const m = this._msgById(el.dataset.id);
    if (!m || m.deleted) return;
    const canRead = !m.out && !!caReadDescribe(m, 0);
    const canCopy = !!this._messageCopyText(m);
    const canReact = this._canReact(m);
    const canEdit = this._canEdit(m);
    const canDelete = this._canDelete(m);
    const canForward = this._canForward(m);
    const canStar = this._canStar(m);
    const canReply = this._open.kind !== 'channel';
    const transcript = el.querySelector('.tr-slot') && this._transcriptAction(m);
    const translate = this._translationAction(m);
    const arrival = m.media === 'voice' && this._hass?.user?.is_admin
      && this.getRootNode().host?._xploraTabAvailable?.();
    this._menuTrigger = trigger;
    el.querySelector('.msg-actions')?.setAttribute('aria-expanded', 'true');
    this._menuMsg = m;
    const menu = this.shadowRoot.querySelector('.msg-menu');
    menu.innerHTML = `<div class="msg-menu-box" role="menu" aria-label="${caT('Nachrichtenmenü')}">
      ${canReact ? `<div class="msg-reaction-picker" role="group" aria-label="${caT('Reaktion wählen')}">${CA_REACTIONS.map((emoji) => {
        const own = (m.own_reactions || []).includes(emoji);
        const label = own ? caT('Reaktion {0} entfernen', emoji) : caT('Mit {0} reagieren', emoji);
        return `<button type="button" tabindex="-1" role="menuitemcheckbox" aria-checked="${own}" aria-label="${caEscape(label)}" data-choose-reaction="${emoji}">${emoji}</button>`;
      }).join('')}</div>` : ''}
      ${canRead ? `<button type="button" tabindex="-1" role="menuitem" data-act="read"><ha-icon icon="mdi:volume-high"></ha-icon>${caT('Vorlesen')}</button>` : ''}
      ${canEdit ? `<button type="button" tabindex="-1" role="menuitem" data-act="edit"><ha-icon icon="mdi:pencil-outline"></ha-icon>${caT('Bearbeiten')}</button>` : ''}
      ${canReply ? `<button type="button" tabindex="-1" role="menuitem" data-act="reply"><ha-icon icon="mdi:reply"></ha-icon>${caT('Antworten')}</button>` : ''}
      ${transcript ? `<button type="button" tabindex="-1" role="menuitem" data-act="transcript"><ha-icon icon="mdi:text-box-outline"></ha-icon>${transcript}</button>` : ''}
      ${translate ? `<button type="button" tabindex="-1" role="menuitem" data-act="translate"><ha-icon icon="mdi:translate"></ha-icon>${translate} ${caExperimentalBadge()}</button>` : ''}
      ${arrival ? `<button type="button" tabindex="-1" role="menuitem" data-act="arrival"><ha-icon icon="mdi:map-marker-outline"></ha-icon>${caT('Für Ankunft übernehmen')}</button>` : ''}
      ${canForward ? `<button type="button" tabindex="-1" role="menuitem" data-act="forward"><ha-icon icon="mdi:share-outline"></ha-icon>${caT('Weiterleiten')}</button>` : ''}
      ${canStar ? `<button type="button" tabindex="-1" role="menuitem" data-act="star"><ha-icon icon="${m.starred ? 'mdi:star-off-outline' : 'mdi:star-outline'}"></ha-icon>${m.starred ? caT('Markierung entfernen') : caT('Markieren')}</button>` : ''}
      ${this._canSelectMessage(m) ? `<button type="button" tabindex="-1" role="menuitem" data-act="select"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon>${caT('Nachrichten auswählen')}</button>` : ''}
      ${canCopy ? `<button type="button" tabindex="-1" role="menuitem" data-act="copy"><ha-icon icon="mdi:content-copy"></ha-icon>${caT('Kopieren')}</button>` : ''}
      ${canDelete ? `<button type="button" tabindex="-1" role="menuitem" data-act="delete"><ha-icon icon="mdi:delete-outline"></ha-icon>${caT('Für alle löschen')}</button>` : ''}
    </div>`;
    menu.hidden = false;
    const box = menu.querySelector('.msg-menu-box');
    const host = menu.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    const h = box.offsetHeight || 104;
    const below = r.bottom - host.top + 6;
    const above = r.top - host.top - 6;
    const spaceBelow = host.height - below;
    const top = h + 8 > spaceBelow && above > spaceBelow ? above - h : below;
    box.style.top = `${Math.min(Math.max(8, top), Math.max(8, host.height - h - 8))}px`;
    box.style[m.out ? 'right' : 'left'] = '12px';
    el.classList.add('pressing');
    if (!el.hasAttribute('tabindex')) el.tabIndex = -1;
    this._menuEl = el;
    box.querySelector('button').focus({ preventScroll: true });
  }

  _closeMsgMenu(restoreFocus = false) {
    const menu = this.shadowRoot && this.shadowRoot.querySelector('.msg-menu');
    if (menu) menu.hidden = true;
    if (this._menuEl) this._menuEl.classList.remove('pressing');
    this._menuEl?.querySelector('.msg-actions')?.setAttribute('aria-expanded', 'false');
    if (restoreFocus) this._menuTrigger?.focus({ preventScroll: true });
    this._menuTrigger = null;
    this._menuEl = null;
    this._menuMsg = null;
  }

  _updateReactionPicker(m) {
    if (m !== this._menuMsg) return;
    for (const button of this.shadowRoot.querySelectorAll('.msg-menu [data-choose-reaction]')) {
      const emoji = button.dataset.chooseReaction;
      const own = (m.own_reactions || []).includes(emoji);
      button.setAttribute('aria-checked', String(own));
      button.setAttribute('aria-label', own ? caT('Reaktion {0} entfernen', emoji) : caT('Mit {0} reagieren', emoji));
    }
  }

  _onMsgMenuKey(ev) {
    if (ev.key === 'Tab' || ev.key === 'Escape') {
      this._closeMsgMenu(true);
      if (ev.key === 'Escape') {
        ev.preventDefault();
        ev.stopPropagation();
      }
      return;
    }
    const buttons = [...ev.currentTarget.querySelectorAll('button')];
    const index = buttons.indexOf(ev.target);
    const last = buttons.length - 1;
    let target;
    switch (ev.key) {
      case 'ArrowDown':
      case 'ArrowRight':
        target = index === last ? 0 : index + 1;
        break;
      case 'ArrowUp':
      case 'ArrowLeft':
        target = index <= 0 ? last : index - 1;
        break;
      case 'Home':
        target = 0;
        break;
      case 'End':
        target = last;
        break;
      default:
        return;
    }
    ev.preventDefault();
    buttons[target]?.focus();
  }

  async _msgMenuAction(act) {
    const m = this._menuMsg;
    const row = this._menuEl;
    this._closeMsgMenu(true);
    if (!m || m.deleted) return;
    if (act === 'reply') this._setReply(m);
    else if (act === 'arrival') await this._copyArrival(m, row);
    else if (act === 'transcript') {
      if (typeof m.transcript !== 'string') await this._transcribe(m);
      else {
        if (!this._hiddenTranscripts.delete(m)) this._hiddenTranscripts.add(m);
        this._updateTranscript(m);
      }
    } else if (act === 'translate') {
      if (!this._translationShown(m)) await this._translate(m);
      else {
        if (!this._tlHidden.delete(m)) this._tlHidden.add(m);
        this._updateTranslation(m);
      }
    } else if (act === 'select') {
      this._toggleSelection(m);
      row.focus({ preventScroll: true });
    } else if (act === 'read') this._readMessage(m);
    else if (act === 'star') await this._toggleStarMessage(m);
    else if (act === 'edit') await this._editMessage(m);
    else if (act === 'forward') await this._forwardMessage(m);
    else if (act === 'delete') await this._deleteMessage(m);
    else if (act === 'copy') {
      const ok = await caCopyText(this._messageCopyText(m));
      this._toast(ok ? caT('Kopiert') : caT('Kopieren ging nicht.'), ok);
    }
  }

  async _toggleStarMessage(m) {
    const chat = this._open;
    if (!chat || !this._hass || !this._canStar(m)) return;
    const wasStarred = !!m.starred;
    try {
      if (wasStarred) {
        await this._hass.callWS({
          type: 'chatassistant/messenger/unstar',
          module: chat.module,
          chat_id: String(chat.id),
          message_id: String(m.id),
        });
        m.starred = false;
      } else {
        await this._hass.callWS({
          type: 'chatassistant/messenger/star',
          module: chat.module,
          chat_id: String(chat.id),
          message_id: String(m.id),
          ts: m.ts || undefined,
          text: this._messageText(m),
          sender: m.sender || '',
          media: m.media || undefined,
          chat_name: chat.name || '',
        });
        m.starred = true;
      }
      const box = this._open === chat && this.shadowRoot?.querySelector('.msgs');
      const row = box && Array.from(box.querySelectorAll('.msg[data-id]')).find((x) => x.dataset.id === String(m.id));
      if (row) {
        this._linkPreviewObserver?.unobserve(row);
        row.insertAdjacentHTML('beforebegin', this._msgHtml(m, chat.kind === 'group'));
        if (m.kind || m.album_id || m.media === 'sticker') this._loadMessageMedia(row.previousElementSibling);
        this._observeMessageLinks(row.previousElementSibling);
        row.remove();
      }
      this._starredList.loaded = false;
      if (this._chatFilter === 'starred') this._loadStarredList(true);
      this._toast(m.starred ? caT('Nachricht markiert.') : caT('Markierung entfernt.'), true);
    } catch (err) {
      this._toast(caT('Markieren fehlgeschlagen: {0}', err?.message || err));
    }
  }

  async _chooseForwardTarget(messages) {
    const chat = this._open;
    const modules = new Map(this._modules.filter(({ status }) => status === 'connected')
      .map((module) => [module.key, module]));
    const native = modules.get(chat.module).capabilities?.includes('forward');
    const targets = this._chats.filter((target) => {
      const module = modules.get(target.module);
      if (!module || String(target.id).startsWith('import_')) return false;
      if (native && target.module === chat.module) return true;
      return messages.every((m) => m.media ? module.capabilities?.includes('media_send') : !!m.text);
    }).map((target) => {
      const mode = native && target.module === chat.module ? 'native' : 'copy';
      return {
        target, mode,
        label: `${target.name || caT('Unbekannt')} · ${modules.get(target.module).name}`,
        detail: mode === 'native' ? caT('Wird nativ weitergeleitet.') : caT('Wird als neue Nachricht gesendet.'),
      };
    });
    const selected = await caDialog(this.shadowRoot, {
      title: caT('Weiterleiten an'),
      confirmText: caT('Weiterleiten'),
      choices: {
        label: caT('Zielchat'),
        search: caT('Chats suchen'),
        empty: caT('Keine passenden Zielchats.'),
        items: targets,
      },
    });
    return targets[selected];
  }

  async _forwardMessage(m) {
    if (!this._canForward(m) || this._forwardingMessage) return;
    const chat = this._open;
    const row = this.shadowRoot.activeElement;
    this._forwardingMessage = true;
    try {
      const choice = await this._chooseForwardTarget([m]);
      if (!choice || this._open !== chat || !this._canForward(m)) return;
      const { target, mode } = choice;
      await this._hass.callWS({
        type: 'chatassistant/messenger/forward', module: chat.module, chat_id: String(chat.id),
        message_id: String(m.id), target_module: target.module, target_chat_id: String(target.id), mode,
      });
      this._toast(caT('Nachricht weitergeleitet.'), true);
    } catch (err) {
      this._toast(err?.message || caT('Die Nachricht konnte nicht weitergeleitet werden.'));
    } finally {
      this._forwardingMessage = false;
      if (this._open === chat) {
        const message = row?.isConnected ? row
          : this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"]`);
        message?.focus({ preventScroll: true });
      }
    }
  }

  async _deleteMessage(m) {
    if (!this._canDelete(m) || this._deletingMessage) return;
    const chat = this._open;
    const target = this.shadowRoot.activeElement;
    this._deletingMessage = true;
    try {
      const confirmed = await caDialog(this.shadowRoot, {
        title: caT('Nachricht für alle löschen?'),
        confirmText: caT('Für alle löschen'),
        danger: true,
        focusCancel: true,
      });
      if (!confirmed || this._open !== chat || m.deleted) return;
      if (!this._canDelete(m)) {
        this._toast(caT('Diese Nachricht kann nicht mehr für alle gelöscht werden.'));
        return;
      }
      await this._hass.callWS({
        type: 'chatassistant/messenger/delete_for_all', module: chat.module,
        chat_id: String(chat.id), message_id: String(m.id),
      });
      this._onMessageDelete({ module: chat.module, chat_id: String(chat.id), message_id: m.id });
    } catch (err) {
      this._toast(err?.message || caT('Die Nachricht konnte nicht für alle gelöscht werden.'));
    } finally {
      this._deletingMessage = false;
      if (this._open === chat) {
        const row = target?.isConnected ? target
          : this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"]`);
        row?.focus({ preventScroll: true });
      }
    }
  }

  async _editMessage(m) {
    if (!this._canEdit(m) || this._editingMessage) return;
    const chat = this._open;
    const target = this.shadowRoot.activeElement;
    this._editingMessage = true;
    let value = m.text;
    let message = '';
    try {
      while (this._open === chat && this._canEdit(m)) {
        const text = await caDialog(this.shadowRoot, {
          title: caT('Nachricht bearbeiten'), message, confirmText: caT('Speichern'),
          input: { multiline: true, label: caT('Nachricht'), value, maxLength: CA_MSG_TEXT_MAX },
        });
        if (text == null || text === m.text || this._open !== chat) return;
        if (!this._canEdit(m)) {
          this._toast(caT('Diese Nachricht kann nicht mehr bearbeitet werden.'));
          return;
        }
        try {
          await this._hass.callWS({
            type: 'chatassistant/messenger/edit', module: chat.module, chat_id: String(chat.id),
            message_id: String(m.id), text,
          });
          return;
        } catch (err) {
          message = err?.message || caT('Die Nachricht konnte nicht bearbeitet werden.');
          value = text;
        }
      }
    } finally {
      this._editingMessage = false;
      if (target?.isConnected && this._open === chat) target.focus({ preventScroll: true });
    }
  }

