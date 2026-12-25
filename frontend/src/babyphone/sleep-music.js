import { CA_SLEEP_SONGS, caSleepSongs } from './night-settings.js';
import { caAudioItem, caMusicAssistant, caSleepPlayer } from './own-media.js';
import { caT } from '../core/i18n.js';

// Render one seamless loop. No per-note timers or network resources.
function caSleepBuffer(ctx, sound) {
  const rate = 16000;
  const buffer = ctx.createBuffer(1, rate * 16, rate);
  const samples = buffer.getChannelData(0);
  if (sound === 'box') {
    const notes = [0, 7, 12, 9, 4, 7, 2, null, 5, 9, 14, 12, 7, 4, 0];
    notes.forEach((note, beat) => {
      if (note === null) return;
      const pitch = 2 * Math.PI * 330 * 2 ** (note / 12);
      for (let i = 0; i < 2 * rate; i++) {
        const t = i / rate;
        const envelope = Math.min(1, t * 80) * Math.exp(-3.5 * t);
        samples[beat * rate + i] += envelope *
          (0.32 * Math.sin(pitch * t) + 0.06 * Math.sin(2.01 * pitch * t));
      }
    });
  } else {
    // Sum noise at different time scales for a softer, pink spectrum.
    let slow = 0, mid = 0, fast = 0;
    for (let i = 0; i < samples.length; i++) {
      const white = 2 * Math.random() - 1;
      slow = 0.998 * slow + 0.012 * white;
      mid = 0.96 * mid + 0.045 * white;
      fast = 0.7 * fast + 0.12 * white;
      const t = i / rate;
      const swell = sound === 'ocean' ? 0.55 - 0.35 * Math.cos(Math.PI * t / 4)
        - 0.1 * Math.cos(Math.PI * t * 3 / 8) : 1;
      samples[i] = (slow + mid + fast + 0.06 * white) * 0.45 * swell *
        Math.min(1, i / 80, (samples.length - i - 1) / 80);
    }
  }
  return buffer;
}

export function caEchoEnabled(track) {
  return [true, 'all'].includes(track?.getSettings?.().echoCancellation);
}

// iOS can keep a 'running' AudioContext whose clock stands still after the
// microphone reconfigured the audio session: then nothing plays and every
// stop scheduled on that clock never happens.
const CA_AUDIO_CLOCK_MS = 1500;

export class CaSleepMusic {
  constructor(session, settings, update) {
    this.session = session;
    this.settings = settings;
    this.update = update;
  }

  get active() { return !!this.source; }

  get skips() { return this.settings.source !== 'library' || this.settings.folder; }

  async play(seconds = 60 * this.settings.minutes) {
    if (this.active || this.pending || this.closed) return;
    this.pending = true;
    const { context: ctx, stream } = this.session;
    const library = this.settings.source === 'library';
    try {
      // The classifier and every peer share the same microphone. Require
      // capture-side acoustic echo cancellation before driving the speaker.
      if (!caEchoEnabled(stream.getAudioTracks()[0])) {
        await this.session.enableEcho();
        if (this.closed) return;
        if (!caEchoEnabled(stream.getAudioTracks()[0])) throw Error();
      }
      let tracks, audio;
      if (library) {
        const { libraryId, libraryTitle, folder } = this.settings;
        if (!libraryId) throw Error();
        tracks = [{ media_content_id: libraryId, title: libraryTitle }];
        if (folder) {
          const result = await this.session.card._hass.callWS({
            type: 'media_source/browse_media', media_content_id: libraryId,
          });
          if (this.closed) return;
          tracks = result.children.filter(caAudioItem);
          if (!tracks.length) throw Error();
        }
        audio = new Audio();
        audio.crossOrigin = 'anonymous';
      }
      const { sound, tone, shuffle } = this.settings;
      let made;
      if (!library && !['box', 'pink', 'ocean'].includes(sound)) {
        const songs = await caSleepSongs();
        if (this.closed) return;
        made = songs.create(ctx, { sound, tone, shuffle, title: id => {
          this.title = caT(CA_SLEEP_SONGS[id]);
          this.changed?.();
        } });
        if (made.skip) this.skip = step => made.skip(step);
      }
      const source = made || (audio ? ctx.createMediaElementSource(audio) : ctx.createBufferSource());
      const envelope = ctx.createGain();
      const ducking = ctx.createGain();
      const volume = ctx.createGain();
      // Output only. Never mix playback into the analyser, worklet or WebRTC.
      source.connect(envelope).connect(ducking).connect(volume).connect(ctx.destination);
      volume.gain.value = this.settings.volume / 100;
      envelope.gain.value = 0;
      if (this.talking) ducking.gain.value = 0.2;
      this.source = source;
      this.envelope = envelope.gain;
      this.ducking = ducking.gain;
      this.volume = volume.gain;
      this.finish = (message = '') => {
        if (this.source !== source) return;
        clearTimeout(this.timer);
        clearTimeout(this.watch);
        if (audio) {
          audio.onended = audio.onerror = null;
          audio.pause();
          audio.removeAttribute('src');
          audio.load();
        }
        source.disconnect();
        envelope.disconnect();
        ducking.disconnect();
        volume.disconnect();
        this.source = this.finish = null;
        this.stopping = false;
        if (!this.closed) this.update(false, message);
      };
      if (audio) {
        await this.playTracks(audio, tracks);
        if (this.source !== source || this.stopping) return;
      } else {
        if (!made) {
          source.buffer = caSleepBuffer(ctx, sound);
          source.loop = true;
        }
        source.onended = () => this.finish?.();
        source.start(ctx.currentTime);
      }
      const now = ctx.currentTime;
      this.schedule(0, seconds);
      this.update(true);
      this.watchClock(source, now, true);
    } catch {
      const message = caT('Musik nicht verfügbar. Wiedergabe und Echounterdrückung prüfen.');
      if (this.finish) this.finish(message);
      else if (!this.closed) this.update(false, message);
    } finally {
      this.pending = false;
    }
  }

