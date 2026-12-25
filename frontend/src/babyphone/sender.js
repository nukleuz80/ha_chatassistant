import { caCapture } from '../audio/capture.js';
import { CaCryMonitor, CaMusicCheck, CaNoiseDetector, caSoundNames } from './detection.js';
import { caBattery } from './devices.js';
import { caBabyRoom, caClimate } from './night-settings.js';
import { CaNightLamp } from './room.js';
import { CaBabyScreensaver, caNightHtml } from './screensaver.js';
import { caEchoEnabled } from './sleep-music.js';
import { caSoundLevel } from './sound-level.js';
import { caCameraTilesHtml } from '../camera/common.js';
import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';

export class CaBabyphoneSender {
  listen() {
    if (this.connection === this.card._hass.connection) return;
    this.connection?.removeEventListener('disconnected', this.disconnect);
    this.connection = this.card._hass.connection;
    this.connection.addEventListener('disconnected', this.disconnect);
  }

  open(session, html) {
    this.session = session;
    this.listen();
    window.addEventListener('pagehide', this.hide);
    session.panel = this.panel(html, () => {
      if (this.session === session) this.close();
    }, session.source ? { title: this.name(session.source) } : { sender: true, title: this.card._stationName });
    return session.panel;
  }

  actions(tiles) {
    return `<div class="ca-camera-actions">${caCameraTilesHtml(tiles)}</div>`;
  }

  tile(attributes, icon, label, look = '') {
    return `<label><button type="button" class="ca-quick-tile${look}" ${attributes} aria-label="${label}">
      <ha-icon icon="mdi:${icon}" aria-hidden="true"></ha-icon></button><span>${label}</span></label>`;
  }

  ratings() {
    return this.actions(this.tile('data-yes', 'check', caT('Stimmt')) +
      this.tile('data-no', 'close', caT('Fehlalarm')));
  }

  bindRatings(panel, { source, token, alert_id }, done) {
    const rate = async label => {
      try {
        if (!await this.send('feedback', { source, token, alert_id, label })) throw Error();
        done();
      } catch { this.error(); }
    };
    panel.querySelector('[data-yes]').onclick = () => rate(true);
    panel.querySelector('[data-no]').onclick = () => rate(false);
  }

  missed(session) {
    if (session.missed) return;
    const button = session.missed = session.panel.querySelector('[data-missed]');
    button.hidden = false;
    button.onclick = async () => {
      const { token, source } = session;
      try {
        if (!await this.send('missed', { token, source: source || this.card._stationId })) throw Error();
        button.disabled = true;
        setTimeout(() => { button.disabled = false; }, 10000);
      } catch { this.error(); }
    };
  }

  async capture(session) {
    try {
      // 'all' also removes sound from other apps. Older browsers read it as true.
      return await caCapture({
        audio: { echoCancellation: (this.night.music || this.night.musicSaver) && 'all', noiseSuppression: false, autoGainControl: false, channelCount: 1 },
        video: true,
      });
    } catch (error) {
      if (error.name !== 'OverconstrainedError' || this.session !== session) throw error;
      session.fallback = error.name;
      return caCapture({ audio: true, video: true });
    }
  }

  async enableEcho(s, analyser) {
    const old = s.stream.getAudioTracks()[0];
    const constraints = { ...old.getConstraints(), echoCancellation: { exact: true } };
    try {
      await old.applyConstraints(constraints);
    } catch (error) {
      if (error.name !== 'OverconstrainedError') throw error;
    }
    if (this.session !== s || caEchoEnabled(old)) return;

    // Chromium can require a new track for AEC. Keep the current mic live
    // until the very same device is open and confirms cancellation.
    const deviceId = old.getSettings().deviceId;
    if (!deviceId) throw Error();
    const stream = await caCapture({
      audio: { ...constraints, deviceId: { exact: deviceId } },
    });
    const track = stream.getAudioTracks()[0];
    try {
      if (this.session !== s || !caEchoEnabled(track)) throw Error();
      const input = s.context.createMediaStreamSource(stream);
      input.connect(analyser);
      if (s.cry.connected && !s.cry.closed) input.connect(s.cry.pcm);
      this.replaceLocalTrack(s, old, track);
      s.input.disconnect();
      s.input = input;
    } catch (error) {
      track?.stop();
      throw error;
    }
  }

