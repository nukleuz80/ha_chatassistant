import { caCapture } from '../audio/capture.js';
import { caPlaybackSession } from '../audio/playback-session.js';
import { caRingtonePref } from '../audio/ringtones.js';
import { caSoundNames } from './detection.js';
import { caBabyStart } from './devices.js';
import { caShowBabyMedia } from './lock-screen.js';
import { caMonitorDescription } from './media-helpers.js';
import { CaBabyRemote, caBabyRemoteHtml } from './remote.js';
import { CaBabyRoom, caBabyRoomHtml } from './room.js';
import { caSoundLevel } from './sound-level.js';
import { CaBabyZoom, caBabyZoomHtml } from './zoom.js';
import { caCameraStatusHtml } from '../camera/common.js';
import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';

export class CaBabyphoneViewer {
  watch(source, token, remembered = false) {
    if (this.session) return;
    const s = { source, token, remembered, delay: 1000, muted: false };
    const d = this.open(s, `
      <div data-outage hidden>
        <div role="alert">${caT('Babyphone getrennt! Bitte sofort nachsehen.')}</div>
        <button type="button" class="doorbell-btn" data-ack>${caT('Warnton quittieren')}</button>
      </div>
      <p class="baby-body" data-paused role="alert" hidden>${caT('Geräuscherkennung pausiert')}</p>
      <div class="baby-power" data-power hidden>
        <ha-icon icon="mdi:battery-alert-variant-outline" aria-hidden="true"></ha-icon>
        <div><span role="alert"></span><small></small></div>
      </div>
      <audio autoplay></audio>
      <div class="doorbell-media" hidden>
        <video class="doorbell-player" autoplay playsinline></video>
        ${caCameraStatusHtml()}
        ${caBabyZoomHtml()}
      </div>
      <div class="baby-body baby-talk" hidden data-talk-box>
        <button type="button" class="doorbell-btn" data-talk>
          <ha-icon icon="mdi:microphone" aria-hidden="true"></ha-icon><span>${caT('Zum Sprechen gedrückt halten')}</span></button>
        <p data-talk-status role="status"></p>
      </div>
      <div class="baby-body baby-hearing" data-hearing hidden>
        <ha-icon icon="mdi:baby-face-outline" aria-hidden="true"></ha-icon>
        <progress max="100" value="0" data-level aria-label="${caT('Pegel im Kinderzimmer')}"></progress>
      </div>
      ${this.actions(this.tile('data-sound aria-pressed="false" disabled', 'volume-off', caT('Ton')) +
        this.tile('data-retry', 'refresh', caT('Neu verbinden')) +
        this.tile('data-missed hidden', 'baby-face-outline', caT('Weinen wurde übersehen')))}
      ${caBabyRoomHtml()}
      ${caBabyRemoteHtml()}
      <div class="baby-body">
        <label><input data-picture type="checkbox" role="switch">${caT('Bild einschalten')}</label>
        <label data-awake-row hidden><input data-awake type="checkbox" role="switch">${caT('Bildschirm anlassen')}</label>
        <label data-push hidden>${caT('Alarm per Mobile-App für diesen Sender')}<select></select></label>
      </div>`);
    s.remote = new CaBabyRemote(d, data => this.send('music_command', { source, token, ...data }));
    s.room = new CaBabyRoom(d, data => this.send('lamp', { source, token, ...data }));
    s.zoom = new CaBabyZoom(d, () => { if (this.session === s) void this.play(s); });
    this.bindTalk(s, d);
    s.warning = d.querySelector('[data-outage]');
    s.paused = d.querySelector('[data-paused]');
    s.power = d.querySelector('[data-power]');
    s.ack = d.querySelector('[data-ack]');
    s.ack.onclick = () => {
      s.ack.hidden = true;
      clearTimeout(s.warningTimer);
      if (s.ended) this.close(false);
    };
    s.status = d.querySelector('.doorbell-clock');
    s.frame = d.querySelector('.doorbell-media');
    s.overlay = d.querySelector('.doorbell-status-text');
    s.picture = d.querySelector('[data-picture]');
    s.picture.onchange = () => this.connectViewer(s);
    const awake = d.querySelector('[data-awake]');
    d.querySelector('[data-awake-row]').hidden = !globalThis.navigator?.wakeLock;
    s.awake = awake.checked = this.keepAwake;
    awake.onchange = () => {
      s.awake = this.keepAwake = awake.checked;
      try { localStorage.setItem(this.awakeKey, awake.checked ? '1' : '0'); } catch { /* memory only */ }
      if (awake.checked) return this.wake(s);
      s.lock?.release();
      s.lock = null;
    };
    this.wake(s);
    s.play = d.querySelector('.doorbell-play');
    s.media = d.querySelector('audio');
    s.play.onclick = () => this.play(s);
    s.sound = d.querySelector('[data-sound]');
    s.sound.onclick = () => {
      s.muted = s.playing && !s.muted;
      s.media.muted = s.muted || !!s.voice;
      if (!s.muted) return this.play(s);
      caPlaybackSession(false);
      this.playbackState(s, true);
    };
    const phone = d.querySelector('select');
    phone.onchange = async () => {
      phone.disabled = true;
      try {
        if (!await this.send('watch', { source, token, phone: phone.value })) throw Error();
        s.phone = phone.value;
      } catch {
        phone.value = s.phone;
        if (this.session === s) this.error();
      } finally { phone.disabled = false; }
    };
    d.querySelector('[data-retry]').onclick = () => this.connectViewer(s);
    return this.connectViewer(s);
  }

