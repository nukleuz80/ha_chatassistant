  _xploraTabAvailable() {
    return Boolean(this._rt?.xploraAvailable && this._hass?.user?.id && this._may('xplora') &&
      this._config.show_chats !== false && !this._isPreviewMode());
  }

  _xploraLinkPath() {
    const { pathname, search } = window.location;
    return new URLSearchParams(search).get('ca_tab') === 'xplora' ? pathname + search : null;
  }

  _refreshXploraLink() {
    const path = this._xploraLinkPath();
    if (!path) this._openedXploraLink = null;
    else if (path !== this._openedXploraLink && this._xploraTabAvailable()) this._updateView();
  }

  _clearXploraChat() {
    this._dismissXploraBanner();
    this._xploraTabPulse?.cancel();
    this._xploraChat?.remove();
    this._xploraChat = null;
    this._xploraChatFocus = null;
  }

  _refreshXploraHistory(entityId) {
    if (!this._xploraChat?.isConnected) return;
    const controller = this._xploraChat.controller;
    controller?.refreshCached(entityId || controller.selected);
  }

  _xploraUnreadCount() {
    return this._rt?.xploraUnread
      ? [...this._rt.xploraUnread.values()].reduce((total, unread) => total + unread, 0) : 0;
  }

  _xploraTabLabel(count) {
    return count ? `Xplora (${count})` : 'Xplora';
  }

  _xploraDotHtml() {
    const label = caT('Ungelesene Xplora-Nachrichten');
    return `<span class="ca-xplora-dot" role="img" title="${caEscape(label)}" aria-label="${caEscape(label)}"
      ${this._xploraTabAvailable() && this._xploraUnreadCount() ? '' : 'hidden'}></span>`;
  }

  _updateXploraUnread() {
    const count = this._xploraUnreadCount();
    for (const dot of this.shadowRoot?.querySelectorAll('.ca-xplora-dot') || []) {
      dot.hidden = !count || !this._xploraTabAvailable();
    }
    if (this._rt?._nav?.value?.hidden.includes('xplora')
        && Boolean(this.shadowRoot?.getElementById('tabXplora')?.classList.contains('ca-xplora-unread')) !== Boolean(count)) {
      this._refreshTabBar();
    }
    const tab = this.shadowRoot?.getElementById('tabXplora');
    if (tab) {
      const label = this._xploraTabLabel(count);
      tab.querySelector('.tab-label').textContent = label;
      tab.querySelector('.tab-count').textContent = count || '';
      tab.classList.toggle('ca-xplora-unread', count > 0);
      tab.title = label;
      tab.setAttribute('aria-label', label);
    }
    if (!count) this._xploraTabPulse?.cancel();
    if (this._xploraBanner && !this._rt.xploraUnread?.get(this._xploraBanner.entity_id)) {
      this._dismissXploraBanner();
    }
    this._xploraChat?.updateUnread?.(this._rt.xploraUnread);
  }

  _showXploraBanner(thread) {
    if (!this._xploraTabAvailable()) return;
    const tab = this.shadowRoot?.getElementById('tabXplora');
    if (tab && this._currentTab !== 'xplora' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      this._xploraTabPulse?.cancel();
      this._xploraTabPulse = tab.animate([
        { backgroundColor: 'color-mix(in srgb, var(--ca-primary) 36%, transparent)', offset: 0.5 },
      ], { duration: 650, easing: 'ease-in-out', iterations: 3 });
    }
    const chat = this._xploraChat;
    const entityId = thread.entity_id;
    if (this._currentTab === 'xplora' && chat?.isConnected && chat.activeTab === 'chat' &&
        chat.controller?.selected === entityId && chat.controller.suggested === entityId) return;
    this._xploraBanner = thread;
    clearTimeout(this._xploraBannerTimer);
    this._xploraBannerTimer = setTimeout(() => this._dismissXploraBanner(), CA_XPLORA_BANNER_DURATION);
    this._renderXploraBanner();
  }

  _renderXploraBanner() {
    const banner = this.shadowRoot?.getElementById('xploraBanner');
    if (!banner) return;
    const thread = this._xploraBanner;
    banner.hidden = !thread || !this._xploraTabAvailable() || Boolean(this._call || this._directChat);
    if (banner.hidden) return;
    // Match the thread timestamp to the media type already available in HA state.
    const hass = this._cardHass || this._hass;
    const attrs = hass?.states?.[thread.entity_id]?.attributes;
    const row = Array.isArray(attrs?.list) && attrs.list.findLast((message) => {
      const time = message?.create || message?.data?.tm;
      const sender = message?.sender?.id || message?.sender?.userId;
      return attrs.account_user_id && sender !== attrs.account_user_id && Number.isInteger(time) &&
        (time < 1e12 ? time * 1000 : time) === thread.last_incoming_ms;
    });
    const key = row?.type === 'IMAGE' ? 'Neues Bild von {0}' :
      ['VOICE', 'MP3'].includes(row?.type) ? 'Neue Sprachnachricht von {0}' : 'Neue Nachricht von {0}';
    const label = banner.querySelector('.ca-xplora-open span');
    const text = caT(key, thread.name);
    if (label.textContent !== text) label.textContent = text;
  }

  _dismissXploraBanner() {
    clearTimeout(this._xploraBannerTimer);
    this._xploraBannerTimer = null;
    if (!this._xploraBanner) return;
    this._xploraBanner = null;
    this._renderXploraBanner();
  }

  _openXploraBanner() {
    if (!this._xploraBanner || !this._xploraTabAvailable() || this._call || this._directChat) return;
    this._xploraLinkedWatch = this._xploraBanner.entity_id;
    this._dismissXploraBanner();
    if (this._layout === 'tile') this._isTileExpanded = true;
    this._goHomeTab('xplora');
    this.shadowRoot.getElementById('tabXplora')?.focus();
  }

  async _mountXploraChat() {
    if (!this.shadowRoot.getElementById('caXploraSlot') || !this._xploraTabAvailable()) return;
    const owner = this._hass.user.id;
    const connection = this._hass.connection;
    if (!this._xploraChat) {
      try {
        await import(`${CA_XPLORA_CHAT_URL}?v=${CA_VERSION}`);
      } catch {
        const failed = this.shadowRoot.getElementById('caXploraSlot');
        if (failed) failed.textContent = caT('Xplora-Chat konnte nicht geladen werden.');
        return;
      }
    }
    const slot = this.shadowRoot.getElementById('caXploraSlot');
    if (!slot || this._hass?.user?.id !== owner || this._hass?.connection !== connection ||
        !this._xploraTabAvailable()) return;
    const reopening = this._xploraChat && this._xploraRefreshOnMount;
    this._xploraRefreshOnMount = false;
    const linkedWatch = this._xploraLinkedWatch;
    this._xploraLinkedWatch = null;
    const existing = Boolean(this._xploraChat);
    this._xploraChat ||= document.createElement('chatassistant-xplora-chat');
    const storageKey = `chatassistant_xplora_watch_${owner}`;
    slot.replaceWith(this._xploraChat);
    const arrivalClip = this._arrivalClip;
    this._arrivalClip = null;
    const ready = this._xploraChat.configure({
      callWS: (command) => {
        if (this._hass?.user?.id !== owner || this._hass?.connection !== connection) {
          return Promise.reject(new Error('unauthorized'));
        }
        return this._hass.callWS(command);
      },
      arrivalClip: arrivalClip?.owner === owner && arrivalClip.connection === connection
        ? arrivalClip : null,
      preferredEntityId: linkedWatch || safeGetStorage(storageKey, ''),
      subscribeVisibleWatch: (entityId) => {
        if (this._xploraBanner?.entity_id === entityId) this._dismissXploraBanner();
        return connection.subscribeMessage(() => {}, {
          type: 'chatassistant/xplora/watch_open', entity_id: entityId,
        });
      },
      getHass: () => {
        const hass = this._cardHass || this._hass;
        return hass?.user?.id === owner && hass.connection === connection ? hass : undefined;
      },
      getCallLines: () => this._xploraPhoneLines(),
      dialWatch: (number, line) => {
        if (this._hass?.user?.id !== owner || this._hass.connection !== connection) return;
        if (this._xploraPhoneLines().some((option) => option.id === line && option.ready)) {
          void this._phoneDial(number, line);
        } else {
          caToast(this.shadowRoot, caT('Das Telefon ist gerade nicht verbunden.'), 'error');
        }
      },
      formatEntity: (entityId, state) => {
        const hass = this._hass;
        const entity = hass?.states?.[entityId];
        return entity?.state === state ? hass.formatEntityState?.(entity) : '';
      },
      autoOpenSingle: this._hass.user.is_admin === true,
      onAdd: (entityId) => safeSetStorage(storageKey, entityId),
      phraseStore: this._xploraPhraseStore(owner, connection, storageKey),
      locale: caLocale(),
      texts: {
        arrivalTitle: caT('Ankunft zu Hause'),
        arrivalEnable: caT('Bei „Bin da“ oder Ankunft zu Hause abspielen'),
        arrivalHint: caT('Texte und Uhrname gehen an Alexa. Pro Aufnahme werden die ersten 15 Sekunden gespeichert und beim Abspielen an den Lautsprecher übertragen.'),
        arrivalPlayer: caT('Echo oder Lautsprecher'),
        arrivalAnyone: caT('Anwesenheit egal'),
        arrivalEmpty: caT('Niemand zu Hause'),
        arrivalPresence: caT('Wer ist zu Hause?'),
        arrivalRepeat: caT('Wiederkehrend'),
        arrivalOnce: caT('Einmalig'),
        arrivalExpires: caT('Gültig bis einschließlich'),
        arrivalUp: caT('Nach oben verschieben'),
        arrivalDown: caT('Nach unten verschieben'),
        arrivalTest: caT('Testabspielen'),
        arrivalFailed: caT('Ankunftsaktion fehlgeschlagen. Prüfe Eingabe, Ruhezeit und Lautsprecher.'),
        arrivalImport: caT('Für Ankunft übernehmen'),
        arrivalNew: caT('Ankunftsnachricht hinzufügen'),
        watch: caT('Xplora-Uhr'),
        refresh: caT('Aktualisieren'),
        history: caT('Xplora-Nachrichtenverlauf'),
        draft: caT('Nachricht'),
        send: caT('Senden'),
        loading: caT('Xplora wird geladen …'),
        refreshFailed: caT('Xplora konnte nicht aktualisiert werden.'),
        noWatches: caT('Keine Xplora-Uhr gefunden.'),
        sendFailed: caT('Xplora-Nachricht konnte nicht gesendet werden.'),
        sending: caT('Nachricht wird gesendet …'),
        empty: caT('Noch keine Textnachrichten.'),
        outgoing: caT('Gesendet'),
        incoming: caT('Empfangen'),
        unconfirmed: caT('Noch nicht im Verlauf bestätigt'),
        add: caT('Zum Chat hinzufügen'),
        enableAndAdd: caT('Nachrichtensensor aktivieren und Chat hinzufügen'),
        activationPending: caT('Home Assistant aktiviert den Nachrichtensensor …'),
        activationFailed: caT('Nachrichtensensor konnte nicht aktiviert werden.'),
        watchUnavailable: caT('Der Nachrichtensensor ist derzeit nicht verfügbar.'),
        watchFound: caT('Xplora-Uhr gefunden.'),
        defaultPhrases: [caT('Bin gleich da.'), caT('Ist alles in Ordnung?'), caT('Bitte ruf mich an.')],
        quickPhrases: caT('Kurztexte'),
        ownPhrases: caT('Eigene Kurztexte'),
        suggestedPhrases: caT('Vorschläge'),
        noOwnPhrases: caT('Noch keine eigenen Kurztexte.'),
        managePhrases: caT('Verwalten'),
        finishPhrases: caT('Fertig'),
        writeMessage: caT('Nachricht schreiben …'),
        integrationLink: caT('Xplora-Integration öffnen'),
        newPhrase: caT('Neuer Kurztext'),
        addPhrase: caT('Kurztext speichern'),
        removePhrase: (phrase) => caT('Kurztext „{0}“ entfernen', phrase),
        pickImage: caT('Bild auswählen'),
        imagePreview: caT('Vorschau des ausgewählten Bildes'),
        recordVoice: caT('Sprachnachricht aufnehmen'),
        stopVoice: caT('Aufnahme beenden'),
        removeAttachment: caT('Anhang entfernen'),
        audioEncoder: caT('Home Assistant konnte die Aufnahme nicht umwandeln.'),
        recordingFailed: caT('Die Sprachaufnahme konnte nicht erstellt werden.'),
        pickAudio: caT('Audiodatei auswählen'),
        microphoneHttps: caT('Öffne Home Assistant über HTTPS, um das Mikrofon zu verwenden.'),
        microphoneUnsupported: caT('Dieser Browser unterstützt hier keine Mikrofonaufnahme.'),
        microphoneDenied: caT('Erlaube den Mikrofonzugriff in den Browser- oder App-Einstellungen.'),
        audioFileFailed: caT('Wähle eine M4A-, MP4-, WebM- oder OGG-Datei bis 1,5 MB.'),
        mediaFailed: caT('Anhang erneut laden'),
        phrasesFailed: caT('Gespeicherte Xplora-Kurztexte konnten nicht geladen werden.'),
        imageMessage: caT('Bild'),
        videoMessage: caT('Video'),
        voiceMessage: caT('Sprachnachricht'),
        downloadMedia: caT('Herunterladen'),
        deleteMessage: caT('Löschen'),
        chatTab: caT('Chat'),
        statsTab: caT('Statistik'),
        callWatch: caT('Anrufen'),
        callOptions: caT('Anrufweg auswählen'),
        callDevice: caT('Telefon-App auf diesem Gerät'),
        callDeviceHint: (number) => caT('Telefon-App wird geöffnet. Passiert nichts, ist hier keine Telefon-App eingerichtet. Nummer: {0}', number),
        callLine: (line) => caT('ChatAssistant-Telefon · {0}', line),
        callMissing: caT('Für diese Uhr ist keine Rufnummer verfügbar.'),
        callFailed: caT('Die Rufnummer konnte nicht abgerufen werden.'),
        closeCall: caT('Schließen'),
        schoolTab: caT('Schulzeiten'),
        schoolOn: caT('An'),
        schoolOff: caT('Aus'),
        schoolEmpty: caT('Für diese Uhr sind keine Schulzeiten hinterlegt.'),
        schoolUnavailable: caT('Schulzeiten sind für diese Uhr nicht verfügbar.'),
        schoolReadFailed: caT('Die Schulzeiten konnten nicht geladen werden.'),
        schoolWriteFailed: caT('Xplora hat die Änderung nicht bestätigt.'),
        schoolAdd: caT('Schulzeit hinzufügen'),
        reminderAdd: caT('Erinnerung hinzufügen'),
        scheduleCreateFailed: caT('Das Anlegen konnte nicht bestätigt werden. Aktualisiere vor einem erneuten Versuch die Liste.'),
        remindersTab: caT('Erinnerungen'),
        remindersEmpty: caT('Für diese Uhr sind keine Erinnerungen hinterlegt.'),
        remindersUnavailable: caT('Erinnerungen sind für diese Uhr nicht verfügbar.'),
        remindersReadFailed: caT('Die Erinnerungen konnten nicht geladen werden.'),
        scheduleEdit: caT('Bearbeiten'),
        scheduleDelete: caT('Löschen'),
        scheduleDeleteConfirm: caT('Diesen Eintrag wirklich löschen?'),
        scheduleAllOn: caT('Alle an'),
        scheduleAllOff: caT('Alle aus'),
        presetEveryDay: caT('Jeden Tag'),
        presetWeekdays: caT('Werktags'),
        presetWeekend: caT('Wochenende'),
        scheduleSave: caT('Speichern'),
        scheduleCancel: caT('Abbrechen'),
        scheduleName: caT('Name'),
        scheduleTime: caT('Uhrzeit'),
        scheduleStart: caT('Beginn'),
        scheduleEnd: caT('Ende'),
        scheduleDays: caT('Wochentage'),
        mapTab: caT('Map'),
        mapDay: caT('Tag auswählen'),
        mapToday: caT('Heute'),
        mapLatest: caT('Zuletzt gemeldeter Standort'),
        mapLastOfDay: caT('Letzter Standort des Tages'),
        mapPoints: (count) => caT('Standortpunkte: {0}', count),
        mapEmpty: caT('Für diesen Tag liegen keine Standortdaten vor.'),
        mapUnavailable: caT('Die Karte konnte nicht geladen werden.'),
        mapDenied: caT('Für diese Uhr fehlen die Leserechte für den Standort.'),
        mapNoAccess: caT('Für diese Uhr ist kein Standortverlauf verfügbar.'),
        mapFailed: caT('Der Standortverlauf konnte nicht geladen werden.'),
        otherEntities: caT('Weitere Entitäten'),
        noEntities: caT('Für diese Uhr sind keine aktiven Entitäten verfügbar.'),
        statsFailed: caT('Die Uhrendaten konnten nicht geladen werden.'),
        firmware: caT('Firmware'),
        battery: caT('Akku'),
        charging: caT('Ladestatus'),
        chargingOn: caT('Lädt'),
        chargingOff: caT('Lädt nicht'),
        connection: caT('Erreichbarkeit'),
        online: caT('Online'),
        offline: caT('Offline'),
        stepsToday: caT('Schritte heute'),
        safezone: caT('Sicherheitsbereich'),
        safezoneIn: caT('Im Bereich'),
        safezoneOut: caT('Außerhalb'),
        currentSafezone: caT('Aktuelle Zone'),
        homeDistance: caT('Entfernung'),
        xcoins: caT('XCoins'),
        lastCall: caT('Letzter Anruf'),
        actionLocate: caT('Jetzt orten'),
        actionRefreshFunctions: caT('Funktionen aktualisieren'),
        actionCheckNotifications: caT('Meldungen prüfen'),
        actionReboot: caT('Uhr neu starten'),
        actionShutdown: caT('Uhr ausschalten'),
        actionOk: caT('Aktion ausgeführt.'),
        actionFailed: caT('Aktion fehlgeschlagen.'),
        lastUpdate: caT('Letzte Aktualisierung'),
        unknown: caT('Unbekannt'),
        unavailable: caT('Nicht verfügbar'),
        updateStates: { ok: caT('Erfolgreich'), no_response: caT('Keine Antwort'), error: caT('Fehler') },
      },
    });
    this._xploraChat.updateUnread?.(this._rt.xploraUnread);
    this._xploraChatFocus?.focus();
    this._xploraChatFocus = null;
    if (existing && linkedWatch) {
      this._xploraChat.showWatchTab('chat');
      await this._xploraChat.controller.open(linkedWatch);
    } else if (reopening) {
      await this._xploraChat.controller.open();
    }
    await ready;
  }