  // Fade in from the given level, and out again when the timer ends.
  schedule(level, seconds) {
    const now = this.session.context.currentTime;
    const { envelope } = this;
    envelope.setValueAtTime(level, now);
    envelope.linearRampToValueAtTime(1, now + 2);
    this.endsAt = seconds ? Date.now() + 1000 * seconds : 0;
    if (!seconds) return;
    const end = now + seconds;
    envelope.setValueAtTime(1, end - 10);
    envelope.linearRampToValueAtTime(0, end);
    if (this.settings.source === 'library') this.timer = setTimeout(this.finish, 1000 * seconds);
    else this.source.stop(end);
  }

  setTimer() {
    if (!this.source || this.stopping) return;
    clearTimeout(this.timer);
    const now = this.session.context.currentTime;
    const level = this.envelope.value;
    this.envelope.cancelScheduledValues(now);
    // A scheduled stop can only be moved, so push it far away without a timer.
    if (this.settings.source !== 'library') this.source.stop(now + 1e8);
    this.schedule(level, 60 * this.settings.minutes);
  }

  watchClock(source, start, retry) {
    const ctx = this.session.context;
    this.watch = setTimeout(async () => {
      if (this.source !== source || this.stopping) return;
      if (ctx.currentTime > start) return;
      if (retry) {
        try {
          await ctx.suspend?.();
          await ctx.resume?.();
        } catch { /* reported below if the clock still stands */ }
        return this.watchClock(source, ctx.currentTime, false);
      }
      this.finish?.(caT('Der Browser gibt gerade keinen Ton aus. Babyphone stoppen und neu starten.'));
    }, CA_AUDIO_CLOCK_MS);
  }

  playTracks(audio, tracks) {
    const { source, finish } = this;
    const failed = () => finish(caT('Medien nicht verfügbar. Verbindung und Berechtigungen prüfen.'));
    let index = 0, request = 0;
    audio.onerror = failed;
    const next = async (step = 0) => {
      if (this.source !== source || this.stopping) return;
      const current = ++request;
      // The index already points to the following track.
      if (step < 0) index = (index + tracks.length - 2) % tracks.length;
      if (index >= tracks.length) {
        if (!step && !this.settings.repeat) return finish();
        index = 0;
      }
      if (!index && this.settings.shuffle && step >= 0) {
        for (let i = tracks.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [tracks[i], tracks[j]] = [tracks[j], tracks[i]];
        }
      }
      const track = tracks[index++];
      try {
        // Signed URLs can expire while earlier tracks are still playing.
        const hass = this.session.card._hass;
        const { url, mime_type } = await hass.callWS({
          type: 'media_source/resolve_media', media_content_id: track.media_content_id,
        });
        if (this.source !== source || this.stopping || current !== request) return;
        if (!url || (mime_type && !mime_type.startsWith('audio/'))) throw Error();
        audio.src = url.startsWith('/') && hass.hassUrl ? hass.hassUrl(url) : url;
        await audio.play();
        if (current !== request) return;
        this.title = (track.title || '').replace(/\.[a-z0-9]{2,4}$/i, ''); // file names
        this.changed?.();
      } catch {
        // Skipping aborts the previous start.
        if (current === request) failed();
      }
    };
    audio.onended = () => next();
    this.skip = next;
    return next();
  }