  clearWarning(s) {
    clearTimeout(s.warningTimer);
    s.warningTimer = null;
    s.warnPending = false;
    s.warning.hidden = true;
  }

  viewerStatus(s, text, live = false) {
    // Retries reset the peer timeout, never the outage deadline or acknowledgement.
    if (!s.connected && !s.warnPending) {
      s.warnPending = true;
      s.ack.hidden = false;
      const warn = () => {
        if (this.session !== s || s.connected || s.ack.hidden) return;
        s.warning.hidden = false;
        s.warning.scrollIntoView?.({ block: 'nearest' });
        s.warningTimer = setTimeout(warn, 10000);
        this.card._audioSynth?.playRingChime('classic', true);
      };
      s.warningTimer = setTimeout(warn, 20000);
    }
    s.status.textContent = text;
    s.frame.dataset.phase = live ? 'live' : 'poster';
    s.overlay.textContent = live ? caT('Live') : text;
  }

  playbackState(s, playing) {
    s.playing = playing;
    const active = playing && !s.muted;
    if (active && !s.announced) {
      s.announced = true;
      caShowBabyMedia(this.name(s.source), () => {
        if (this.session === s && !s.muted) void this.play(s);
      });
    }
    s.sound.disabled = !s.media.srcObject;
    s.sound.setAttribute('aria-pressed', String(active));
    s.sound.querySelector('ha-icon').setAttribute('icon', active ? 'mdi:volume-high' : 'mdi:volume-off');
    s.sound.nextElementSibling.textContent = active ? caT('Ton aus') : caT('Ton an');
    s.play.hidden = playing || !s.media.srcObject;
    s.overlay.hidden = !s.play.hidden;
  }

  async play(s) {
    const media = s.media;
    const stream = media.srcObject;
    if (!stream) return;
    if (!s.muted) caPlaybackSession(true);
    try {
      await media.play();
      if (media.srcObject === stream) this.playbackState(s, true);
    } catch {
      if (media.srcObject === stream) this.playbackState(s, false);
    }
  }

