  _sendChatMessage(text, imageBase64 = null, extra = {}) {
    const target = this._chatTarget();
    if (!target || (!text && !imageBase64)) return;
    this._chat.activate(target.id);
    // Id for reactions and whether it was typed or dictated (v2.50.0)
    const meta = { mid: caChatMid(), via: extra.fwd ? undefined : (extra.via || (text ? (this._chatDictated ? 'voice' : 'typed') : undefined)) };
    if (extra.fwd) meta.fwd = true;
    else if (this._chatReply) meta.reply = this._chatReply.quote;
    this._clearChatReply();
    const secure = Boolean(target.direct || !this._isConference);
    const message = this._chat.addMessage('Ich', text, imageBase64, true, 'intercom', null, target.id, { ...meta, secure });
    this._updateChatList();
    this._chatActivitySent = null;
    const sending = this._deliverChatPayload({ text, image: imageBase64, media: null, ...meta }, target);
    // Show a rejected message instead of pretending it arrived
    Promise.resolve(sending).catch((err) => {
      console.warn('[ChatAssistant] Chat message not delivered:', err);
      if (message) message.failed = true;
      this._updateChatList();
    });
  }

  // ---- videos and voice messages in the call chat (v2.12.0) --------------
  // Room calls send the file through the relay (small), everything else
  // uploads it to Home Assistant and only sends the id.
  async _previewChatFile(target, file, image) {
    if (!target || this._chatTarget()?.id !== target.id) return;
    // Inline JPEG data URLs use the ASCII length cap in remote_payload.py.
    const size = image ? image.length : file.size;
    const limit = image ? 3 * 1024 * 1024 : this._callMediaLimit();
    const ok = await caDialog(this.shadowRoot, {
      title: file?.name || caT('Foto'), image, upload: { size, limit },
      confirmText: size > limit ? caT('Schließen') : caT('Senden'),
      cancelText: size > limit ? '' : caT('Abbrechen'),
    });
    if (!ok || size > limit || this._chatTarget()?.id !== target.id) return;
    if (image) this._sendChatMessage(null, image, file ? {} : { via: 'camera' });
    else this._sendChatMedia(file);
  }

  _callMediaLimit() {
    const target = this._chatTarget();
    // call_media.py limits the ciphertext. AES-GCM appends a 128-bit tag.
    const tag = target && (target.direct || !this._isConference) ? 16 : 0;
    if (target?.room) return CA_CALL_MEDIA_MAX.room - tag;
    const station = (this._stations || []).find((item) => item.station_id === target?.id);
    return (station?.is_remote ? CA_CALL_MEDIA_MAX.remote : CA_CALL_MEDIA_MAX.local) - tag;
  }

  async _sendChatMedia(blob, { voice = false, duration = null, fwd = false } = {}) {
    const target = this._chatTarget();
    if (!target || !blob) return;
    this._chat.activate(target.id);
    const mime = String(blob.type || '').split(';')[0].toLowerCase();
    if (!CA_CALL_MEDIA_TYPES.includes(mime)) {
      caToast(this.shadowRoot, caT('Dieses Format kann nicht gesendet werden. Videos als MP4 oder WebM, Audio als MP3, M4A, OGG oder WAV.'), 'error');
      return;
    }
    const limit = this._callMediaLimit();
    if (blob.size > limit) {
      caToast(this.shadowRoot, caT('Die Datei ist zu groß ({0}). In diesem Gespräch gehen höchstens {1}.', caMsgSize(blob.size), caMsgSize(limit)), 'error');
      return;
    }
    const kind = voice ? 'voice' : (mime.startsWith('video/') ? 'video' : 'audio');
    const name = blob.name || (voice ? caT('sprachnachricht') : kind);
    const meta = { mid: caChatMid(), ...(voice && !fwd ? { via: 'voice' } : {}) };
    if (fwd) meta.fwd = true;
    else if (this._chatReply) meta.reply = this._chatReply.quote;
    this._clearChatReply();
    const message = this._chat.addMessage('Ich', null, null, true, 'intercom', {
      kind, mime, name, size: blob.size, duration, src: URL.createObjectURL(blob),
    }, target.id, { ...meta, secure: Boolean(target.direct || !this._isConference) });
    this._updateChatList();
    try {
      let deliveredMedia = { kind, mime, name, size: blob.size, duration };
      let upload = blob;
      let encryptionSession = null;
      if (target.direct || !this._isConference) {
        encryptionSession = await this._prepareDirectChat(target);
        const encrypted = await this._chatCrypto.encryptBlob(encryptionSession, blob);
        upload = encrypted.blob;
        deliveredMedia = { ...deliveredMedia, encrypted: true, iv: encrypted.iv };
      }
      if (target.room) {
        const data = await caBlobToBase64(upload);
        return this._deliverChatPayload({
          text: null,
          image: null,
          media: { ...deliveredMedia, data },
          ...meta,
        }, target, encryptionSession);
      }
      if (!this._signaling) throw new Error('offline');
      const up = await this._signaling.uploadCallMedia(
        upload,
        voice,
        target.direct ? target.id : null,
        encryptionSession ? mime : null
      );
      const ref = { id: up.id, kind, name, ...(duration ? { duration } : {}) };
      const payloadMedia = encryptionSession
        ? { ...deliveredMedia, id: up.id }
        : null;
      await this._deliverChatPayload(
        { text: null, image: null, media: payloadMedia, ...meta },
        target,
        encryptionSession,
        ref
      );
    } catch (err) {
      console.warn('[ChatAssistant] Media message not delivered:', err);
      message.failed = true;
      this._updateChatList();
    }
  }

  async _prepareDirectChat(target) {
    if (!this._chatCrypto) throw new Error(caT('Ende-zu-Ende-Verschlüsselung ist noch nicht bereit.'));
    let keys;
    if (target.room) {
      if (!this._roomClient || !this._roomClient._partnerPublicKey) {
        throw new Error(caT('Der sichere Schlüssel des Raum-Partners ist noch nicht verfügbar.'));
      }
      keys = { room_partner: this._roomClient._partnerPublicKey };
    } else {
      if (!this._signaling) throw new Error(caT('Chat-Verbindung ist nicht bereit.'));
      const response = await this._signaling.getChatKeys(target.id);
      keys = { ...(response && response.keys ? response.keys : {}), ...(response && response.own_keys ? response.own_keys : {}) };
    }
    return this._chatCrypto.prepare(keys);
  }

  async _deliverChatPayload(payload, target, prepared = null, mediaReference = null) {
    if (target.direct || !this._isConference) {
      const session = prepared || await this._prepareDirectChat(target);
      const sealedPayload = payload.media && payload.media.data
        ? { ...payload, media: { ...payload.media, data: undefined } }
        : payload;
      const encrypted = await this._chatCrypto.seal(session, sealedPayload);
      if (target.room) {
        this._roomClient.sendSignal('CHAT', {
          encrypted,
          media: mediaReference || payload.media,
          timestamp: Date.now(),
          in_call: !target.direct,
        });
        return;
      }
      const sendRes = await this._signaling.sendChatMessage(
        target.id,
        null,
        null,
        mediaReference,
        Boolean(target.direct),
        encrypted
      );
      if (target.direct && !target.room) {
        const extra = caCleanChatExtra(payload);
        if (extra.edit || extra.del || extra.react || extra.pin) {
          this._signaling.saveDirectChatMeta(target.id, extra, 'me').catch(() => {});
        } else if (payload.text || payload.image || payload.media) {
          const entry = this._isDirectChatE2ee(target.id)
            ? {
                mid: payload.mid || null,
                ts: Date.now(),
                is_me: true,
                sender_id: this._stationId,
                sender_name: 'Ich',
                target_id: target.id,
                encrypted,
              }
            : {
                mid: payload.mid || null,
                ts: Date.now(),
                is_me: true,
                sender_name: 'Ich',
                text: payload.text || null,
                image: payload.image || null,
                media: mediaReference || payload.media || null,
                via: payload.via || null,
                reply: payload.reply || null,
                fwd: Boolean(payload.fwd),
                secure: true,
              };
          this._signaling.saveDirectChatEntry(target.id, entry).catch(() => {});
        }
      }
      return sendRes;
    }
    if (this._isConference && this._signaling) {
      const extra = caCleanChatExtra(payload);
      return this._signaling.sendChatMessage('all', payload.text, payload.image, mediaReference, false, null, Object.keys(extra).length ? extra : null);
    }
    if (this._call && this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('CHAT', {
        text: payload.text,
        image: payload.image,
        media: mediaReference,
        timestamp: Date.now(),
        in_call: true,
      });
      return;
    }
    if (!this._signaling) throw new Error(caT('Chat-Verbindung ist nicht bereit.'));
    return this._signaling.sendChatMessage(target.id, payload.text, payload.image, mediaReference);
  }

  async _receiveChatMessage(event) {
    if (!this._chat) this._initChat();
    const direct = Boolean(event.direct);
    const threadId = direct
      ? String(event.sender_id || 'room_partner')
      : (this._isConference ? 'all' : (this._call ? this._call.peerId : String(event.sender_id || 'room_partner')));
    const station = (this._stations || []).find((item) => item.station_id === event.sender_id);
    const senderName = event.sender_name
      || (station && station.name)
      || (this._call && this._call.peerId === event.sender_id ? this._call.peerName : null)
      || (event.sender_id === 'room_partner' ? (this._roomName || caT('Kumpel (Raum)')) : caT('Partner'));
    let text = event.text;
    let image = event.image;
    let media = event.media ? { ...event.media } : null;
    let contentKey = null;
    let sealed = null;
    try {
      if (event.encrypted) {
        if (!this._chatCrypto) throw new Error(caT('Verschlüsselungsmodul fehlt.'));
        const opened = await this._chatCrypto.open(
          event.encrypted,
          event.sender_id === 'room_partner' ? 'room_partner' : this._stationId,
          event.sender_id === 'room_partner' ? null : (station && station.public_key)
        );
        contentKey = opened.contentKey;
        sealed = opened.payload;
        text = opened.payload.text || null;
        image = opened.payload.image || null;
        media = opened.payload.media
          ? { ...(event.media || {}), ...opened.payload.media }
          : null;
      }
      // Extras ride inside the sealed payload, in the conference beside it (v2.50.0)
      const extra = caCleanChatExtra(event.encrypted ? sealed : event.meta);
      const who = String(event.sender_id || senderName);
      if (extra.react) {
        if (this._chat.applyReaction(threadId, extra.react.mid, who, extra.react.emoji)) this._updateChatList();
        if (direct && event.sender_id !== 'room_partner' && this._signaling) {
          this._signaling.saveDirectChatMeta(threadId, { react: extra.react }, who).catch(() => {});
        }
        return;
      }
      if (extra.act) {
        this._setChatActivity(threadId, who, senderName, extra.act);
        return;
      }
      // Stage 2 (v2.52.0): only the original sender may change their message
      if (extra.edit) {
        if (this._chat.applyEdit(threadId, extra.edit.mid, who, extra.edit.text)) this._updateChatList();
        if (direct && event.sender_id !== 'room_partner' && this._signaling) {
          this._signaling.saveDirectChatMeta(threadId, { edit: extra.edit }, who).catch(() => {});
        }
        return;
      }
      if (extra.del) {
        if (this._chat.applyDelete(threadId, extra.del.mid, who)) this._updateChatList();
        if (direct && event.sender_id !== 'room_partner' && this._signaling) {
          this._signaling.saveDirectChatMeta(threadId, { del: extra.del }, who).catch(() => {});
        }
        return;
      }
      if (extra.pin) {
        this._chat.setPin(threadId, extra.pin.mid || null);
        this._updateChatList();
        if (direct && event.sender_id !== 'room_partner' && this._signaling) {
          this._signaling.saveDirectChatMeta(threadId, { pin: extra.pin }, who).catch(() => {});
        }
        return;
      }
      // Something from a newer version we do not know: no empty bubble
      if (!text && !image && !media) return;
      this._setChatActivity(threadId, who, senderName, 'idle');
      const message = this._chat.addMessage(
        senderName,
        text,
        image,
        false,
        event.platform || 'intercom',
        media,
        threadId,
        { mid: extra.mid, via: extra.via, reply: extra.reply, fwd: extra.fwd, secure: Boolean(event.encrypted), from: who }
      );
      if (message && contentKey) message.contentKey = contentKey;
      if (event.media && message) this._resolveChatMedia(message);
      if (direct && event.sender_id !== 'room_partner' && this._signaling) {
        const entry = this._isDirectChatE2ee(threadId) && event.encrypted
          ? {
              mid: extra.mid || null,
              ts: event.timestamp || Date.now(),
              is_me: false,
              sender_id: who,
              sender_name: senderName,
              target_id: this._stationId,
              encrypted: event.encrypted,
            }
          : {
              mid: extra.mid || null,
              ts: event.timestamp || Date.now(),
              is_me: false,
              sender_name: senderName,
              text: text || null,
              image: image || null,
              media: event.media || media || null,
              via: extra.via || null,
              reply: extra.reply || null,
              fwd: Boolean(extra.fwd),
              secure: Boolean(event.encrypted),
            };
        this._signaling.saveDirectChatEntry(threadId, entry).catch(() => {});
      }
      this._updateChatList();
      this._noteIncomingChat(threadId, senderName, caChatDisplayText(message));
    } catch (err) {
      console.warn('[ChatAssistant] Encrypted chat could not be opened:', err);
      caToast(this.shadowRoot, caT('Eine verschlüsselte Nachricht konnte nicht geöffnet werden.'), 'error', 7000);
    }
  }

  async _resolveChatMedia(message) {
    const md = message && message.media;
    if (!md) return;
    try {
      if (md.data) {
        let blob = caBase64ToBlob(md.data, md.mime);
        if (message.contentKey && md.iv) {
          blob = await this._chatCrypto.decryptBlob(message.contentKey, blob, md.iv);
        }
        md.src = URL.createObjectURL(new Blob([blob], { type: md.mime }));
        delete md.data;
      } else if (md.id) {
        const path = `/api/chatassistant/call_media/${md.id}`;
        if (message.contentKey && md.iv) {
          const response = await this._hass.fetchWithAuth(path);
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const plain = await this._chatCrypto.decryptBlob(
            message.contentKey,
            await response.blob(),
            md.iv
          );
          md.src = URL.createObjectURL(new Blob([plain], { type: md.mime }));
        } else {
          await this._signChatMedia(md, path);
        }
      }
    } catch (err) {
      console.warn('[ChatAssistant] Media not available:', err);
      md.error = true;
    }
    this._updateChatList();
  }

  async _signChatMedia(md, path) {
    const urls = caSignedUrls(this._hass);
    urls.watch(this._onChatUrlsReset ||= (ready) => this._renewChatMedia(ready));
    const until = Date.now() + 86400 * 1000;
    md.src = await urls.get(this._hass, path, 86400);
    md.until ||= until;
  }

  // New signatures for media in the chat after the connection was lost
  async _renewChatMedia(ready) {
    const signed = [...(this._chat?._threads.values() || [])].flat()
      .map((message) => message.media).filter((md) => md?.id && md.until > Date.now());
    if (!signed.length) return;
    for (const md of signed) md.src = '';
    if (!ready) return;
    await Promise.all(signed.map(async (md) => {
      try {
        await this._signChatMedia(md, `/api/chatassistant/call_media/${md.id}`);
      } catch (err) {
        console.warn('[ChatAssistant] Media not available:', err);
        md.error = true;
      }
    }));
    this._updateChatList();
  }

  _callVoiceBtnHtml() {
    const rec = this._callRec;
    const label = rec ? caT('Aufnahme beenden und senden') : caT('Sprachnachricht aufnehmen');
    return `<button type="button" id="btnVoice" class="chat-round main ${rec ? 'rec' : ''}" title="${label}" aria-label="${label}" aria-pressed="${!!rec}"><ha-icon icon="mdi:${rec ? 'stop' : 'microphone'}"></ha-icon>${rec ? '<span class="rec-clock" id="recClock">0:00</span>' : ''}</button>`;
  }

  _swapVoiceBtn() {
    const meter = this.shadowRoot.getElementById('callVoiceMeter');
    if (meter) meter.hidden = !this._callRec;
    const old = this.shadowRoot.getElementById('btnVoice');
    if (!old) return;
    old.outerHTML = this._callVoiceBtnHtml();
    const btn = this.shadowRoot.getElementById('btnVoice');
    if (btn) btn.onclick = () => this._toggleCallVoice();
    this._syncChatSendState();
  }

  async _toggleCallVoice() {
    if (this._callRec) {
      this._stopCallVoice(false);
      return;
    }
    if (!(window.MediaRecorder && navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) {
      caToast(this.shadowRoot, caT('Dieser Browser kann keine Sprachnachrichten aufnehmen.'), 'error');
      return;
    }
    const targetId = this._chatTarget()?.id;
    let stream;
    try {
      stream = await caCapture({ audio: true });
    } catch (err) {
      caToast(this.shadowRoot, caT('Kein Zugriff aufs Mikrofon.'), 'error');
      return;
    }
    if (this._callRec || this._chatTarget()?.id !== targetId) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    let recording;
    try {
      recording = caVoiceRecorder(stream, this._hass);
    } catch (err) {
      stream.getTracks().forEach((t) => t.stop());
      caToast(this.shadowRoot, caT('Aufnahme konnte nicht gestartet werden.'), 'error');
      return;
    }
    const { recorder, type } = recording;
    const rec = { recorder, stream, chunks: [], start: performance.now(), cancel: false };
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      if (this._callRec === rec) this._callRec = null;
      this._sendChatActivity('idle');
      this._swapVoiceBtn();
      const duration = (performance.now() - rec.start) / 1000;
      if (rec.cancel || this._chatTarget()?.id !== targetId || duration < 0.8 || !rec.chunks.length) return;
      const mime = (recorder.mimeType || type || 'audio/webm').split(';')[0];
      this._sendChatMedia(new Blob(rec.chunks, { type: mime }), { voice: true, duration: Math.round(duration * 10) / 10 });
    };
    this._callRec = rec;
    this._swapVoiceBtn();
    const started = caTrackVoice(rec, this._hass, () => this._callMediaLimit(), CA_CALL_VOICE_MAX_S, (sec, html) => {
      this._sendChatActivity('speaking');
      const clock = this.shadowRoot.getElementById('recClock');
      if (clock) clock.textContent = caVoiceTime(sec);
      const meter = this.shadowRoot.getElementById('callVoiceMeter');
      if (meter) { meter.hidden = false; meter.innerHTML = html; }
    }, () => this._stopCallVoice(false));
    if (!started) caToast(this.shadowRoot, caT('Aufnahme konnte nicht gestartet werden.'), 'error');
  }

