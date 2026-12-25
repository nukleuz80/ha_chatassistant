  _reactionLabel(m, emoji, count, own) {
    const display = m.module === 'discord' && /^\w*:\d+$/.test(emoji) ? `:${emoji.split(':')[0]}:` : emoji;
    const names = m.reactions?.[emoji] || [];
    const senders = (own ? [caT('Du'), ...names] : names).join(', ');
    const summary = senders ? `${display} ${count} · ${senders}` : `${display} ${count}`;
    return [display, own && this._canReact(m)
      ? `${summary} · ${caT('Deine Reaktion – antippen zum Entfernen')}` : summary];
  }

  _reactionBar(m) {
    const counts = m.reaction_counts || Object.fromEntries(
      Object.entries(m.reactions || {}).map(([emoji, names]) => [emoji, names.length])
    );
    return Object.entries(counts).filter(([, count]) => count > 0).map(([emoji, count]) => {
      const own = (m.own_reactions || []).includes(emoji);
      const removable = own && this._canReact(m);
      const [display, label] = this._reactionLabel(m, emoji, count, own);
      const tag = removable ? 'button' : 'span';
      return `<${tag} class="msg-reaction${own ? ' mine' : ''}" ${removable ? 'type="button" aria-pressed="true"' : 'tabindex="0"'}
        data-reaction="${caEscape(emoji)}" title="${caEscape(label)}" aria-label="${caEscape(label)}">
        ${caEscape(display)} <span class="msg-reaction-count">${count}</span></${tag}>
        <span class="msg-reaction-info" aria-hidden="true">${caEscape(label)}</span>`;
    }).join('');
  }

  _updateReactionBar(m) {
    const bar = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"] .msg-reactions`);
    if (!bar) return;
    const focus = bar.contains(this.shadowRoot.activeElement) ? this.shadowRoot.activeElement.dataset.reaction : null;
    bar.innerHTML = this._reactionBar(m);
    if (focus) {
      (bar.querySelector(`[data-reaction="${CSS.escape(focus)}"]`) || bar.closest('.msg')).focus({ preventScroll: true });
    }
    if (this._stick && !this._jumped && !this._menuMsg) this._scrollEnd();
  }

  _applyReactionUpdates(messages, revision) {
    for (const message of messages) {
      const update = this._reactionUpdates.get(String(message.id));
      if (update?.revision > revision) this._applyReactionEvent(message, update.event);
    }
  }

  _applyReactionEvent(m, event) {
    if (m.deleted) return;
    if (!event.reaction_counts) {
      this._refreshReactions(m);
      return;
    }
    m.reactions = event.reactions;
    m.reaction_counts = event.reaction_counts;
    m.own_reactions = event.own_reactions;
    this._updateReactionBar(m);
    this._updateReactionPicker(m);
  }

  async _pollTelegramReactions() {
    const chat = this._open;
    if (!this._started || this._reactionPollPending || chat?.module !== 'telegram' || !this._visible()) return;
    const box = this.shadowRoot.querySelector('.msgs');
    const bounds = box.getBoundingClientRect();
    if (bounds.height === 0 || bounds.bottom <= 0 || bounds.top >= window.innerHeight) return;
    const messages = [...box.querySelectorAll('.msg[data-id]')].flatMap((el) => {
      const row = el.getBoundingClientRect();
      if (row.bottom <= Math.max(0, bounds.top) || row.top >= Math.min(bounds.bottom, window.innerHeight)) return [];
      const message = this._msgById(el.dataset.id);
      return message?.reaction_counts && !message.out && Number.isInteger(message.id) && this._canReact(message)
        ? [message] : [];
    }).slice(0, 40);
    if (!messages.length) return;
    const revision = this._reactionRevision;
    this._reactionPollPending = true;
    try {
      const updates = await this._hass.callWS({
        type: 'chatassistant/messenger/poll_reactions', module: 'telegram',
        chat_id: String(chat.id), message_ids: messages.map((message) => message.id),
      });
      if (!this._started || this._open !== chat) return;
      for (const message of messages) {
        const update = updates?.[message.id];
        const live = this._reactionUpdates.get(String(message.id));
        if (!update || live?.revision > revision || this._msgById(message.id) !== message) continue;
        if (JSON.stringify([message.reactions, message.reaction_counts, message.own_reactions])
          === JSON.stringify([update.reactions, update.reaction_counts, update.own_reactions])) continue;
        this._applyReactionEvent(message, update);
      }
    } catch (err) {
      // The next poll or Telegram push can refresh the display.
    } finally {
      this._reactionPollPending = false;
    }
  }

  async _refreshReactions(m) {
    if (this._reactionRefreshes.has(m)) {
      this._reactionRefreshes.set(m, true);
      return;
    }
    this._reactionRefreshes.set(m, false);
    try {
      const details = await this._reactionDetails(m);
      if (this._msgById(m.id) === m) this._applyReactionEvent(m, details);
    } catch (err) {
      // The next gateway update or history load can refresh the display.
    } finally {
      const refreshAgain = this._reactionRefreshes.get(m);
      this._reactionRefreshes.delete(m);
      if (refreshAgain && this._msgById(m.id) === m) this._refreshReactions(m);
    }
  }

  _reactionDetails(m, emoji) {
    return this._hass.callWS({
      type: 'chatassistant/messenger/reaction_details', module: m.module,
      chat_id: String(m.chat_id), message_id: String(m.id),
      ...(emoji ? { emoji } : {}),
    });
  }

  async _reactionSenders(chip) {
    const m = this._msgById(chip.closest('.msg').dataset.id);
    if (!m || m.module !== 'discord' || chip.dataset.senders) return;
    const emoji = chip.dataset.reaction;
    chip.dataset.senders = 'loading';
    try {
      const res = await this._reactionDetails(m, emoji);
      if (!chip.isConnected) return;
      m.reactions = { ...m.reactions, [emoji]: res.reactions[emoji] || [] };
      const [, label] = this._reactionLabel(m, emoji, m.reaction_counts[emoji], m.own_reactions.includes(emoji));
      chip.title = label;
      chip.setAttribute('aria-label', label);
      chip.nextElementSibling.textContent = label;
      chip.dataset.senders = 'loaded';
    } catch (err) {
      delete chip.dataset.senders;
    }
  }

  async _setReaction(m, emoji) {
    if (!m || !this._canReact(m)) return;
    const chat = this._open;
    const key = JSON.stringify([chat.module, chat.id, m.id]);
    if (this._reactionWrites.has(key)) return;
    this._reactionWrites.add(key);
    try {
      await this._hass.callWS({
        type: 'chatassistant/messenger/react', module: chat.module, chat_id: String(chat.id),
        message_id: String(m.id), emoji, remove: (m.own_reactions || []).includes(emoji),
      });
    } catch (err) {
      this._toast((err && err.message) || caT('Die Reaktion konnte nicht aktualisiert werden.'));
    } finally {
      this._reactionWrites.delete(key);
    }
  }

