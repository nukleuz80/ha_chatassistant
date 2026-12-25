  // Collect only safe metadata while rendering, in the same order as the buttons.
  _historyTabHtml() {
    const server = Boolean(this._callLog && this._callLog.enabled);
    // A long call log costs seconds on a phone; show it in steps (D9)
    const all = this._historyItems();
    const shown = Math.min(this._historyShown || 50, 1000);
    const list = all.slice(0, shown);
    const count = list.length;
    const more = all.length > shown;
    const title = server ? (this._callLog.everything ? caT('Anrufe im Haushalt') : caT('Deine Anrufe auf allen Geräten')) : caT('Anrufe auf diesem Gerät');
    return `
      ${all.some((h) => h.doorSign) ? `<button type="button" class="ca-link" id="btnDoorMessages"><ha-icon class="ca-i" icon="mdi:message-text-outline"></ha-icon> ${caT('Nachrichten an der Tür')}</button>` : ''}
      <div class="ca-section-title"><span>${title}</span>${count && !server ? `<button class="ca-link" id="btnClearHistory">${caT('Leeren')}</button>` : ''}</div>
      <div class="station-list">
            ${count === 0 ? `
              <div class="ca-empty"><ha-icon icon="mdi:phone-clock"></ha-icon><div>${caT('Noch keine Anrufe.')}</div></div>
            ` : list.map((h) => {
              const d = new Date(h.timestamp);
              const dateStr = caFmt({ hour: '2-digit', minute: '2-digit' }).format(d);
              const dayStr = caMsgDayLabel(d);
              let statusLabel = caT('Angenommen');
              if (h.status === 'missed') statusLabel = caT('Verpasst');
              else if (h.status === 'rejected') statusLabel = caT('Abgelehnt');
              else if (h.status === 'no_answer') statusLabel = caT('Nicht erreicht');
              else if (h.status === 'quick_reply') statusLabel = caT('Schnellantwort');
              else if (h.status === 'claimed') statusLabel = caT('Anderswo angenommen');

              const hasSnap = Boolean(h.snapshotUrl || h.snapshotData);
              const snapSrc = this._snapshotSrc(h);

              return `
                <div class="history-item" data-id="${this._escape(h.id)}" style="flex-direction: column; align-items: stretch; gap: 6px;">
                  <div class="hist-row">
                    <div class="hist-main">
                      ${hasSnap ? `
                        <div class="history-thumb-wrap" data-snap-id="${this._escape(h.id)}" title="${caT('Klicken für Großansicht')}">
                          ${snapSrc ? `<img src="${snapSrc}" class="history-thumb" alt="${caT('Schnappschuss')}" />` : ''}
                          <div class="thumb-badge"><ha-icon class="ca-i" icon="mdi:magnify"></ha-icon></div>
                        </div>
                      ` : `
                        <div class="history-icon-circle ${h.mode}">
                          <ha-icon icon="${h.conference ? 'mdi:account-group' : h.doorSign ? 'mdi:qrcode' : (h.phone ? 'mdi:phone-classic' : (h.mode === 'video' ? 'mdi:video' : 'mdi:microphone'))}"></ha-icon>
                        </div>
                      `}
                      <div class="hist-text">
                        <div class="hist-name">
                          ${this._escape(h.peerName)}
                        </div>
                        <div class="hist-when">
                          ${caT('{0} um {1}', dayStr, dateStr)} ${h.duration > 0 ? `• ${caDuration(h.duration)}` : ''}
                        </div>
                      </div>
                    </div>
                    <div class="hist-meta">
                      <span class="history-badge ${h.status}">
                        ${statusLabel}
                      </span>
                      ${h.transcriptFile ? `
                        <button class="chip-btn btn-transcript" data-id="${this._escape(h.id)}" title="${caT('Gesprächsprotokoll öffnen')}">
                          <ha-icon icon="mdi:text-box-outline"></ha-icon> ${caT('Protokoll{0}', h.transcriptPartial ? caT(' (Teil)') : '')}
                        </button>
                      ` : ''}
                      ${hasSnap ? `
                        <button class="btn-snap-view" data-snap-id="${this._escape(h.id)}" title="${caT('Großansicht öffnen')}" style="background: none; border: none; cursor: pointer; font-size: 0.95rem; padding: 3px 6px; color: var(--ca-subtext);" aria-label="${caT('Großansicht öffnen')}">
                          <ha-icon icon="mdi:image-outline"></ha-icon>
                        </button>
                      ` : ''}
                      ${server && h.ownRecord && h.recordId ? `
                        <button class="btn-del-log" data-rec-id="${this._escape(h.recordId)}" title="${caT('Eigenen Eintrag löschen (DSGVO Art. 17)')}" style="background: none; border: none; cursor: pointer; font-size: 0.92rem; padding: 3px 6px; color: var(--ca-subtext);" aria-label="${caT('Eigenen Eintrag löschen')}">
                          <ha-icon icon="mdi:delete-outline"></ha-icon>
                        </button>
                      ` : ''}
                    </div>
                  </div>
                  ${h.summary ? `
                    <div class="ca-summary-box">
                      <div class="ca-summary-header">
                        <span class="ca-summary-badge">${h.guarded
                          ? `<ha-icon class="ca-i" icon="mdi:account-tie-voice-outline"></ha-icon> ${caT('Telefon-Türsteher')}`
                          : `<ha-icon class="ca-i" icon="mdi:creation"></ha-icon> ${caT('KI-Zusammenfassung')}`}</span>
                      </div>
                      <div class="ca-summary-text">${this._escape(h.summary)}</div>
                    </div>
                  ` : ''}
                </div>
              `;
            }).join('')}
      </div>
      ${more ? `<button class="ca-link" id="btnHistoryMore" style="display:block;margin:10px auto;">${caT('Ältere Anrufe anzeigen ({0} weitere)', Math.min(all.length - shown, 100))}</button>` : ''}`;
  }

