  async _toggleMuteChat(button) {
    const chat = this._open;
    const info = this._chatInfo;
    if (!chat || !this._hass || !info || info.busy) return;
    const options = [
      { value: '8h', label: caT('8 Stunden stummschalten') },
      { value: '1w', label: caT('1 Woche stummschalten') },
      { value: 'always', label: caT('Immer stummschalten') },
    ];
    if (chat.muted || info.data?.muted) options.unshift({ value: 'off', label: caT('Stummschaltung aufheben') });
    info.busy = true;
    try {
      const duration = await caDialog(this.shadowRoot, {
        title: caT('Chat „{0}“ stummschalten', chat.name || chat.id),
        confirmText: caT('Speichern'),
        focusCancel: true,
        options,
      });
      if (!duration || this._chatInfo !== info) return;
      await this._hass.callWS({
        type: 'chatassistant/mutes/set',
        kind: 'chats',
        target: `${chat.module}:${chat.id}`,
        duration,
      });
      chat.ca_muted = duration !== 'off';
      chat.muted = duration !== 'off';
      const listed = this._findChat(chat.module, chat.id);
      if (listed) {
        listed.ca_muted = chat.ca_muted;
        listed.muted = chat.muted;
      }
      if (info.data) info.data.muted = chat.muted;
      this._renderHeader();
      this._renderList();
      this._emitUnread();
    } catch (_err) {
      this._toast(caT('Stummschaltung konnte nicht gespeichert werden.'));
    } finally {
      info.busy = false;
      if (this._chatInfo === info) {
        this._renderChatInfo();
        if (this.shadowRoot.activeElement === null) this._restoreInfoFocus(button);
      }
    }
  }

  updateContactCalls() {
    for (const button of this.shadowRoot.querySelectorAll('.contact-call')) {
      button.hidden = !this.canDialContact?.();
    }
  }

  _contactHtml(contact) {
    const canDial = this.canDialContact?.();
    const numbers = (contact.numbers || []).map((number) => {
      const dial = caPhoneNumber(number);
      return `<li><span>${caEscape(number)}</span>${CA_PHONE_NUMBER_RE.test(dial) ? `
        <button type="button" class="contact-call" data-number="${caEscape(dial)}"
          aria-label="${caEscape(caT('{0} über Festnetz anrufen', number))}"${canDial ? '' : ' hidden'}>
          <ha-icon icon="mdi:phone"></ha-icon>${caT('Anrufen')}
        </button>` : ''}</li>`;
    });
    return `<div class="msg-contact">
      <strong><ha-icon icon="mdi:card-account-phone-outline"></ha-icon>${caEscape(contact.name || caT('Kontakt'))}</strong>
      <ul>${numbers.join('')}</ul>
    </div>`;
  }

  _canVote(m) {
    return !!m.poll && !m.poll.closed && !m.deleted && !m.archived && !String(m.cursor).startsWith('arch:')
      && this._open?.module !== 'discord' && this._richAttachmentSupported('poll');
  }

  _pollSummary(poll) {
    const votes = Math.max(0, Number(poll.total_votes) || 0);
    const count = votes === 1 ? caT('1 Stimme') : caT('{0} Stimmen', votes);
    return poll.closed ? `${count} · ${caT('Umfrage beendet')}` : count;
  }

  _pollOptions(m) {
    const poll = m.poll;
    const id = String(m.id);
    const canVote = this._canVote(m);
    const busy = this._pollWrites.has(id);
    const draft = this._pollDrafts.get(id);
    const total = Number(poll.total_votes) || 0;
    const options = (poll.options || []).map((opt) => {
      const votes = Math.max(0, Number(opt.votes) || 0);
      const ratio = total > 0 ? Math.min(100, 100 * votes / total) : 0;
      const selected = canVote && draft ? draft.has(String(opt.id)) : opt.voted;
      const content = `<span>${caEscape(opt.text)}</span>
        <small>${votes === 1 ? caT('1 Stimme') : caT('{0} Stimmen', votes)}</small>
        <span class="poll-bar" aria-hidden="true"><span style="width:${ratio}%"></span></span>`;
      return canVote ? `<button type="button" class="poll-option" data-option="${caEscape(opt.id)}"
        aria-pressed="${!!selected}" aria-disabled="${busy}">${content}</button>`
        : `<div class="poll-option">${content}</div>`;
    });
    return options.join('') + (canVote && poll.multiple_answers ? `
      <button type="button" class="poll-submit" aria-disabled="${busy || !draft?.size}">${caT('Abstimmen')}</button>` : '');
  }

  _pollHtml(m) {
    return `<div class="msg-poll" role="group" aria-label="${caT('Umfrage')}">
      <strong class="poll-question">${caEscape(m.poll.question || m.text)}</strong>
      <div class="poll-summary" role="status">${caEscape(this._pollSummary(m.poll))}</div>
      <div class="poll-options">${this._pollOptions(m)}</div>
    </div>`;
  }

  _updatePoll(m) {
    const row = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"]`);
    const poll = row?.querySelector('.msg-poll');
    if (!poll) return;
    const options = poll.querySelector('.poll-options');
    const active = this.shadowRoot.activeElement;
    const restoreFocus = options.contains(active);
    poll.querySelector('.poll-question').textContent = m.poll.question || m.text || '';
    const summary = poll.querySelector('.poll-summary');
    const summaryText = this._pollSummary(m.poll);
    if (summary.textContent !== summaryText) summary.textContent = summaryText;
    options.innerHTML = this._pollOptions(m);
    if (restoreFocus) {
      const selector = active.dataset.option === undefined ? '.poll-submit'
        : `[data-option="${CSS.escape(active.dataset.option)}"]`;
      (options.querySelector(selector) || row).focus({ preventScroll: true });
    }
  }

  _pollClick(m, button) {
    if (!m || !this._canVote(m) || button.getAttribute('aria-disabled') === 'true') return;
    const id = String(m.id);
    const option = button.dataset.option;
    if (option === undefined) {
      const choices = this._pollDrafts.get(id);
      if (choices?.size) this._voteInPoll(m, [...choices]);
    } else if (m.poll.multiple_answers) {
      const choices = this._pollDrafts.get(id) || new Set(m.poll.options.filter((opt) => opt.voted).map((opt) => String(opt.id)));
      if (choices.has(option)) choices.delete(option);
      else choices.add(option);
      this._pollDrafts.set(id, choices);
      this._updatePoll(m);
    } else if (button.getAttribute('aria-pressed') !== 'true') {
      this._voteInPoll(m, [option]);
    }
  }

  async _voteInPoll(m, optionIds) {
    const chat = this._open;
    const id = String(m.id);
    if (this._pollWrites.has(id)) return;
    const request = {};
    this._pollWrites.set(id, request);
    const revision = this._pollRevision;
    this._updatePoll(m);
    try {
      await this._hass.callWS({
        type: 'chatassistant/messenger/poll_vote', module: chat.module, chat_id: String(chat.id),
        message_id: id, option_ids: optionIds,
      });
      if (this._open !== chat) return;
      this._pollDrafts.delete(id);
      const current = this._msgById(id);
      if (current?.poll && !(this._pollUpdates.get(id)?.revision > revision)) {
        current.poll = { ...current.poll, options: current.poll.options.map((opt) => ({
          ...opt, voted: optionIds.includes(String(opt.id)),
        })) };
      }
    } catch (err) {
      if (this._open === chat) this._toast(caT('Abstimmen fehlgeschlagen: {0}', err?.message || ''));
    } finally {
      if (this._pollWrites.get(id) === request) {
        this._pollWrites.delete(id);
        const current = this._msgById(id);
        if (current?.poll) this._updatePoll(current);
      }
    }
  }

