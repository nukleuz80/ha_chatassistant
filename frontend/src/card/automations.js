  _automationRelativeTime(value) {
    if (!value) return caT('noch nicht ausgelöst');
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return caT('Zeitpunkt unbekannt');
    return caFmt({ dateStyle: 'short', timeStyle: 'short' }).format(date);
  }

  _automationMatchLabel(value) {
    return {
      label: caT('Label'),
      category: caT('Kategorie'),
      related: 'HA-Beziehung',
      event: caT('Event'),
      service: caT('Dienst'),
      entity: caT('Entität'),
    }[value] || value;
  }

  _automationsTabHtml() {
    const loading = Boolean(this._automationsLoading);
    const list = Array.isArray(this._automations) ? this._automations : [];
    const starters = (this._automationStarters || []).filter((starter) =>
      starter.group !== 'xplora' || this._hass.services?.xplora_watch?.refresh_notifications,
    );
    const groups = list.reduce((out, item) => {
      const key = CA_AUTOMATION_GROUPS[item.group] ? item.group : 'other';
      if (!out[key]) out[key] = [];
      out[key].push(item);
      return out;
    }, {});
    const rows = Object.entries(CA_AUTOMATION_GROUPS).map(([key, meta]) => {
      const items = groups[key] || [];
      if (!items.length) return '';
      return `<div class="ca-automation-group">
        <div class="ca-automation-heading"><ha-icon icon="${meta.icon}"></ha-icon>${caEscape(meta.label)} · ${items.length}</div>
        <div class="ca-list">${items.map((item) => {
          const name = caEscape(item.name || item.entity_id);
          const id = caEscape(item.id || '');
          const edit = item.editable ? `<a class="edit" href="/config/automation/edit/${encodeURIComponent(item.id)}" target="_top">${caT('Bearbeiten')}</a>` : '';
          const badges = (item.matched_by || []).map((source) => `<span class="ca-automation-badge">${caEscape(this._automationMatchLabel(source))}</span>`).join('');
          return `<div class="ca-row ca-automation-row">
            <span class="ca-automation-state ${item.enabled ? 'on' : ''}" title="${item.enabled ? caT('Aktiv') : caT('Inaktiv')}"></span>
            <div class="ca-row-main">
              <div class="ca-row-name">${name}</div>
              <div class="ca-row-sub">${caEscape(this._automationRelativeTime(item.last_triggered))}</div>
              <div class="ca-automation-badges">${item.marked ? `<span class="ca-automation-badge">ChatAssistant</span>` : ''}${item.enabled ? '' : `<span class="ca-automation-badge off">${caT('Inaktiv')}</span>`}${badges}</div>
            </div>
            <div class="ca-automation-actions">
              ${edit}
              <button type="button" class="ghost" data-auto-toggle="${caEscape(item.entity_id)}" data-auto-enabled="${item.enabled ? '1' : '0'}">${item.enabled ? caT('Deaktivieren') : caT('Aktivieren')}</button>
              <button type="button" class="ghost" data-auto-mark="${caEscape(item.entity_id)}" data-auto-marked="${item.marked ? '1' : '0'}">${item.marked ? caT('Markierung entfernen') : caT('Markieren')}</button>
              ${item.editable ? `<button type="button" class="danger" data-auto-delete="${id}" data-auto-name="${name}">${caT('Löschen')}</button>` : ''}
            </div>
          </div>`;
        }).join('')}</div>
      </div>`;
    }).join('');
    const listBlock = list.length ? rows : `<div class="ca-empty"><ha-icon icon="${loading ? 'mdi:progress-clock' : 'mdi:robot-off-outline'}"></ha-icon><strong>${loading ? caT('Automationen werden geprüft …') : caT('Noch keine ChatAssistant-Automationen erkannt')}</strong><small>${caT('Bestehende Regeln werden über Label, Kategorie, HA-Beziehungen und exakte ChatAssistant-Trigger/Dienste gefunden.')}</small></div>`;
    const starterBlock = starters.map((starter) => `<button type="button" class="ca-automation-starter" data-auto-starter="${caEscape(starter.id)}" ${this._automationCreating ? 'disabled' : ''}>
      <ha-icon icon="${caEscape(starter.icon || 'mdi:robot-outline')}"></ha-icon>
      <strong>${caEscape(caT(starter.name))}</strong>
      <small>${caEscape(caT(starter.description))}</small>
    </button>`).join('');
    const allHref = `/config/automation/dashboard${this._automationLabelId ? `?historyBack=1&label=${encodeURIComponent(this._automationLabelId)}` : ''}`;
    return `
      <div class="ca-section-title"><span>${caT('ChatAssistant-Automationen')}</span><button class="ca-link" id="btnAutomationRefresh"><ha-icon class="ca-i" icon="mdi:refresh"></ha-icon> ${caT('Aktualisieren')}</button></div>
      <div class="ca-note"><ha-icon icon="mdi:shield-account-outline"></ha-icon><span>${caT('Nur für Administratoren. ChatAssistant führt keine Regeln selbst aus und verändert keine bestehenden Automationen automatisch.')}</span></div>
      ${this._automationsError ? `<div class="ca-note warn"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><span>${caEscape(this._automationsError)}</span></div>` : ''}
      ${listBlock}
      <div class="ca-section-title"><span>${caT('Neue Automation starten')}</span><span>${starters.length}</span></div>
      <div class="ca-note"><ha-icon icon="mdi:open-in-new"></ha-icon><span>${caT('Der sichere Trigger wird vorbereitet; Bedingungen und Aktionen ergänzt du anschließend im nativen Home-Assistant-Editor.')}</span></div>
      ${this._automationDoorbellProfiles && this._automationDoorbellProfiles.length ? `<label class="dsp-row"><span class="dsp-label">${caT('Türklingelprofil für neue Klingel-Automation')}</span><select id="autoDoorbellProfile" class="form-input"><option value="">${caT('Alle Profile')}</option>${this._automationDoorbellProfiles.map((profile) => `<option value="${caEscape(profile.id)}">${caEscape(profile.name)}</option>`).join('')}</select></label>` : ''}
      <div class="ca-automation-starters">${starterBlock || `<div class="ca-empty"><small>${caT('Starternachrichten werden geladen …')}</small></div>`}</div>
      <div class="ca-automation-foot">
        <small class="ca-subtext">${caT('Neu erstellte Automationen erhalten Label und Kategorie „ChatAssistant“.')}</small>
        <a href="${caEscape(allHref)}" target="_top">${caT('Alle ChatAssistant-Automationen in HA')}</a>
      </div>`;
  }

  async _loadAutomations(force = false) {
    if (!this._hass || !this._hass.user || !this._hass.user.is_admin || (this._automationLoading && !force)) return;
    this._automationLoading = true;
    this._automationsError = '';
    if (this._currentTab === 'automations') this._updateView();
    try {
      const result = await this._hass.callWS({ type: 'chatassistant/automations/list' });
      this._automations = result.automations || [];
      this._automationStarters = result.starters || [];
      this._automationDoorbellProfiles = result.doorbell_profiles || [];
      this._automationLabelId = result.label_id || '';
    } catch (err) {
      if (err && (err.code === 'unknown_command' || /unknown command/i.test(String(err.message || '')))) {
        await this._loadAutomationsFallback();
      } else {
        this._automations = [];
        this._automationStarters = CA_AUTOMATION_STARTERS;
        this._automationsError = err && err.message ? caT('Automationen konnten nicht geladen werden: {0}', err.message) : caT('Automationen konnten nicht geladen werden.');
      }
    } finally {
      this._automationLoading = false;
      if (!this._call && this._currentTab === 'automations') this._updateView();
    }
  }

  async _loadAutomationsFallback() {
    const events = new Set(['chatassistant_ai_summary_ready', 'chatassistant_call_event', 'chatassistant_door_unlock_requested', 'chatassistant_doorbell_event', 'chatassistant_phone_event', 'xplora_watch_sos', 'xplora_watch_call', 'xplora_watch_low_power', 'xplora_watch_power']);
    const services = new Set(['chatassistant.call', 'chatassistant.generate_summary', 'chatassistant.send_broadcast_message', 'chatassistant.set_dnd', 'chatassistant.set_presence', 'chatassistant.set_quiet', 'chatassistant.transcribe']);
    const registry = this._hass.entities || {};
    const devices = this._hass.devices || {};
    const states = this._hass.states || {};
    const chatEntities = new Set(Object.entries(registry).filter(([, entry]) => entry && entry.platform === 'chatassistant').map(([entityId]) => entityId));
    const deviceIds = new Set();
    const configEntryIds = new Set();
    Object.entries(registry).forEach(([entityId, entry]) => {
      if (!entry || !chatEntities.has(entityId)) return;
      if (entry.device_id) deviceIds.add(entry.device_id);
    });
    Object.entries(devices).forEach(([deviceId, device]) => {
      if (!device) return;
      const chatDevice = deviceIds.has(deviceId) || (device.identifiers || []).some((identifier) => Array.isArray(identifier) && identifier[0] === 'chatassistant');
      if (!chatDevice) return;
      (device.config_entries || []).forEach((entryId) => configEntryIds.add(entryId));
    });

    const [labels, categories] = await Promise.all([
      this._hass.callWS({ type: 'config/label_registry/list' }).catch(() => []),
      this._hass.callWS({ type: 'config/category_registry/list', scope: 'automation' }).catch(() => []),
    ]);
    const label = (labels || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    const category = (categories || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    this._automationLabelId = label ? label.label_id : '';
    const related = new Set();
    const relationRequests = [];
    configEntryIds.forEach((entryId) => relationRequests.push(this._hass.callWS({ type: 'search/related', item_type: 'config_entry', item_id: entryId })));
    deviceIds.forEach((deviceId) => relationRequests.push(this._hass.callWS({ type: 'search/related', item_type: 'device', item_id: deviceId })));
    await Promise.allSettled(relationRequests).then((results) => {
      results.forEach((result) => {
        const automation = result.status === 'fulfilled' && result.value && result.value.automation;
        if (Array.isArray(automation)) automation.forEach((entityId) => related.add(entityId));
      });
    });

    const automationStates = Object.entries(states).filter(([entityId]) => entityId.startsWith('automation.'));
    const scans = [];
    for (let index = 0; index < automationStates.length; index += 16) {
      const batch = automationStates.slice(index, index + 16);
      const loaded = await Promise.all(batch.map(async ([entityId, state]) => {
        const configResult = await this._hass.callWS({ type: 'automation/config', entity_id: entityId }).catch(() => null);
        const config = configResult && configResult.config ? configResult.config : {};
        const matched = new Set();
        const matchedBy = new Set();
        const visit = (value) => {
          if (Array.isArray(value)) return value.forEach(visit);
          if (!value || typeof value !== 'object') return;
          Object.entries(value).forEach(([key, child]) => {
            const values = Array.isArray(child) ? child : [child];
            if (key === 'event_type') values.forEach((item) => { if (events.has(item)) { matchedBy.add('event'); matched.add(item); } });
            if (key === 'action' || key === 'service') values.forEach((item) => { if (services.has(item)) { matchedBy.add('service'); matched.add(item); } });
            if (key === 'entity_id' || key === 'entity_ids') values.forEach((item) => { if (chatEntities.has(item)) { matchedBy.add('entity'); matched.add(item); } });
            visit(child);
          });
        };
        visit(config);
        const regEntry = registry[entityId] || {};
        if (related.has(entityId)) matchedBy.add('related');
        if (label && (regEntry.labels || []).includes(label.label_id)) matchedBy.add('label');
        if (category && regEntry.categories && regEntry.categories.automation === category.category_id) matchedBy.add('category');
        if (!matchedBy.size) return null;
        let group = 'other';
        if ([...matched].some((item) => item.startsWith('xplora_watch_'))) group = 'xplora';
        else if ([...matched].some((item) => String(item).includes('phone'))) group = 'phone';
        else if ([...matched].some((item) => item.includes('ai_summary') || item.includes('generate_summary') || item.includes('transcribe') || item.includes('transcript'))) group = 'ai';
        else if ([...matched].some((item) => item.includes('door'))) group = 'doorbell';
        else if ([...matched].some((item) => item.includes('call') || item.includes('broadcast'))) group = 'calls';
        return {
          id: String(state.attributes.id || ''),
          entity_id: entityId,
          name: state.attributes.friendly_name || entityId,
          enabled: state.state === 'on',
          last_triggered: state.attributes.last_triggered || null,
          matched_by: [...matchedBy],
          matched_items: [...matched],
          group,
          marked: matchedBy.has('label') || matchedBy.has('category'),
          editable: Boolean(state.attributes.id),
        };
      }));
      scans.push(...loaded);
    }
    this._automations = scans.filter(Boolean).sort((a, b) => a.group.localeCompare(b.group) || a.name.localeCompare(b.name));
    this._automationStarters = CA_AUTOMATION_STARTERS;
    this._automationDoorbellProfiles = [];
  }

  _localAutomationPrepare(starter, profileId = '') {
    const found = CA_AUTOMATION_STARTERS.find((item) => item.id === starter);
    if (!found) throw new Error(caT('Unbekannter Automation-Schnellstart.'));
    const event = (eventType, eventData = null) => {
      const result = { trigger: 'event', event_type: eventType };
      if (eventData) result.event_data = eventData;
      return result;
    };
    let triggers = [];
    if (starter === 'call_incoming') triggers = [event('chatassistant_call_event', { action: 'incoming_call' }), event('chatassistant_call_event', { action: 'broadcast_incoming_call' })];
    else if (starter === 'call_ended') triggers = [event('chatassistant_call_event', { action: 'call_ended' })];
    else if (starter === 'phone_incoming') triggers = [event('chatassistant_phone_event', { action: 'incoming' })];
    else if (starter === 'phone_missed') triggers = [event('chatassistant_phone_event', { action: 'ended', status: 'missed' })];
    else if (starter === 'phone_connection') triggers = [event('chatassistant_phone_event', { action: 'fritz_unreachable' }), event('chatassistant_phone_event', { action: 'fritz_recovered' })];
    else if (starter === 'ai_summary') triggers = [event('chatassistant_ai_summary_ready')];
    else if (starter === 'transcript_saved') triggers = [event('chatassistant_call_event', { action: 'transcript_saved' })];
    else if (starter === 'doorbell_ring') triggers = [event('chatassistant_doorbell_event', profileId ? { action: 'ring', profile_id: profileId } : { action: 'ring' })];
    else if (starter === 'door_unlock') triggers = [event('chatassistant_door_unlock_requested')];
    else if (starter === 'xplora_sos') triggers = [event('xplora_watch_sos')];
    else if (starter === 'xplora_missed_call') triggers = [event('xplora_watch_call', {"missed": true})];
    else if (starter === 'xplora_low_power') triggers = [event('xplora_watch_low_power')];
    else if (starter === 'xplora_power_off') triggers = [event('xplora_watch_power', {"state": "off"})];
    const id = `chatassistant_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    return {
      id,
      config: {
        id,
        alias: `ChatAssistant: ${found.name}`,
        description: caT('Von ChatAssistant vorbereitet. Bedingungen und Aktionen im Home-Assistant-Automation-Editor ergänzen.'),
        mode: 'single',
        triggers,
        conditions: [],
        actions: [],
      },
    };
  }

  async _setAutomationMark(entityId, marked) {
    try {
      return await this._hass.callWS({ type: 'chatassistant/automations/mark', entity_id: entityId, marked });
    } catch (err) {
      if (!err || (err.code !== 'unknown_command' && !/unknown command/i.test(String(err.message || '')))) throw err;
    }
    const labels = await this._hass.callWS({ type: 'config/label_registry/list' });
    const categories = await this._hass.callWS({ type: 'config/category_registry/list', scope: 'automation' });
    let label = (labels || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    let category = (categories || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    if (marked && !label) label = await this._hass.callWS({ type: 'config/label_registry/create', name: 'ChatAssistant', icon: 'mdi:account-voice', color: '#16a34a' });
    if (marked && !category) category = await this._hass.callWS({ type: 'config/category_registry/create', scope: 'automation', name: 'ChatAssistant', icon: 'mdi:account-voice' });
    const current = (this._hass.entities && this._hass.entities[entityId]) || {};
    const nextLabels = new Set(current.labels || []);
    const nextCategories = { ...(current.categories || {}) };
    if (marked) {
      if (label) nextLabels.add(label.label_id);
      if (category) nextCategories.automation = category.category_id;
    } else {
      if (label) nextLabels.delete(label.label_id);
      if (category && nextCategories.automation === category.category_id) delete nextCategories.automation;
    }
    await this._hass.callWS({ type: 'config/entity_registry/update', entity_id: entityId, labels: [...nextLabels], categories: nextCategories });
    return { entity_id: entityId, marked };
  }

  async _waitAutomationEntity(id) {
    const until = Date.now() + 6000;
    while (Date.now() < until) {
      for (const [entityId, state] of Object.entries((this._hass && this._hass.states) || {})) {
        if (entityId.startsWith('automation.') && state.attributes && state.attributes.id === id) return entityId;
      }
      await new Promise((resolve) => setTimeout(resolve, 150));
    }
    return null;
  }

  _navigateAutomation(path) {
    try {
      window.history.pushState(null, '', path);
      window.dispatchEvent(new Event('location-changed'));
    } catch (err) {
      window.location.assign(path);
    }
  }

  async _createAutomation(starter) {
    if (!this._hass || this._automationCreating) return;
    this._automationCreating = starter;
    this._updateView();
    try {
      const profileSelect = this.shadowRoot.getElementById('autoDoorbellProfile');
      const profileId = starter === 'doorbell_ring' && profileSelect ? profileSelect.value : '';
      let prepared;
      try {
        prepared = await this._hass.callWS({ type: 'chatassistant/automations/prepare', starter, ...(profileId ? { profile_id: profileId } : {}) });
      } catch (err) {
        if (!err || (err.code !== 'unknown_command' && !/unknown command/i.test(String(err.message || '')))) throw err;
        prepared = this._localAutomationPrepare(starter, profileId);
      }
      await this._hass.callApi('POST', `config/automation/config/${encodeURIComponent(prepared.id)}`, prepared.config);
      const entityId = await this._waitAutomationEntity(prepared.id);
      if (entityId) {
        try {
          await this._setAutomationMark(entityId, true);
        } catch (err) {
          caToast(this.shadowRoot, caT('Automation wurde erstellt, Label oder Kategorie konnten aber nicht gesetzt werden.'), 'warning', 7000);
        }
      } else {
        caToast(this.shadowRoot, caT('Automation wurde erstellt, konnte aber noch nicht eindeutig geladen werden.'), 'warning', 7000);
      }
      this._navigateAutomation(`/config/automation/edit/${encodeURIComponent(prepared.id)}`);
    } catch (err) {
      const detail = err && (err.message || err.body && err.body.message);
      caToast(this.shadowRoot, (detail ? caT('Automation konnte nicht erstellt werden: {0}', detail) : caT('Automation konnte nicht erstellt werden.')), 'error', 7000);
    } finally {
      this._automationCreating = null;
      if (this._currentTab === 'automations') this._updateView();
    }
  }

  async _toggleAutomation(entityId, enabled) {
    try {
      await this._hass.callService('automation', enabled ? 'turn_off' : 'turn_on', { entity_id: entityId });
      await this._loadAutomations(true);
    } catch (err) {
      caToast(this.shadowRoot, caT('Automation konnte nicht umgeschaltet werden.'), 'error');
    }
  }

  async _markAutomation(entityId, marked) {
    try {
      await this._setAutomationMark(entityId, !marked);
      await this._loadAutomations(true);
    } catch (err) {
      caToast(this.shadowRoot, caT('ChatAssistant-Markierung konnte nicht geändert werden.'), 'error');
    }
  }

  async _deleteAutomation(id, name) {
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Automation löschen?'),
      message: caT('„{0}“ wird endgültig aus Home Assistant gelöscht.', name),
      confirmText: caT('Löschen'),
      danger: true,
    });
    if (!ok) return;
    try {
      await this._hass.callApi('DELETE', `config/automation/config/${encodeURIComponent(id)}`);
      caToast(this.shadowRoot, caT('Automation gelöscht.'));
      await this._loadAutomations(true);
    } catch (err) {
      const detail = err && (err.message || err.body && err.body.message);
      caToast(this.shadowRoot, (detail ? caT('Automation konnte nicht gelöscht werden: {0}', detail) : caT('Automation konnte nicht gelöscht werden.')), 'error');
    }
  }

