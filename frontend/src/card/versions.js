  /** Running time of the current call as "m:ss" (v2.11.22). */
  _callClockText() {
    if (!this._call) return '0:00';
    if (!this._call.connectedAt) this._call.connectedAt = Date.now();
    const t = Math.max(0, Math.floor((Date.now() - this._call.connectedAt) / 1000));
    const h = Math.floor(t / 3600);
    const m = Math.floor((t % 3600) / 60);
    const sec = String(t % 60).padStart(2, '0');
    return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`;
  }

  /** Tick the call clock once a second; updates every connected call UI card. */
  _startCallClock() {
    if (this._callClockTimer) return;
    this._callClockTimer = setInterval(() => {
      if (!this._call || this._call.state !== 'connected') {
        clearInterval(this._callClockTimer);
        this._callClockTimer = null;
        return;
      }
      const cards = this._rt ? this._rt.uiCards() : [this];
      const text = this._callClockText();
      let updated = 0;
      for (const card of cards) {
        const el = card.shadowRoot && card.shadowRoot.getElementById('callClock');
        if (el) {
          el.textContent = text;
          updated += 1;
        }
      }
      if (!updated) {
        clearInterval(this._callClockTimer);
        this._callClockTimer = null;
      }
    }, 1000);
  }

  /** Version partners are compared with: the integration's, else the card's (v2.49.0). */
  _ownVersion() {
    return (this._integrationInfo && this._integrationInfo.version) || CA_VERSION;
  }

  /** Version fit of a station or friend; null when nothing needs saying. */
  _stationVersionCompat(s) {
    if (!s || s.status === 'offline') return null;
    const peer = caCleanPeerVersion(s);
    if (s.friend_id) {
      // A friend that was never reachable has not told us anything yet
      return caVersionCompat(peer, this._ownVersion(), { assumeOld: s.online !== false, name: s.name });
    }
    if (s.is_remote) return null;
    // Local stations report the card version in the browser
    return caVersionCompat(peer, this._ownVersion(), { assumeOld: s.last_seen > 0, name: s.name });
  }

  /** The room partner is another card; a plain web page sends no version. */
  _roomVersionCompat() {
    if (!this._roomPartnerOnline) return null;
    return caVersionCompat(this._roomPartnerVersion, CA_VERSION, { name: this._roomPartnerName || this._roomName || caT('Der Raum-Partner') });
  }

  /** Version fit of a call or conference peer: station, friend guest or room partner. */
  _peerVersionCompat(peerId, isRoom = false) {
    if (isRoom || peerId === 'room_partner') return this._roomVersionCompat();
    const id = String(peerId || '').split('~')[0];
    return this._stationVersionCompat((this._stations || []).find((s) => s.station_id === id));
  }

  /** Critical mismatches also get a toast, once per partner and version. */
  _warnCriticalVersion(compat, key) {
    if (!compat || compat.level !== 'critical') return;
    this._versionWarned = this._versionWarned || new Set();
    const mark = `${key}|${compat.short}`;
    if (this._versionWarned.has(mark)) return;
    this._versionWarned.add(mark);
    caToast(this.shadowRoot, compat.text, 'error', 10000);
  }

  /** Note when the card in this browser is not the installed version (v2.49.0). */
  _selfVersionNote() {
    const integ = this._integrationInfo;
    if (!integ || integ.version === CA_VERSION) return '';
    const critical = (integ.min_protocol || 1) > CA_PROTOCOL || (integ.protocol || 1) < CA_MIN_PROTOCOL;
    const cardOlder = caCompareVersions(CA_VERSION, integ.version) < 0;
    const text = cardOlder
      ? caT('Installiert ist v{0}, diese Seite zeigt noch v{1}.{2}', caEscape(integ.version), CA_VERSION, critical ? caT(' Anrufe gehen erst nach dem Neuladen wieder.') : '')
      : caT('Diese Seite hat schon v{0}, Home Assistant läuft noch mit v{1}. Nach dem nächsten Neustart passt es.', CA_VERSION, caEscape(integ.version));
    return `
        <div class="ca-note ${critical ? 'error' : 'subtle'}">
          <ha-icon icon="mdi:${critical ? 'alert-octagon-outline' : 'update'}"></ha-icon>
          <span style="flex:1">${text}</span>
          ${cardOlder ? `<button class="ca-link" id="btnReloadCard">${caT('Neu laden')}</button>` : ''}
        </div>`;
  }

  /** Dot colour and status line of a station in the list (v2.11.18). */
  _stationState(s) {
    if (s.status === 'offline') return { cls: 'offline', text: caT('Nicht erreichbar') };
    if (s.presence === 'invisible' || s.availability === 'invisible') return { cls: 'offline', text: caT('Unsichtbar') };
    if (s.dnd || s.status === 'dnd' || s.availability === 'dnd') return { cls: 'dnd', text: caT('Bitte nicht stören aktiv') };
    if (s.presence === 'away' || s.availability === 'away') return { cls: 'busy', text: caT('Abwesend') };
    if (s.status === 'ringing') return { cls: 'busy', text: caT('Klingelt gerade') };
    if (s.status === 'conference') return { cls: 'busy', text: caT('In der Hauskonferenz') };
    if (s.status && s.status !== 'idle') return { cls: 'busy', text: caT('Im Gespräch') };
    if (s.friend_id) return s.online ? { cls: '', text: caT('Online') } : { cls: 'offline', text: caT('Nicht erreichbar') };
    if (!(s.last_seen > 0)) return { cls: 'offline', text: caT('Nicht erreichbar') };
    if (s.quiet) return { cls: '', text: caT('Bereit · lautlos') };
    return { cls: '', text: s.is_remote ? caT('Remote Online') : caT('Bereit') };
  }

  _escape(text) {
    return caEscape(text);
  }

  /**
   * Snapshots need a logged-in request; <img> cannot send the token, so
   * the card asks Home Assistant for a signed URL and caches it.
   */
  _snapshotSrc(item) {
    if (!item) return '';
    const url = item.snapshotUrl;
    if (url && url.startsWith(CA_SNAPSHOT_PREFIX)) {
      if (!this._hass) return '';
      const urls = caSignedUrls(this._hass);
      urls.watch(this._onSnapshotUrlsReset ||= () => this._updateView());
      const known = urls.peek(url);
      if (known) return caSafeImageSrc(known);
      this._signingSnapshots ||= new Set();
      if (!this._signingSnapshots.has(url)) {
        this._signingSnapshots.add(url);
        urls.get(this._hass, url, 3600)
          .then(() => {
            this._signingSnapshots.delete(url);
            this._updateView();
          })
          .catch((err) => {
            console.warn('[ChatAssistant] Could not sign snapshot URL:', err);
            this._signingSnapshots.delete(url);
          });
      }
      return '';
    }
    return caSafeImageSrc(item.snapshotData);
  }

  getCardSize() {
    return 4;
  }
}

