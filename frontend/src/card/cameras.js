  // ---------- Home (v2.11.51): WashData-like tabs, few buttons ----------
  _cameraHidden(camera) {
    return safeGetStorage(this._cameraVisibilityKey(camera), '') === '1';
  }

  _cameraVisibilityKey(camera) {
    return `chatassistant_camera_hidden:${this._stationId}:${camera.id}`;
  }

  _cameraIcon(camera) {
    return camera.kind === 'doorbell' ? 'mdi:doorbell-video' : 'mdi:cctv';
  }

  _cameraForTab() {
    return this._rt?.cameras.find((camera) => this._currentTab === `cam:${camera.id}`);
  }

  _syncCameraTabs() {
    if (this._currentTab.startsWith('cam:') && !this._cameraForTab()) {
      this._currentTab = 'stations';
    }
    if (!this._call && !this._directChat) this._updateView();
  }

  _cameraViewKey(camera) {
    // A speaker connecting or leaving must not interrupt the video.
    return camera && JSON.stringify({ ...camera, can_talk: undefined });
  }

  _cameraHistoryKey(camera) {
    return `chatassistant_camera_history:${this._stationId}:${camera.id}`;
  }

  _cameraTabHtml(camera) {
    const doorbell = camera.kind === 'doorbell';
    const admin = this._rt?.dock && this._hass?.user?.is_admin;
    return `<section class="ca-camera-view">
      <div class="doorbell-media" data-phase="poster">
        <img class="doorbell-poster" alt="${caEscape(camera.name)}">
        <div class="doorbell-player"></div>
        ${caCameraStatusHtml()}
        <button type="button" id="cameraFullscreen" aria-label="${caT('Vollbild')}" title="${caT('Vollbild')}"><ha-icon icon="mdi:fullscreen"></ha-icon></button>
      </div>
      <button type="button" class="chip-btn" id="cameraResume" hidden><ha-icon icon="mdi:play"></ha-icon> ${caT('Weiter ansehen')}</button>
      ${caCameraActionsHtml({
        doorbell, talk: doorbell && admin ? caCameraTalkHtml(camera.can_talk) : '',
        quick: admin && camera.talkback, unlock: camera.has_unlock, ring: camera.card_button,
      })}
      ${doorbell ? `<details class="ca-camera-history ca-set-group" ${safeGetStorage(this._cameraHistoryKey(camera), '') === '1' ? 'open' : ''}>
        <summary class="ca-section-title" id="cameraHistoryTitle">${caT('Letzte Klingel-Ereignisse')} <span></span></summary>
        <div class="ca-camera-history-status" role="status"></div>
        <table class="ca-camera-events" aria-labelledby="cameraHistoryTitle"></table>
      </details>` : ''}
    </section>`;
  }

  _setHomeContent(container, html) {
    this._cancelNavDrag?.();
    const camera = this._cameraForTab();
    const view = this._cameraView;
    const previousTabs = container.querySelector('.ca-tabs');
    const focusedTab = previousTabs?.contains(this.shadowRoot.activeElement)
      ? this.shadowRoot.activeElement.id : null;
    if (!view || view.key !== this._cameraViewKey(camera) || !view.root.isConnected) {
      this._disposeCameraView();
      container.innerHTML = html;
    } else {
      const talk = view.root.querySelector('#cameraTalk');
      if (talk) {
        talk.hidden = !camera.can_talk;
        if (talk.hidden) view.live?.dispose();
      }
      // Keep the live player connected while the surrounding home view updates.
      const pane = view.root.parentElement;
      const template = document.createElement('template');
      template.innerHTML = html;
      const tabs = template.content.firstElementChild;
      const intactPane = tabs.nextElementSibling;
      const scrollLeft = previousTabs.scrollLeft;
      previousTabs.replaceWith(tabs);
      tabs.scrollLeft = scrollLeft;
      while (pane.nextSibling) pane.nextSibling.remove();
      intactPane.remove();
      container.append(template.content);
    }
    if (focusedTab) {
      const focus = this.shadowRoot.getElementById(focusedTab) || container.querySelector('.ca-tab.active');
      focus?.focus();
    }
  }

  _bindCameraView(container) {
    const root = container.querySelector('.ca-camera-view');
    const camera = this._cameraForTab();
    if (!root || !camera || this._cameraView?.root === root) return;
    const view = { root, camera, key: this._cameraViewKey(camera) };
    this._cameraView = view;
    const fullscreen = root.querySelector('#cameraFullscreen');
    const media = root.querySelector('.doorbell-media');
    root.querySelector('#cameraResume').onclick = () => this._startCameraView(view);
    fullscreen.onclick = async () => {
      try {
        if (document.fullscreenElement) {
          await document.exitFullscreen();
          return;
        }
        if (document.fullscreenEnabled && media.requestFullscreen) {
          await media.requestFullscreen();
          return;
        }
      } catch { /* The browser may only allow fullscreen on the video. */ }
      try {
        const video = view.player?.video;
        if (typeof video?.webkitEnterFullscreen === 'function') {
          video.webkitEnterFullscreen();
          return;
        }
      } catch { /* The video may not be ready to enter fullscreen. */ }
      caToast(this.shadowRoot, caT('Vollbild ist auf diesem Gerät nicht verfügbar.'), 'info');
    };
    const history = root.querySelector('.ca-camera-history');
    if (history) history.ontoggle = () => safeSetStorage(this._cameraHistoryKey(camera), history.open ? '1' : '0');
    const talk = root.querySelector('#cameraTalk');
    const quick = root.querySelector('#cameraQuick');
    if (talk || quick) this._rt.dock._bindTalkback(view, talk, quick);
    const ring = root.querySelector('#cameraRing');
    if (ring) ring.onclick = () => this._ringCamera(view, ring);
    const unlock = root.querySelector('#cameraUnlock');
    if (unlock) unlock.onclick = () => this._unlockCameraView(view, unlock);
    if (camera.kind === 'doorbell') this._rt?.transferDoorbellToCamera(this, camera.id);
    if (this._cameraPaused || document.hidden) this._pauseCameraView();
    else this._startCameraView(view);
    if (camera.kind === 'doorbell') {
      this._loadCameraHistory(view);
      // The speaker may have connected since the camera list was loaded.
      this._rt?.refreshCameras();
    }
  }

  _cameraCommand(type, view) {
    return this._hass.callWS({
      type: `chatassistant/camera_${type}`, station_id: this._stationId, profile_id: view.camera.id,
    });
  }

  _startCameraView(view) {
    if (document.hidden || view !== this._cameraView || view.player) return;
    this._cameraPaused = false;
    view.root.querySelector('#cameraResume').hidden = true;
    const talk = view.root.querySelector('#cameraTalk');
    if (talk) talk.disabled = false;
    view.root.querySelectorAll('#cameraQuick button').forEach(btn => { btn.disabled = false; });
    view.player = new CaCameraPlayer(view.root, view.camera, () => this._hass, true);
    view.player.bindSound(this._stationId, !!view.camera.listen);
    if (view.camera.kind === 'doorbell') this._cameraCommand('prepare', view).catch((err) => {
      console.debug('[ChatAssistant] Camera prepare unavailable:', err?.code);
    });
    view.player.start();
    view.stopTimer = setTimeout(() => this._pauseCameraView(), CA_CAMERA_VIEW_MS);
  }

  _pauseCameraView() {
    const view = this._cameraView;
    if (!view) return;
    clearTimeout(view.stopTimer);
    const media = view.root.querySelector('.doorbell-media');
    view.player?.stop();
    view.player = null;
    this._cameraPaused = true;
    media.dataset.phase = 'poster';
    const status = media.querySelector('.doorbell-status-text');
    status.textContent = caT('Livebild pausiert');
    status.hidden = false;
    media.querySelector('.doorbell-play').hidden = true;
    const sound = view.root.querySelector('#cameraSound');
    sound.hidden = true;
    sound.disabled = true;
    const half = view.root.querySelector('#cameraHalfDuplex');
    if (half) half.disabled = true;
    sound.setAttribute('aria-pressed', 'false');
    sound.querySelector('ha-icon').setAttribute('icon', 'mdi:volume-off');
    view.live?.dispose();
    const talk = view.root.querySelector('#cameraTalk');
    if (talk) talk.disabled = true;
    view.root.querySelectorAll('#cameraQuick button').forEach(btn => { btn.disabled = true; });
    view.root.querySelector('#cameraResume').hidden = false;
  }

  _disposeCameraView() {
    const view = this._cameraView;
    if (!view) return;
    this._pauseCameraView();
    clearTimeout(view.historyTimer);
    clearTimeout(view.ringTimer);
    this._cameraView = null;
  }

  _showCameraRing(event) {
    const view = this._cameraView;
    if (document.hidden || !view?.root.isConnected || view.camera.kind !== 'doorbell'
        || view.camera.id !== event.profile_id) return false;
    // This view has no door opener, the pop-up does.
    if (view.camera.card_button) return false;
    if (view.ringId === event.event_id) return true;
    view.ringId = event.event_id;
    view.ringing = true;
    this._refreshTabBar();
    clearTimeout(view.ringTimer);
    view.ringTimer = setTimeout(() => {
      view.ringing = false;
      this._refreshTabBar();
    }, Math.max(10, Number(event.timeout_seconds) || 45) * 1000);
    clearTimeout(view.historyTimer);
    // Allow the Recorder's regular commit to make the ring available.
    view.historyTimer = setTimeout(() => this._loadCameraHistory(view), 6000);
    return true;
  }

  async _loadCameraHistory(view) {
    const status = view.root.querySelector('.ca-camera-history-status');
    const table = view.root.querySelector('.ca-camera-events');
    try {
      const { events = [] } = await this._cameraCommand('history', view);
      if (view !== this._cameraView) return;
      const today = new Date();
      const formatTime = caFmt({ timeStyle: 'short' });
      const formatDate = caFmt({ dateStyle: 'short', timeStyle: 'short' });
      const formatDay = caFmt({ dateStyle: 'short' });
      const results = {
        sent: caT('Übergeben'),
        missing: caT('Push-Dienst fehlt'),
        failed: caT('Push fehlgeschlagen'),
      };
      const rings = events.filter(e => e.action === 'ring' || e.action === 'test_ring')
        .sort((a, b) => b.timestamp - a.timestamp).map(event => ({ ...event, pushes: [] }));
      for (const push of events.filter(e => e.action === 'push')) {
        // Old logbook entries lack an ID. Match only a recent ring of the same kind.
        const ring = rings.find(r => push.ring_id ? r.ring_id === push.ring_id
          : !r.ring_id && (r.action === 'test_ring') === !!push.test
            && r.timestamp <= push.timestamp && push.timestamp - r.timestamp <= 60);
        if (ring) ring.pushes.push(typeof push.result === 'string' && Object.hasOwn(results, push.result) ? push.result : 'unknown');
      }
      const days = new Map();
      for (const ring of rings) {
        const date = new Date(ring.timestamp * 1000);
        const day = date.toDateString() === today.toDateString() ? caT('Heute') : formatDay.format(date);
        if (!days.has(day)) days.set(day, []);
        days.get(day).push(`<tr>
          <td><time datetime="${date.toISOString()}" title="${caEscape(formatDate.format(date))}">${formatTime.format(date)}</time></td>
          <td>${ring.action === 'test_ring' ? caT('Testklingeln') : caT('Klingeln')}</td>
          <td>${ring.pushes.map(result => caEscape(results[result] || caT('Push-Ergebnis unbekannt'))).join('<br>') || '–'}</td>
          <td>${Number(ring.stations)}</td></tr>`);
      }
      view.root.querySelector('#cameraHistoryTitle span').textContent = `(${rings.length})`;
      table.innerHTML = rings.length ? `<thead><tr>
        <th scope="col">${caT('Zeit')}</th><th scope="col">${caT('Ereignis')}</th>
        <th scope="col">${caT('Push')}</th><th scope="col">${caT('Stationen')}</th>
        </tr></thead>` + [...days].map(([day, rows]) =>
        `<tbody><tr><th scope="rowgroup" colspan="4">${caEscape(day)}</th></tr>${rows.join('')}</tbody>`).join('') : '';
      status.textContent = rings.length
        ? caT('„Stationen“ zählt offene ChatAssistant-Stationen. „Push“ zeigt die Übergabe an Home Assistant. Der Empfang am Handy wird nicht bestätigt.')
        : caT('Keine Klingel-Ereignisse im Logbuch');
    } catch {
      if (view === this._cameraView) status.textContent = caT('Klingel-Ereignisse konnten nicht geladen werden.');
    }
  }

  async _ringCamera(view, button) {
    button.disabled = true;
    try {
      await this._cameraCommand('ring', view);
      caToast(this.shadowRoot, caT('Es klingelt.'), 'success');
    } catch (err) {
      if (err?.code === 'too_soon') caToast(this.shadowRoot, caT('Es hat gerade erst geklingelt.'), 'info');
      else caToast(this.shadowRoot, caT('Klingeln hat nicht geklappt.'), 'error');
    } finally {
      button.disabled = false;
    }
  }

  async _unlockCameraView(view, button) {
    button.disabled = true;
    try {
      if (await caConfirmDoorUnlock(this.shadowRoot, view.camera.unlock_lock) && view === this._cameraView) {
        await this._cameraCommand('unlock', view);
        caToast(this.shadowRoot, view.camera.unlock_lock ? caT('Schloss geöffnet.') : caT('Türsummer ausgelöst.'), 'success');
      }
    } catch (err) {
      if (err?.code === 'not_ringing') caToast(this.shadowRoot, caT('Öffnen geht nur kurz nach dem Klingeln.'), 'info', 6500);
      else caToast(this.shadowRoot, caT('Türöffner hat nicht reagiert.'), 'error');
    } finally {
      button.disabled = false;
    }
  }