  // Hold to talk. Home Assistant hands out the turn and ends it by itself;
  // the microphone is only open while the button is held.
  bindTalk(s, d) {
    s.talkBox = d.querySelector('[data-talk-box]');
    s.talkStatus = d.querySelector('[data-talk-status]');
    s.hearing = d.querySelector('[data-hearing]');
    const button = s.talkButton = d.querySelector('[data-talk]');
    button.onpointerdown = event => {
      if (event.button) return;
      event.preventDefault();
      try { button.setPointerCapture(event.pointerId); } catch { /* the release events below still work */ }
      void this.startTalk(s);
    };
    button.onpointerup = button.onpointercancel = button.onlostpointercapture = button.onblur = () => this.stopTalk(s);
    button.oncontextmenu = event => event.preventDefault(); // long press on touch screens
    button.onkeydown = event => {
      if (event.key !== ' ' && event.key !== 'Enter') return;
      event.preventDefault();
      if (!event.repeat) void this.startTalk(s);
    };
    button.onkeyup = event => {
      if (event.key === ' ' || event.key === 'Enter') this.stopTalk(s);
    };
  }

  canTalk() {
    return !this.noTalk && !!globalThis.navigator?.mediaDevices?.getUserMedia;
  }

  talkState(s, state, text = '') {
    s.talkButton.dataset.state = state;
    s.talkButton.querySelector('span').textContent = state === 'on' ? caT('Du sprichst. Loslassen zum Beenden')
      : state === 'wait' ? caT('Einen Moment …') : caT('Zum Sprechen gedrückt halten');
    s.talkStatus.textContent = text;
    s.hearing.querySelector('ha-icon').setAttribute('icon', state === 'on' ? 'mdi:microphone' : 'mdi:baby-face-outline');
    s.hearing.querySelector('progress').ariaLabel = state === 'on' ? caT('Mikrofonpegel') : caT('Pegel im Kinderzimmer');
  }

