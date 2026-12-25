  _restoreInfoFocus(button) {
    const pane = this.shadowRoot.querySelector('.gallery');
    const replacement = Array.from(pane.querySelectorAll('.g-info button')).find((candidate) =>
      candidate.dataset.g === button.dataset.g && candidate.dataset.member === button.dataset.member);
    (replacement || pane.querySelector('.g-tab[aria-selected="true"]'))?.focus({ preventScroll: true });
  }

  async _chooseGroupMember(info, dialog) {
    const { chat, data } = info;
    const members = new Set((data.members || []).map(({ id }) => String(id)));
    // For these modules a direct chat ID identifies the contact. Matrix uses room IDs.
    const contacts = ['telegram', 'whatsapp'].includes(chat.module) ? this._directChats(chat.module)
      .filter(({ id }) => !members.has(String(id)))
      .map(({ id, name }) => ({ label: name || String(id), detail: String(id) })) : [];
    if (contacts.length) {
      const selected = await caDialog(this.shadowRoot, {
        ...dialog,
        choices: {
          items: [...contacts, { label: caT('Mitglieds-ID eingeben'), detail: '' }],
          search: caT('Kontakte suchen'), label: caT('Verfügbare Kontakte'), empty: caT('Keine passenden Kontakte'),
        },
      });
      if (selected === null || this._chatInfo !== info || !this._canManageChat(info)) return null;
      if (selected < contacts.length) return contacts[selected].detail;
    }
    return caDialog(this.shadowRoot, {
      ...dialog, input: { label: caT('Mitglieds-ID'), maxLength: 200, required: true },
    });
  }

  async _manageGroup(button) {
    const info = this._chatInfo;
    if (!info || info.busy || !info.data) return;
    const { chat, data } = info;
    const action = button.dataset.g;
    const member = data.members?.find(({ id }) => String(id) === button.dataset.member);
    const allowed = () => (action === 'member-tag' ? this._canTagMember(info, member) : this._canManageChat(info));
    if (!allowed()) return;
    const title = button.textContent.trim();
    let command;
    let payload;
    let dialog = { title, confirmText: title };
    if (action === 'group-name' || action === 'group-description') {
      const field = action === 'group-name' ? 'name' : 'description';
      command = 'group_update';
      dialog = { title, confirmText: caT('Speichern'), input: field === 'name'
        ? { label: caT('Name'), maxLength: 120, value: data.name, required: true }
        : { label: caT('Beschreibung'), maxLength: 1000, value: data.description, multiline: true, allowEmpty: true } };
      payload = (value) => ({ [field]: value });
    } else if (action === 'member-add') {
      command = 'group_members';
      payload = (value) => ({ action: 'add', member_ids: [value] });
    } else if (action === 'group-leave') {
      command = 'group_leave';
      dialog = { ...dialog, message: caT('Möchtest du „{0}“ verlassen?', data.name || chat.name), danger: true, focusCancel: true };
      payload = () => ({});
    } else if (member?.id && action === 'member-remove') {
      command = 'group_members';
      dialog = { ...dialog, message: caT('Möchtest du „{0}“ entfernen?', member.name || member.id), danger: true, focusCancel: true };
      payload = () => ({ action: 'remove', member_ids: [String(member.id)] });
    } else if (action === 'member-tag' && this._canTagMember(info, member)) {
      command = 'group_member_tag';
      dialog = { title, confirmText: caT('Speichern'), message: member.name || member.id,
        input: { label: caT('Mitglieds-Tag'), value: member.tag, maxLength: 32,
          placeholder: caT('Zum Entfernen leer lassen'), allowEmpty: true } };
      payload = (tag) => ({ member_id: String(member.id), tag });
    } else if (member?.id && action === 'member-admin') {
      command = 'group_admin';
      dialog = { ...dialog, message: member.name || member.id, focusCancel: true };
      payload = () => ({ member_id: String(member.id), admin: !member.admin });
    } else return;

    info.busy = true;
    try {
      const result = await (action === 'member-add' ? this._chooseGroupMember(info, dialog) : caDialog(this.shadowRoot, dialog));
      if (result === null || result === false || this._chatInfo !== info) return;
      await (info.refreshTimer ? this._loadChatInfo() : info.request);
      if (this._chatInfo !== info || !allowed()) return;
      if (member) {
        const current = info.data.members?.find(({ id }) => String(id) === String(member.id));
        if (action === 'member-tag' && (!this._canTagMember(info, current) || current.tag !== member.tag)) return;
        if (!current || (action === 'member-admin' && Boolean(current.admin) !== Boolean(member.admin))) return;
      }
      const fields = payload(result);
      if (action === 'member-add' && info.data.members?.some(({ id }) => String(id) === result)) {
        this._toast(caT('Dieser Kontakt ist bereits Mitglied der Gruppe.'));
        return;
      }
      this._renderChatInfo();
      const response = await this._hass.callWS({
        type: `chatassistant/messenger/${command}`, module: chat.module, chat_id: String(chat.id), ...fields,
      });
      if (command === 'group_leave') {
        // Leaving removes this chat even if global translation is currently off.
        this._chatAutoRequest(chat, true).catch(() => {
          this._toast(caT('Automatische Übersetzung konnte nicht aktualisiert werden.'));
        });
        this._chats = this._chats.filter((row) => row.module !== chat.module || String(row.id) !== String(chat.id));
        if (this._isOpen(chat.module, chat.id)) {
          this._closeChat();
          this.shadowRoot.querySelector('.chat-filter-input').focus();
        } else this._renderList();
        this._emitUnread();
      } else {
        if (response?.updated?.name) this._updateGroupName(chat, response.updated.name);
        if (command === 'group_members') this._participantsCache.delete(this._chatKey(chat.module, chat.id));
        if (this._chatInfo === info) await this._loadChatInfo();
      }
    } catch (err) {
      if (this._chatInfo === info) {
        const detail = err?.code === 'unauthorized' ? caT('Adminrechte erforderlich')
          : err?.code === 'timeout' ? caT('Der Messenger hat nicht geantwortet.')
          : err?.message;
        this._toast(detail ? caT('Die Gruppe konnte nicht geändert werden. {0}', detail)
          : caT('Die Gruppe konnte nicht geändert werden.'));
        await this._loadChatInfo();
      }
    } finally {
      info.busy = false;
      if (this._chatInfo === info) {
        this._renderChatInfo();
        if (this.shadowRoot.activeElement === null) this._restoreInfoFocus(button);
      }
    }
  }