  setVolume() {
    if (this.active) this.volume.setTargetAtTime(this.settings.volume / 100, this.session.context.currentTime, 0.03);
  }

  // Silence for a listening check, independent of the volume setting.
  hush() {
    if (!this.source) return;
    const now = this.session.context.currentTime;
    this.ducking.cancelScheduledValues(now);
    this.ducking.setTargetAtTime(0, now, 0.08);
  }

  release() {
    if (!this.source) return;
    const now = this.session.context.currentTime;
    this.ducking.cancelScheduledValues(now);
    this.ducking.setTargetAtTime(this.talking ? 0.2 : 1, now, 0.8);
  }

  // Quieter for as long as a parent talks.
  talk(on) {
    this.talking = on;
    this.release();
  }

  duck() {
    if (!this.source || !this.settings.duck || this.talking) return;
    const now = this.session.context.currentTime;
    this.ducking.cancelScheduledValues(now);
    this.ducking.setTargetAtTime(0.2, now, 0.2);
    this.ducking.setTargetAtTime(1, now + 10, 1.5);
  }

  stop() {
    if (!this.source || this.stopping) return;
    this.stopping = true;
    const now = this.session.context.currentTime;
    const level = this.envelope.value;
    this.envelope.cancelScheduledValues(now);
    this.envelope.setValueAtTime(level, now);
    this.envelope.linearRampToValueAtTime(0, now + 1);
    // Also end by wall clock: a stalled audio clock never reaches now + 1.
    clearTimeout(this.timer);
    this.timer = setTimeout(this.finish, 1000);
    if (this.settings.source !== 'library') this.source.stop(now + 1);
  }

  close() {
    this.closed = true;
    this.source?.stop?.();
    this.finish?.();
  }
}

export class CaSleepSpeaker {
  constructor(session, settings, update) {
    this.card = session.card;
    this.token = session.token;
    this.settings = settings;
    this.update = update;
    this.active = session.speaker === settings.player;
    if (this.active) update(true);
  }

  get title() {
    return caSleepPlayer(this.card._hass, this.settings.player)?.attributes?.media_title || '';
  }

  async call(action, data = {}) {
    const ok = await this.card._hass.callWS({
      type: 'chatassistant/babyphone_music', station_id: this.card._stationId,
      token: this.token, entity_id: this.settings.player, action, ...data,
    });
    if (!ok) throw Error();
  }

  error() {
    if (!this.closed) this.update(!!this.active, caT('Lautsprecher nicht verfügbar. Gerät, Medien-ID und Berechtigungen prüfen.'));
  }

  async play() {
    if (this.active || this.pending || this.stopping || this.closed) return;
    this.pending = true;
    const { player, mediaId, mediaType, minutes, volume, shuffle, similar } = this.settings;
    this.endsAt = 0;
    try {
      const state = caSleepPlayer(this.card._hass, player);
      if (!mediaId || !state || ['off', 'unavailable', 'unknown'].includes(state.state)) throw Error();
      await this.call('start', {
        minutes, volume: volume / 100, media_content_id: mediaId,
        media_content_type: mediaType || (mediaId.startsWith('spotify:playlist:') ? 'playlist' : 'music'),
        ...(caMusicAssistant(this.card._hass, player) && { shuffle: shuffle === true, similar: similar === true && mediaType !== 'radio' }),
      });
      this.active = true;
      if (minutes) this.endsAt = Date.now() + 60000 * minutes;
      if (this.closed) return this.preserve ? undefined : this.stop();
      this.update(true);
    } catch { this.error(); }
    finally { this.pending = false; }
  }

  async setVolume() {
    if (!this.active || this.stopping) return;
    try { await this.call('volume', { volume: this.settings.volume / 100 }); }
    catch { this.error(); }
  }

  async setTimer() {
    if (!this.active || this.stopping) return;
    const { minutes } = this.settings;
    try {
      await this.call('timer', { minutes });
      this.endsAt = minutes ? Date.now() + 60000 * minutes : 0;
      this.changed?.();
    } catch { this.error(); }
  }

  duck() {
    if (!this.active || !this.settings.duck || this.stopping) return;
    this.call('duck').catch(() => this.error());
  }

  stopped(success) {
    this.active = false;
    if (!success) this.error();
    else if (!this.closed) this.update(false);
  }

  async stop() {
    if (!this.active || this.stopping) return;
    this.stopping = true;
    try {
      await this.call('stop');
      if (this.active) this.stopped(true);
    } catch { this.error(); }
    finally { this.stopping = false; }
  }

  close(preserve) {
    this.closed = true;
    this.preserve = preserve;
    if (!preserve) void this.stop();
  }
}