  async startTalk(s) {
    if (this.session !== s || s.voice || !s.connected || !s.voiceSender) return;
    const voice = s.voice = { sender: s.voiceSender };
    // Without this, the nursery sends the own voice back with a delay.
    s.media.muted = true;
    this.talkState(s, 'wait');
    try {
      const turn = await this.send('talk', { source: s.source, token: s.token });
      if (s.voice !== voice) return;
      if (turn !== true) {
        return this.stopTalk(s, turn === 'busy' ? caT('Gerade geht es nicht, versuche es gleich noch einmal.') : caT('Sprechen ist gerade nicht möglich.'));
      }
      const stream = await caCapture({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      const [track] = stream.getAudioTracks();
      if (s.voice !== voice) {
        // Released while the browser was still asking.
        track.stop();
        if (this.session === s && s.connected && !s.voice) void this.play(s);
        return;
      }
      voice.track = track;
      track.onended = () => { if (s.voice === voice) this.stopTalk(s); };
      await voice.sender.replaceTrack(track);
      if (s.voice === voice) this.talkState(s, 'on');
    } catch {
      if (s.voice === voice) this.stopTalk(s, caT('Mikrofon nicht verfügbar. Bitte die Freigabe im Browser prüfen.'));
    }
  }

  // Safe to call at any time. The microphone is released before anything else.
  stopTalk(s, text = '', notify = true) {
    const { voice } = s;
    if (!voice) return;
    s.voice = null;
    if (voice.track) {
      voice.track.onended = null;
      voice.track.stop();
      voice.sender.replaceTrack(null).catch(() => { /* the connection is gone */ });
    }
    s.media.muted = s.muted;
    this.talkState(s, 'off', text);
    if (notify) this.send('talk_end', { source: s.source, token: s.token }).catch(() => { /* Home Assistant ends the turn */ });
    if (this.session === s && s.connected) void this.play(s);
  }

  // Levels come from the connection itself, without another audio context.
  watchLevel(s, pc) {
    clearInterval(s.levelTimer);
    s.levelTimer = setInterval(async () => {
      let room, own;
      try {
        (await pc.getStats()).forEach(report => {
          if (report.kind !== 'audio') return;
          if (report.type === 'inbound-rtp') room = report.audioLevel;
          if (report.type === 'media-source') own = report.audioLevel;
        });
      } catch { return; }
      if (this.peers.get(s.source) !== pc) return;
      const level = s.voice ? own : room;
      if (level == null && !s.voice) return; // this browser does not report it
      s.hearing.hidden = false;
      s.hearing.querySelector('progress').value = caSoundLevel(level);
    }, 250);
  }

  // The sending device: play the one voice Home Assistant announced.
  hearTalk(s, { peer, seconds, quiet }) {
    this.endHearTalk(s);
    const track = this.peers.get(peer)?.voiceTrack;
    s.talking = performance.now() + 1000 * (seconds + quiet);
    s.saver?.music.talk?.(true);
    // Only a safety net. Home Assistant says when the turn is over.
    s.talkTimer = setTimeout(() => this.endHearTalk(s), 1000 * (seconds + quiet));
    s.panel.querySelector('[data-talking]').textContent = caT('{0} spricht. Geräuscherkennung kurz pausiert.', this.name(peer));
    const audio = s.voiceOut = s.panel.querySelector('[data-voice]');
    const blocked = () => {
      if (s.voiceOut === audio && this.session === s) {
        this.send('talk_end', { token: s.token }).catch(() => { /* the turn expires */ });
      }
    };
    if (!track) return blocked();
    audio.srcObject = new MediaStream([track]);
    audio.play().catch(blocked);
  }

  endHearTalk(s, quiet = 0) {
    clearTimeout(s.talkTimer);
    if (!s.voiceOut) return;
    s.voiceOut.pause();
    s.voiceOut.srcObject = null;
    s.voiceOut = null;
    s.talking = performance.now() + 1000 * quiet;
    s.saver?.music.talk?.(false);
    s.panel.querySelector('[data-talking]').textContent = '';
  }

  resetViewer(s) {
    this.stopTalk(s);
    s.voiceSender = null;
    clearInterval(s.levelTimer);
    if (s.talkBox) s.talkBox.hidden = s.hearing.hidden = true;
    clearTimeout(s.retry);
    clearTimeout(s.timeout);
    clearTimeout(s.noImage);
    s.noImage = null;
    s.attempt = null;
    s.connected = false;
    this.drop(s.source);
    this.showBattery(s, null);
    s.room?.hide();
    s.remote?.hide(); // the server repeats the state on every connection
    s.media.onplaying = s.media.onpause = null;
    s.media.srcObject = null;
    s.media.onresize = null;
    this.playbackState(s, false);
  }

  async connectViewer(s) {
    if (this.session !== s || s.ended) return;
    this.resetViewer(s);
    if (globalThis.document?.hidden) return; // visibilitychange resumes immediately.
    this.listen();
    const attempt = s.attempt = {};
    const video = !!s.picture.checked;
    s.frame.hidden = !video;
    s.media = s.panel.querySelector(video ? 'video' : 'audio');
    s.media.muted = s.muted;
    s.media.onplaying = () => this.playbackState(s, true);
    s.media.onpause = () => this.playbackState(s, false);
    this.viewerStatus(s, s.offline ? caT('Sender getrennt')
      : s.remembered ? caT('Verbinde wieder …') : caT('Verbinde …'));
    s.timeout = setTimeout(() => this.retry(s), 20000);
    let result;
    try {
      const action = s.remembered ? 'resume' : 'watch';
      const request = { source: s.source, token: s.token, video };
      const talk = this.canTalk();
      try {
        result = await this.send(action, talk ? { ...request, talk } : request);
      } catch (error) {
        // An older Home Assistant part does not know the field. Listening comes first.
        if (!talk || error?.code !== 'invalid_format') throw error;
        this.noTalk = true;
        if (s.attempt !== attempt) return;
        result = await this.send(action, request);
      }
    } catch {
      if (s.attempt === attempt) this.retry(s);
      return;
    }
    if (s.attempt !== attempt) return;
    if (!result) return this.close(false);
    if (result === 'offline') {
      s.offline = true;
      return this.retry(s);
    }
    s.offline = false;
    s.paused.hidden = !result.paused;
    this.showBattery(s, result.battery);
    s.remembered = true;
    this.rememberViewer({ source: s.source, token: s.token });
    const phones = result.phones || [];
    s.panel.querySelector('[data-push]').hidden = !phones.length;
    if (phones.length) {
      const select = s.panel.querySelector('select');
      select.replaceChildren(new Option(caT('Aus'), ''));
      for (const phone of phones) select.add(new Option(phone.name, phone.service));
      select.value = s.phone = phones.find(p => p.selected)?.service || '';
    }
  }

  retry(s) {
    this.resetViewer(s);
    this.viewerStatus(s, s.offline ? caT('Sender getrennt') : caT('Verbinde wieder …'));
    s.retry = setTimeout(() => this.connectViewer(s), s.delay);
    s.delay = Math.min(16000, s.delay * 2);
  }

  checkVideo(s, pc) {
    if (!s.picture.checked || this.peers.get(s.source) !== pc || !s.connected) return;
    const track = s.media.srcObject?.getVideoTracks()[0];
    if (track && !track.muted && track.readyState === 'live' && s.media.videoWidth) {
      clearTimeout(s.noImage);
      s.noImage = null;
      this.viewerStatus(s, caT('Verbunden'), true);
    } else if (s.noImage == null) {
      s.noImage = setTimeout(() => {
        this.viewerStatus(s, caT('Kein Videobild empfangen'));
      }, 5000);
    }
  }

  async logCandidate(pc) {
    try {
      const stats = await pc.getStats();
      stats.forEach(report => {
        if (report.type !== 'transport') return;
        const pair = stats.get(report.selectedCandidatePairId);
        if (pair) console.info('[Babyphone] ICE', stats.get(pair.localCandidateId)?.candidateType,
          stats.get(pair.remoteCandidateId)?.candidateType);
      });
    } catch { /* optional browser diagnostics */ }
  }

  observePeer(s, peer, pc) {
    const update = () => {
      if (this.peers.get(peer) !== pc) return;
      const ice = pc.iceConnectionState;
      const state = pc.connectionState;
      console.info('[Babyphone] ICE', ice, state);
      if ([ice, state].some(value => value === 'failed' || value === 'disconnected')) {
        if (s.source) this.retry(s);
        else this.drop(peer);
        return;
      }
      if (state !== 'connected' && !['connected', 'completed'].includes(ice)) return;
      void this.logCandidate(pc);
      if (!s.source || s.connected) return;
      s.connected = true;
      this.clearWarning(s);
      s.delay = 1000;
      clearTimeout(s.timeout);
      s.status.textContent = caT('Verbunden');
      if (s.talkBox) s.talkBox.hidden = !s.voiceSender;
      if (pc.getStats) this.watchLevel(s, pc);
      this.checkVideo(s, pc);
    };
    pc.oniceconnectionstatechange = pc.onconnectionstatechange = update;
    if (!s.source) return;
    s.media.onresize = () => this.checkVideo(s, pc);
    pc.ontrack = ({ track, streams }) => {
      if (this.peers.get(peer) !== pc) return;
      const changed = () => {
        console.info('[Babyphone] track', track.kind, track.readyState, track.muted);
        this.checkVideo(s, pc);
      };
      track.onmute = track.onunmute = track.onended = changed;
      if (streams[0]) {
        if (s.media.srcObject !== streams[0]) s.media.srcObject = streams[0];
      } else {
        s.media.srcObject ??= new MediaStream();
        s.media.srcObject.addTrack(track);
      }
      changed();
      void this.play(s);
    };
  }

  confirmReceiver(session, { action, peer, ticket, name }) {
    if (!ticket) return;
    const pending = session.confirmations;
    const previous = pending.get(peer);
    if (action === 'cancel_confirm') {
      if (previous?.ticket === ticket) previous.dismiss();
      return;
    }
    if (previous?.ticket === ticket) return;
    previous?.dismiss();
    const row = document.createElement('fieldset');
    row.innerHTML = `<legend>${caEscape(name)}</legend>
      <p>${caT('Dieses Gerät zum ersten Mal für das Babyphone freigeben?')}</p>
      <button type="button" class="doorbell-btn" data-allow>${caT('Freigeben')}</button>
      <button type="button" class="ring-reply" data-decline>${caT('Ablehnen')}</button>`;
    const dismiss = () => {
      if (pending.get(peer)?.ticket !== ticket) return false;
      pending.delete(peer);
      row.remove();
      return true;
    };
    pending.set(peer, { ticket, dismiss });
    row.querySelector('[data-decline]').onclick = dismiss;
    row.querySelector('[data-allow]').onclick = async () => {
      if (this.session !== session || !dismiss()) return;
      try {
        await this.send('watch', { token: session.token, peer, ticket });
      } catch {
        if (this.session === session && !session.saver?.showing) this.error();
      }
    };
    session.panel.querySelector('[data-confirmations]').append(row);
  }

  async event(e) {
    if (e.action === 'restore' && (this.resumeToken || this.pendingStop)) return this.reconnect();
    if (e.action === 'start') return this.start(e);
    if (e.action === 'invite') return this.joinLate(e.source, e.token);
    if (e.action === 'stop') {
      if (this.viewer?.token === e.token) this.rememberViewer(null);
      for (const alert of this.alerts.values()) {
        if (alert.token === e.token) alert.dialog.close();
      }
    }
    if (e.action === 'alert') {
      const key = e.token + '/' + (e.profile ?? 'baby');
      this.card._audioSynth?.playRingChime(caRingtonePref('call'), true);
      this.alerts.get(key)?.dialog.close();
      const reason = e.profile && e.profile !== 'baby'
        ? caT(caSoundNames[e.profile]) + ' · ' + (e.trigger === 'frigate' ? 'Frigate' : 'YAMNet')
        : e.trigger === 'frigate' ? caT('Baby') + ' · ' + caT('Audioalarm (Frigate)')
        : e.trigger === 'yamnet' ? caT('Weinen erkannt (YAMNet)') : caT('Geräusch erkannt (Lautstärke)');
      const d = this.panel(`<p class="baby-body" role="alert">${reason}</p>
        ${e.alert_id ? this.ratings() : ''}
        ${this.session || e.live === false ? '' : `<div class="baby-body">
          <button class="doorbell-btn" data-watch><ha-icon icon="mdi:video"></ha-icon>${caT('Ansehen und hören')}</button>
        </div>`}`, () => {
        if (this.alerts.get(key)?.dialog === d) this.alerts.delete(key);
      }, { title: this.name(e.source) });
      this.alerts.set(key, { token: e.token, dialog: d });
      if (e.alert_id) this.bindRatings(d, e, () => d.close());
      const watch = d.querySelector('[data-watch]');
      if (watch) watch.onclick = () => {
        for (const alert of this.alerts.values()) alert.dialog.close();
        this.watch(e.source, e.token);
      };
      return;
    }
    const session = this.session;
    if (!session || e.token !== session.token) return;
    if (e.action === 'suspend') return this.disconnect();
    if (e.action === 'stop') {
      if (e.failed && session.source) {
        this.resetViewer(session);
        session.ended = true;
        this.viewerStatus(session, caT('Sender getrennt'));
        return;
      }
      this.close(false);
      if (e.failed) this.error();
      return;
    }
    if (!session.source && (e.action === 'confirm' || e.action === 'cancel_confirm')) {
      return this.confirmReceiver(session, e);
    }
    if (e.action === 'talk' && !session.source) return this.hearTalk(session, e);
    if (e.action === 'talk_end') {
      if (!session.source) return this.endHearTalk(session, e.quiet);
      return this.stopTalk(session, e.reason === 'expired' ? caT('Die Zeit ist um. Zum Weitersprechen neu drücken.')
        : e.reason === 'blocked' ? caT('Das Gerät im Kinderzimmer kann gerade keinen Ton abspielen.') : '', false);
    }
    if (e.action === 'music_stopped') return session.saver?.music.stopped?.(e.success);
    if (e.action === 'room' && !session.source) return this.showRoom(session, e.room);
    if (e.action === 'music_command' && !session.source) return session.saver?.control(e);
    if (e.action === 'viewers' && !session.source) {
      void session.saver?.report();
      const list = session.panel.querySelector('[data-viewers]');
      list.innerHTML = e.viewers.length ? `<strong>${caT('Gemerkte Geräte')}</strong>` : '';
      for (const { station, sleeping } of e.viewers) {
        const row = document.createElement('div');
        const name = caEscape(this.name(station));
        row.className = 'baby-device';
        row.innerHTML = `<span class="baby-badge"><ha-icon icon="mdi:cellphone" aria-hidden="true"></ha-icon></span>
          <div>${name}<small>${sleeping ? caT('Schläft') : caT('Verbunden')}</small></div>
          <button type="button" aria-label="${caT('{0} entfernen', name)}" title="${caT('Entfernen')}">
            <ha-icon icon="mdi:close" aria-hidden="true"></ha-icon></button>`;
        row.querySelector('button').onclick = async () => {
          try {
            if (!await this.send('leave', { token: session.token, peer: station })) throw Error();
            this.drop(station);
            const start = caBabyStart(this.card);
            if (!start) return;
            for (const config of [start, ...Object.values(start.profiles)]) {
              if (config.targets) config.targets = config.targets.filter(id => id !== station);
            }
            this.saveStart(start);
          } catch { this.error(); }
        };
        list.append(row);
      }
      return;
    }
    if (e.action === 'learning') return this.missed(session);
    const cry = session.cry;
    if (cry && e.action === 'weights') {
      cry.update(e.weights, e.reset);
      if (e.reset) session.rating.replaceChildren();
      session.training.textContent = e.result === 'rejected'
        ? caT('Prüfung schlechter. Bisherige Gewichte bleiben aktiv.')
        : e.result === 'unavailable' ? caT('Training nicht verfügbar. NumPy fehlt.')
        : e.result === 'insufficient' ? caT('Weitere Rückmeldungen für die Prüfung nötig.') : '';
      return;
    }
    if (cry && e.action === 'snapshot') {
      cry.buffer.snapshot(e.alert_id, cry.alarmAt, cry.duration);
      session.rating.innerHTML = `<p role="alert">${caT('Weinen erkannt (YAMNet)')}</p>${this.ratings()}`;
      this.bindRatings(session.rating, { ...e, source: this.card._stationId },
        () => session.rating.replaceChildren());
      return;
    }
    if (cry && e.action === 'collect') {
      if (e.alert_id) session.rating.replaceChildren();
      const frames = cry.buffer.take(e.alert_id, performance.now()).map(f => Array.from(f));
      if (!frames.length) {
        session.training.textContent = caT('Keine auswertbaren Fenster vorhanden.');
        return;
      }
      try {
        if (!await this.send('examples', { token: e.token, ticket: e.ticket, frames })) throw Error();
      } catch { this.error(); }
      return;
    }
    if (session.source && e.source === session.source) {
      if (e.action === 'detection') {
        session.paused.hidden = !e.paused;
        return;
      }
      if (e.action === 'battery') return this.showBattery(session, e.battery);
      if (e.action === 'music_state') return session.remote.show(e.state);
      if (e.action === 'room') return session.room.show(e.room);
      if (e.action === 'offline') {
        session.offline = true;
        return this.retry(session);
      }
      if (e.action === 'online') {
        session.offline = false;
        return this.connectViewer(session);
      }
    }
    const peer = e.peer;
    if (session.source && session.source !== peer) return;
    if (e.action === 'leave') return this.drop(peer);
    let pc = this.peers.get(peer);
    try {
      if (e.action === 'answer') {
        await pc?.setRemoteDescription({ type: 'answer', sdp: e.sdp });
        return;
      }
      if (e.action !== (session.source ? 'offer' : 'watch')) return;
      if (session.source && !session.attempt) return;
      this.drop(peer);
      pc = undefined;
      // Registration and TURN refresh already apply the configured ice_privacy_mode.
      const iceServers = this.card._webrtc?._iceServers ?? this.card._initialIceServers ?? [];
      pc = new RTCPeerConnection({ iceServers });
      this.peers.set(peer, pc);
      this.observePeer(session, peer, pc);
      if (session.source) {
        session.offline = false;
        await pc.setRemoteDescription({ type: 'offer', sdp: e.sdp });
        if (e.talk) this.offerVoice(session, pc);
        const sdp = await caMonitorDescription(pc, await pc.createAnswer());
        if (this.peers.get(peer) !== pc) return;
        if (!await this.send('answer', { source: peer, token: e.token, sdp })) throw Error();
      } else {
        for (const track of session.stream.getTracks()) {
          if (track.kind === 'video' && e.video === false) continue;
          const both = e.talk && track.kind === 'audio';
          pc.addTransceiver(track, { direction: both ? 'sendrecv' : 'sendonly', streams: [session.stream] });
        }
        if (e.talk) pc.ontrack = ({ track }) => { if (track.kind === 'audio') pc.voiceTrack = track; };
        const sdp = await caMonitorDescription(pc, await pc.createOffer());
        if (this.peers.get(peer) !== pc) return;
        if (!await this.send('offer', { peer, token: e.token, sdp, ...(e.talk ? { talk: true } : {}) })) throw Error();
      }
    } catch {
      if (this.session !== session || this.peers.get(peer) !== pc) return;
      if (session.source) this.retry(session);
      else this.drop(peer);
    }
  }

  // The way back stays silent until the button is held. Never risk the monitor for it.
  offerVoice(s, pc) {
    try {
      const audio = pc.getTransceivers().find(item => item.receiver.track.kind === 'audio');
      audio.direction = 'sendrecv';
      s.voiceSender = audio.sender;
    } catch { s.voiceSender = null; }
  }

  fail(session) {
    if (this.session !== session) return;
    this.close(true, false, true);
    this.error();
  }

  drop(peer) {
    const pc = this.peers.get(peer);
    this.peers.delete(peer);
    pc?.close();
  }

  close(notify = true, preserve = false, failed = false) {
    const s = this.session;
    if (!preserve && !s?.source) {
      this.remember(null);
      this.paused?.close();
      this.paused = null;
    }
    if (!s) return;
    this.session = null;
    if (s.source && !preserve) this.rememberViewer(null);
    this.connection.removeEventListener('disconnected', this.disconnect);
    this.connection = null;
    window.removeEventListener('pagehide', this.hide);
    clearInterval(s.timer);
    clearInterval(s.batteryTimer);
    clearTimeout(s.roomRetry);
    s.lamp?.hide();
    clearTimeout(s.detectionRetry);
    clearTimeout(s.talkTimer);
    s.reports?.forEach(attempt => clearTimeout(attempt.timer));
    if (s.source) {
      this.clearWarning(s);
      this.resetViewer(s);
      s.zoom?.close();
      caPlaybackSession(false);
      if (s.announced) caShowBabyMedia(null);
    }
    for (const peer of this.peers.keys()) this.drop(peer);
    s.stream?.getTracks().forEach(t => t.stop());
    s.cry?.close();
    s.check?.close();
    s.saver?.close(preserve);
    s.input?.disconnect();
    if (s.context) {
      s.context.onstatechange = null;
      s.context.close();
    }
    s.lock?.release();
    s.panel.close();
    if (!notify) return;
    if (!s.source) void this.stopSender(s.token, failed);
    else this.send('leave', { token: s.token, source: s.source })
      .catch(() => { /* Station disconnect also suspends the viewer. */ });
  }
}