  replaceLocalTrack(s, old, track) {
    this.observeLocalTrack(s, track);
    s.stream.removeTrack(old);
    s.stream.addTrack(track);
    old.stop();
    for (const [peer, pc] of this.peers) {
      const sender = pc.getSenders().find(item => item.track === old);
      sender?.replaceTrack(track).catch(() => {
        if (this.peers.get(peer) !== pc) return;
        const video = pc.getSenders().some(item => item.track?.kind === 'video');
        void this.event({ action: 'watch', token: s.token, peer, video });
      });
    }
  }

  cameraStatus(running) {
    return running ? caT('🟢 Kamera und Mikrofon aktiv')
      : caT('🟢 Kamera und Mikrofon aktiv · Geräuscherkennung pausiert');
  }

  microphoneStatus(session) {
    const settings = session.stream.getAudioTracks()[0]?.getSettings?.() ?? {};
    // Safari reports only some of these. Leave out what the browser does not tell.
    const values = [
      ['echoCancellation', caT('Echounterdrückung')], ['noiseSuppression', caT('Rauschunterdrückung')],
      ['autoGainControl', caT('Automatische Lautstärke')],
    ].filter(([key]) => settings[key] != null)
      .map(([key, label]) => label + ': ' + (settings[key] ? caT('An') : caT('Aus')));
    if (settings.channelCount) values.push(caT('Kanäle') + ': ' + settings.channelCount);
    if (session.fallback) values.unshift(caT('Standardmikrofoneinstellungen') + ' (' + session.fallback + ')');
    return values.length ? caT('Mikrofon') + ' – ' + values.join(' · ') : '';
  }

  observeLocalTrack(s, track) {
    const changed = () => console.info('[Babyphone] track', track.kind, track.readyState, track.muted);
    track.onmute = track.onunmute = changed;
    track.onended = () => { changed(); this.fail(s); };
    changed();
  }

  eye(open) {
    return `<ha-icon icon="mdi:${open ? 'eye' : 'eye-off'}" aria-hidden="true"></ha-icon>`;
  }

  async preview(s) {
    const video = s.panel.querySelector('[data-preview]');
    video.muted = true;
    // The frame follows the camera, so a portrait picture has no black bars.
    video.onresize = () => {
      if (video.videoWidth) video.parentElement.style.setProperty('--ratio', video.videoWidth / video.videoHeight);
    };
    video.srcObject = s.stream;
    const toggle = s.panel.querySelector('[data-toggle]');
    toggle.onclick = () => {
      video.hidden = !video.hidden;
      toggle.ariaPressed = String(!video.hidden);
      toggle.innerHTML = this.eye(!video.hidden);
    };
    const select = s.panel.querySelector('[data-camera]');
    let cameras;
    try {
      cameras = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
    } catch { return; }
    if (this.session !== s || cameras.length < 2) return;
    cameras.forEach((camera, i) => select.add(new Option(camera.label || caT('Kamera') + ' ' + (i + 1), camera.deviceId)));
    select.value = s.stream.getVideoTracks()[0].getSettings().deviceId;
    select.hidden = false;
    select.onchange = async () => {
      select.disabled = true;
      const old = s.stream.getVideoTracks()[0];
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { deviceId: { exact: select.value } } });
        const track = stream.getVideoTracks()[0];
        if (this.session !== s) return track.stop();
        this.replaceLocalTrack(s, old, track);
      } catch {
        if (this.session === s) {
          select.value = old.getSettings().deviceId;
          this.error();
        }
      } finally { select.disabled = false; }
    };
  }

  async start(options, context) {
    if (this.session) {
      void context?.close();
      if (options.token && options.token !== this.session.token) {
        await this.send('stop', { token: options.token, failed: true }).catch(() => this.error());
      }
      return;
    }
    if (!options.token && !globalThis.crypto?.randomUUID) return this.error();
    const token = options.token || crypto.randomUUID();
    const session = { token, card: this.card, confirmations: new Map() };
    const d = this.open(session, `
      <div class="doorbell-media" data-phase="live">
        <video class="doorbell-player" data-preview autoplay muted playsinline aria-label="${caT('Vorschau')}"></video>
        <div class="baby-off"><ha-icon icon="mdi:weather-night" aria-hidden="true"></ha-icon>${caT('Vorschau aus')}</div>
        <div class="baby-media-tools">
          <select hidden data-camera aria-label="${caT('Kamera wechseln')}"></select>
          <button type="button" data-toggle aria-pressed="true" aria-label="${caT('Vorschau')}">${this.eye(true)}</button>
        </div>
      </div>
      <div class="baby-body">
        <p data-state role="status">${caT('Kamera und Mikrofon werden angefordert …')}</p>
        <button type="button" class="doorbell-btn" data-resume hidden>${caT('Geräuscherkennung aktivieren')}</button>
        <div class="baby-hearing" data-hearing hidden>
          <ha-icon icon="mdi:microphone" aria-hidden="true"></ha-icon>
          <progress max="100" value="0" data-level aria-label="${caT('Mikrofonpegel')}"></progress>
        </div>
        <div class="baby-chips" data-info role="status"></div>
        <p data-dismissed role="status"></p>
        <p data-talking role="status"></p>
        <audio data-voice></audio>
        <p data-training role="status"></p>
        <div data-rating></div>
        <p data-music-status role="status"></p>
        <p data-climate role="status"></p>
        <div data-confirmations aria-live="polite"></div>
        <div class="baby-devices" data-viewers></div>
        <details><summary>${caT('Technische Details')}</summary><p data-engine></p>
          <p data-mic></p></details>
      </div>
      <div class="sender-actions">${this.actions(this.tile('data-dark', 'theme-light-dark', caT('Dunkel')) +
        this.tile('data-saver disabled', 'weather-night', caT('Bildschirmschoner').replace('schirms', 'schirm\u00ads')) +
        this.tile('data-missed hidden', 'baby-face-outline', caT('Weinen übersehen')) +
        this.tile('data-close', 'stop', caT('Stoppen'), ' baby-stop'))}</div>
      ${caNightHtml(this.night)}`);
    d.querySelector('[data-dark]').onclick = () => d.classList.toggle('dark');
    d.classList.toggle('dark', options.dark);
    try {
      const ctx = session.context = context ?? new AudioContext();
      if (ctx.state === 'suspended') {
        void ctx.resume().catch(() => { /* offer manual activation below */ });
      }
      if (!options.token && !await this.send('start', { ...options, token })) throw Error();
      if (this.session !== session) return;
      const stream = await this.capture(session);
      if (this.session !== session) {
        stream.getTracks().forEach(t => t.stop());
        return;
      }
      session.stream = stream;
      void this.preview(session);
      for (const track of stream.getTracks()) {
        this.observeLocalTrack(session, track);
      }
      const analyser = ctx.createAnalyser();
      session.input = ctx.createMediaStreamSource(stream);
      session.input.connect(analyser);
      // Safari needs a connected output. Never feed microphone sound back.
      const mute = ctx.createGain();
      mute.gain.value = 0;
      analyser.connect(mute).connect(ctx.destination);
      const samples = new Float32Array(analyser.fftSize);
      const detect = options.detect ?? ['baby'];
      const detector = new CaNoiseDetector({ ...options, ...options.profiles?.baby });
      const status = d.querySelector('p');
      const pill = d.querySelector('[data-pill]');
      const resume = d.querySelector('[data-resume]');
      resume.onclick = () => ctx.resume().catch(() => this.error());
      const mic = d.querySelector('[data-mic]');
      mic.textContent = this.microphoneStatus(session);
      session.enableEcho = async () => {
        await this.enableEcho(session, analyser);
        mic.textContent = this.microphoneStatus(session);
      };
      const hearing = d.querySelector('[data-hearing]');
      const level = d.querySelector('[data-level]');
      session.meter = rms => { level.value = caSoundLevel(rms); };
      let lastPaused = ctx.state !== 'running';
      const engine = d.querySelector('[data-engine]');
      let model = 'loading';
      const showModel = () => {
        const paused = ctx.state !== 'running';
        (engine.dataset ??= {}).engine = paused && model === 'on' ? 'paused' : model;
        engine.textContent = model === 'loading' ? caT('Erkennungsmodell lädt …')
          : model === 'off' ? caT('Erkennungsmodell nicht verfügbar')
          : paused ? caT('Erkennungsmodell pausiert (YAMNet)') : caT('Erkennungsmodell läuft (YAMNet)');
      };
      const updateStatus = () => {
        const paused = ctx.state !== 'running';
        showModel();
        session.saver?.setRunning(!paused);
        resume.hidden = !paused;
        hearing.hidden = paused;
        status.textContent = this.cameraStatus(!paused);
        // The pill already says it. Screen readers still get the full sentence.
        (status.dataset ??= {}).state = paused ? 'paused' : 'ok';
        pill.textContent = paused ? caT('Pausiert') : caT('Aktiv');
        (pill.dataset ??= {}).pill = paused ? 'paused' : 'on';
        if (paused !== lastPaused) {
          lastPaused = paused;
          void this.reportDetection(session, paused);
        }
      };
      updateStatus();
      const ready = await this.send('ready', { token, paused: lastPaused });
      if (!ready) return this.fail(session);
      session.speaker = ready.speaker;
      if (this.session !== session) return;
      ctx.onstatechange = updateStatus;
      updateStatus(); // The context may have changed while waiting for HA.
      this.remember(token);
      // A start by a Home Assistant action is not this device's own choice.
      if (!options.token) this.saveStart(options);
      const info = d.querySelector('[data-info]');
      info.textContent = caT('Lokale Geräuscherkennung lädt …');
      const report = evidence => {
        if (evidence.trigger === 'yamnet' && !evidence.profile) session.saver?.music.duck();
        void this.report(session, evidence, detector);
      };
      const dismissed = d.querySelector('[data-dismissed]');
      session.check = new CaMusicCheck(session, report, evidence => {
        console.info('[Babyphone] own music, no alarm', evidence);
        dismissed.textContent = caT('{0}: Kein Alarm, es war die eigene Musik.', new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
      });
      const hear = (...args) => session.check.hear(...args);
      session.cry = new CaCryMonitor(session, options, hear, mode => {
        model = mode === 'yamnet' ? 'on' : 'off';
        showModel();
        if (mode === 'yamnet') {
          info.innerHTML = detect.map(id => `<span>${caEscape(caT(caSoundNames[id]))}</span>`).join('');
          return;
        }
        info.textContent = caT('Geräuscherkennung nicht verfügbar.');
        if (!detect.includes('baby')) return;
        info.textContent += ' ' + caT('Nur Babyphone-Lautstärkealarm aktiv.');
        session.timer = setInterval(() => {
          if (ctx.state !== 'running') return;
          analyser.getFloatTimeDomainData(samples);
          const now = performance.now();
          if (now < session.talking) {
            detector.since = null;
            return session.meter(detector.rms(samples));
          }
          const heard = detector.sample(samples, now);
          session.meter(detector.rms(samples));
          session.check.window(now - 100, key => key === 'level' ? detector.loud(samples) : undefined, 3);
          if (heard) hear({ trigger: 'level' }, detector.rms(samples), () => { detector.next = 0; });
        }, 100);
      });
      session.training = d.querySelector('[data-training]');
      session.rating = d.querySelector('[data-rating]');
      void session.cry.start();
      session.saver = new CaBabyScreensaver(session, this.night, () => this.saveNight(),
        state => this.send('music_state', { token, state }));
      session.lamp = new CaNightLamp(d, data => this.send('lamp', { token, ...data }));
      if (detect.includes('baby')) this.send('weights', { token }).then(result => {
        if (!result || this.session !== session) return;
        session.cry.update(result.weights);
        this.missed(session);
      }).catch(() => { /* Keep the bundled head on older backends. */ });
      this.wake(session);
      if (globalThis.navigator?.getBattery || this.night.batterySensor) {
        session.batteryTimer = setInterval(() => this.reportBattery(session), 30000);
        void this.reportBattery(session);
      }
      void this.shareRoom(session);
    } catch { this.fail(session); }
  }

  // The choice stays on this device, so every start and reconnect sends it again.
  async shareRoom(s, delay = 2000) {
    const room = caBabyRoom(this.night);
    if (this.session !== s || !Object.keys(room).length) return;
    let shared;
    try { shared = await this.send('room', { token: s.token, room }); } catch (error) {
      // An older Home Assistant part does not know the command.
      if (error?.code !== 'invalid_format') {
        s.roomRetry = setTimeout(() => this.shareRoom(s, Math.min(60000, delay * 2)), delay);
        return;
      }
    }
    if (!shared && this.session === s) {
      s.panel.querySelector('[data-climate]').textContent =
        caT('Nachtlicht und Raumklima sind nicht verfügbar. Bitte Auswahl und Rechte dieses Benutzers prüfen.');
    }
  }

  showRoom(s, room) {
    const { temperature, humidity, issue } = caClimate(room);
    const values = [temperature, humidity].filter(Boolean).join(' · ');
    s.panel.querySelector('[data-climate]').textContent = [values, issue].filter(Boolean).join('. ');
    s.panel.querySelector('.sky [data-values]').textContent = [values, issue].filter(Boolean).join('\n');
    s.lamp?.showLamp(room?.lamp);
  }

  async reportBattery(s) {
    const battery = await caBattery(this.card._hass, this.night.batterySensor);
    const key = JSON.stringify(battery);
    if (this.session !== s || key === (s.battery ?? 'null')) return;
    try {
      if (await this.send('battery', { token: s.token, battery })) s.battery = key;
    } catch { /* The next check sends it again. */ }
  }

  showBattery(s, battery) {
    s.power.hidden = !battery;
    if (!battery) return;
    // Announce the reason once, not every percent.
    const reason = battery.low ? caT('Akku des Babyphones fast leer. Bitte das Ladegerät prüfen.')
      : caT('Babyphone läuft auf Akku. Bitte ans Ladegerät anschließen.');
    const alert = s.power.querySelector('[role=alert]');
    if (alert.textContent !== reason) alert.textContent = reason;
    s.power.querySelector('small').textContent = caT('Akku') + ' · ' + battery.level + ' %';
  }

  wake(s) {
    if (!globalThis.navigator?.wakeLock || s.awake === false || this.session !== s || s.requestingLock ||
        (s.lock && !s.lock.released) || globalThis.document?.hidden) return;
    s.requestingLock = true;
    navigator.wakeLock.request('screen').then(lock => {
      if (this.session === s && s.awake !== false) s.lock = lock;
      else lock.release();
    }).catch(() => { /* screen wake lock is optional */ })
      .finally(() => { s.requestingLock = false; });
  }

  async reportDetection(s, paused, delay = 1000) {
    clearTimeout(s.detectionRetry);
    const attempt = s.detectionAttempt = {};
    try {
      if (await this.send('ready', { token: s.token, paused })) return;
    } catch { /* Retry only the latest state without interrupting WebRTC. */ }
    if (this.session !== s || s.detectionAttempt !== attempt) return;
    s.detectionRetry = setTimeout(() =>
      this.reportDetection(s, paused, Math.min(16000, delay * 2)), delay);
  }

  async report(s, evidence, detector, delay = 1000) {
    if (this.session !== s) return;
    // Keep at most one retry per sound, independent of capture and WebRTC.
    const profile = evidence.profile ?? 'baby';
    const pending = s.reports ??= new Map();
    const previous = pending.get(profile);
    if (previous) clearTimeout(previous.timer);
    const attempt = {};
    pending.set(profile, attempt);
    const current = () => this.session === s && pending.get(profile) === attempt;
    try {
      const result = await this.send('noise', { token: s.token, ...evidence });
      if (!current()) return;
      if (result) {
        pending.delete(profile);
        if (result === 'unconfirmed') {
          detector.next = performance.now() + 1000;
          const entry = s.cry.profiles.entries.find(item => item.profile === profile);
          if (entry) entry.refresh = detector.next;
        }
        return;
      }
      // A rejected detection alone does not invalidate the capture.
      const valid = await this.send('resume', { token: s.token, probe: true });
      if (current() && valid === false) return this.fail(s);
    } catch { /* Retry temporary transport and provider errors. */ }
    if (current()) attempt.timer = setTimeout(() =>
      this.report(s, evidence, detector, Math.min(16000, delay * 2)), delay);
  }
}

