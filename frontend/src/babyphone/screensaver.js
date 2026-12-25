import { CA_LAMP_MINUTES, CA_NIGHT_NAMES, CA_NIGHT_SCENES, CA_SLEEP_SOUNDS, caLampMinutes, caNightScenes, caOption, caSceneOptions, caSoundOptions } from './night-settings.js';
import { caPlayPictures } from './own-media.js';
import { CaSleepMusic, CaSleepSpeaker } from './sleep-music.js';
import { caT } from '../core/i18n.js';

export function caNightHtml(settings) {
  const stars = Array.from({ length: 76 }, (_, i) => {
    const x = (i * 37 + 13) % 101, y = (i * i * 7 + 11 * i + 5) % 103;
    return `<i style="left:${x}%;top:${y}%;--size:${2 + i % 4}px;animation-delay:-${i % 9}s"></i>`;
  }).join('');
  return `<style>
    dialog.ca-baby.sleeping {width:100%;height:100dvh;max-width:none;max-height:none;
      margin:0;border:0;border-radius:0;overflow:hidden;background:#030510;color-scheme:dark;
      --primary-color:#a89778;--night-text:#b7a888}
    .sleeping::backdrop {background:#030510}
    .sleeping > :not(.night),.ca-baby:not(.sleeping) .night {display:none}
    .night,.night [data-sky],.night .sky {position:absolute;inset:0}
    .night [data-sky] {width:100%;height:100%;padding:0;border:0;cursor:pointer;background:none}
    .night [data-sky]:focus-visible {outline-offset:-4px}
    .night .sky {display:grid;place-items:center;overflow:hidden;
      background:radial-gradient(ellipse at 50% 43%,#233052,#101934 50%,#06091c)}
    .sky i {position:absolute;width:var(--size);border-radius:50%;aspect-ratio:1;background:#dfb879;
      animation:ca-twinkle 9s ease-in-out infinite alternate}
    .sky i:nth-child(4n) {width:clamp(7px,1.3vmin,16px);
      clip-path:polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%)}
    .sky canvas {position:absolute;width:100%;height:100%}
    .sky:has(canvas:not([hidden])) i,.sky:has([data-own] .shown) i,.sky svg[hidden] {display:none}
    .sky [data-own],.sky [data-own] > * {position:absolute;inset:0;width:100%;height:100%}
    .sky [data-own] > * {object-fit:contain;opacity:0;transition:opacity 2s}
    .sky [data-own] > .shown {opacity:1}
    .sky [data-own]:not(:empty) + [data-song] {text-shadow:0 1px 6px #000,0 0 2px #000}
    .sky svg {width:43vmin;position:relative;animation:ca-float 14s ease-in-out infinite alternate}
    @keyframes ca-twinkle {from {opacity:.25} to {opacity:.95}}
    @keyframes ca-float {from {transform:translateY(-3%) rotate(-3deg)} to {transform:translateY(3%) rotate(2deg)}}
    @media (prefers-reduced-motion:reduce) {.sky i,.sky svg {animation:none}}
    .sky [data-song] {position:absolute;inset:auto 8% 10%;margin:0;color:#ecd2a4;font:600 clamp(18px,5vmin,40px)/1.3 ui-rounded,system-ui,sans-serif;
      text-align:center;text-wrap:balance;overflow-wrap:anywhere;opacity:0;transition:opacity 2.5s;animation:ca-song 18s ease-in-out infinite alternate}
    .sky [data-song].shown {opacity:.8}
    .sky:has(canvas:not([hidden])) [data-song] {display:none}
    @keyframes ca-song {from {transform:translate(-3%,20%)} to {transform:translate(3%,-20%)}}
    @media (prefers-reduced-motion:reduce) {.sky [data-song] {animation:none}}
    .sky [data-room] {position:absolute;inset:calc(max(env(safe-area-inset-top),2vh) + 8px) 8% auto;color:#ecd2a4;font:600 clamp(16px,4vmin,32px)/1.3 ui-rounded,system-ui,sans-serif;
      display:flex;flex-direction:column;align-items:center;gap:6px 32px;
      text-align:center;text-shadow:0 1px 6px #000,0 0 2px #000;opacity:.8;animation:ca-room 18s ease-in-out infinite alternate}
    .sky [data-values] {white-space:pre-line}
    .sky [data-values]:empty,.sky [data-night][hidden],.sky [data-night] [hidden] {display:none}
    .sky [data-night] {display:grid;justify-items:center;gap:4px}
    .sky [data-night-left] {font-size:.8em}
    @media (orientation:landscape) {.sky [data-room] {flex-direction:row;justify-content:center;align-items:flex-start}}
    @keyframes ca-room {from {transform:translate(-3%,-3px)} to {transform:translate(3%,3px)}}
    .ca-lamp-bar {display:block;width:min(100%,160px);height:4px;border-radius:2px;overflow:hidden;background:rgb(236 210 164 / .25)}
    .ca-lamp-bar b {display:block;height:100%;border-radius:2px;background:#ecd2a4;transform-origin:0 50%;transition:transform 10s linear}
    .sky .ca-lamp-bar {width:clamp(110px,28vmin,240px)}
    @media (prefers-reduced-motion:reduce) {.ca-lamp-bar b {transition:none}}
    @media (prefers-reduced-motion:reduce) {.sky [data-room] {animation:none}}
    .night [data-controls]:not([hidden]) {position:absolute;inset:auto 0 0;max-height:100%;box-sizing:border-box;
      display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:8px;
      padding:12px max(12px,env(safe-area-inset-right)) max(12px,env(safe-area-inset-bottom)) max(12px,env(safe-area-inset-left));
      overflow:auto;background:#0d1122;color:var(--night-text)}
    .night [data-controls] button {min-width:44px;min-height:44px;font:inherit;color:inherit;
      background:#191f31;border:1px solid #474659;border-radius:var(--ca-r-md);padding:6px 12px;cursor:pointer}
    .night label {display:flex;align-items:center;gap:8px;min-height:44px}
    .night input {accent-color:var(--primary-color);height:44px;width:min(34vw,150px)}
    .night select {min-height:44px;max-width:min(60vw,230px);font:inherit;color:inherit;
      background:#191f31;border:1px solid #474659;border-radius:var(--ca-r-md);padding:6px 8px}
    .night input:focus-visible,.night select:focus-visible {outline:2px solid var(--primary-color);border-radius:var(--ca-r-sm)}
    .night [role=status]:empty,.night [role=alert]:empty,.night [data-night-tools][hidden] {display:none}
    .night [data-night-tools] {display:contents}
  </style>
  <div class="night">
    <button type="button" data-sky aria-label="${caT('Steuerleiste')}" aria-expanded="false">
      <span class="sky" aria-hidden="true" style="opacity:${settings.brightness / 100}">${stars}
        <svg viewBox="0 0 200 200" ${settings.scene === 'moon' ? '' : 'hidden'}>
          <path fill="#d6aa66" d="M124 14A89 89 0 1 0 187 121A75 75 0 0 1 124 14Z"/>
          <circle cx="47" cy="111" r="10" fill="#b46b52"/>
          <path d="M39 87Q50 102 62 87M43 91l-4 5M51 94v6M61 116q8 11 19 3"
            fill="none" stroke="#58404a" stroke-width="4" stroke-linecap="round"/>
        </svg>
        <canvas data-scene hidden></canvas>
        <span data-own></span>
        <span data-song></span>
        <span data-room>
          <span data-values></span>
          <span data-night hidden><span data-night-level></span>
            <span class="ca-lamp-bar" data-night-bar hidden><b></b></span><span data-night-left></span></span>
        </span>
      </span>
    </button>
    <div data-controls hidden>
      <button type="button" data-back>${caT('Zurück')}</button>
      <button type="button" data-music>${caT('Musik starten')}</button>
      <label>${caT('Musik')}<select data-sound>
        ${caSoundOptions(settings.source === 'sound' && settings.sound)}
        ${settings.libraryId ? caOption('library', caT('Eigene Musik'), settings.source) : ''}
        ${settings.player && settings.mediaId ? caOption('speaker', caT('Lautsprecher'), settings.source) : ''}
      </select></label>
      <label>${caT('Motiv')}<select data-motif>${caSceneOptions(settings.scene, settings.imageId)}</select></label>
      <label>${caT('Lautstärke')}<input data-volume type="range" min="${settings.volumeMin}" max="${settings.volumeMax}" value="${settings.volume}"></label>
      <label>${caT('Helligkeit')}<input data-brightness type="range" min="5" max="100" value="${settings.brightness}"></label>
      <span data-night-tools hidden>
        <button type="button" data-night-switch>${caT('Nachtlicht einschalten')}</button>
        <label>${caT('Nachtlicht-Timer')}<select data-night-minutes>${CA_LAMP_MINUTES.map(n =>
          `<option value="${n}">${caLampMinutes(n)}</option>`).join('')}</select></label>
      </span>
      <button type="button" data-stop>${caT('Babyphone stoppen')}</button>
      <span role="status"></span>
      <span data-night-error role="alert"></span>
    </div>
  </div>`;
}

export class CaBabyScreensaver {
  constructor(session, settings, save, report) {
    const d = this.panel = session.panel;
    this.session = session;
    this.settings = settings;
    this.save = save;
    this.send = report;
    this.start = d.querySelector('[data-saver]');
    this.sky = d.querySelector('[data-sky]');
    this.controls = d.querySelector('[data-controls]');
    this.sound = this.controls.querySelector('[data-sound]');
    this.sound.onchange = () => {
      if (session.context.state !== 'running') void session.context.resume?.().catch(() => {});
      this.schedule(true);
      return this.selectMusic(this.sound.value);
    };
    this.motif = this.controls.querySelector('[data-motif]');
    this.motif.onchange = () => {
      this.schedule(true);
      return this.selectScene(this.motif.value);
    };
    this.lampMinutes = this.controls.querySelector('[data-night-minutes]');
    this.loadScenes();
    this.start.onclick = () => this.show(true);
    this.sky.onclick = () => {
      this.wakeAudio(); // iOS only resumes audio inside a tap
      this.toolbar(this.controls.hidden);
    };
    d.querySelector('[data-back]').onclick = () => this.hide();
    d.querySelector('[data-stop]').onclick = () => d.close();
    const brightness = this.controls.querySelector('[data-brightness]');
    brightness.oninput = () => {
      settings.brightness = Number(brightness.value);
      this.sky.firstElementChild.style.opacity = settings.brightness / 100;
    };
    brightness.onchange = save;
    const music = d.querySelector('[data-music]');
    // After a reconnect, the server still owns the timer of a speaker.
    this.played = settings.source === 'speaker' && session.speaker !== undefined;
    this.setMusic();
    music.onclick = () => {
      // iOS only resumes audio inside the tap itself.
      if (session.context.state !== 'running') void session.context.resume?.().catch(() => {});
      return this.toggleMusic(!this.music.active);
    };
    const volume = this.controls.querySelector('[data-volume]');
    volume.oninput = () => {
      settings.volume = Number(volume.value);
      // Send just the committed slider value over the network.
      if (settings.source !== 'speaker') this.music.setVolume();
    };
    volume.onchange = () => {
      if (settings.source === 'speaker') void this.music.setVolume();
      save();
      this.changed();
    };
    // On reconnect, keep the server's timer, even if it already expired.
    if (settings.music && (settings.source !== 'speaker' || session.speaker === undefined)) {
      void this.music.play();
    }

    d.oncancel = event => {
      if (!this.showing) return;
      event.preventDefault();
      this.hide();
    };
    d.onpointerdown = d.onkeydown = d.oninput = () => this.schedule();
    d.onpointermove = event => this.hover(event);
    this.setRunning(session.context.state === 'running');
    this.changed();
  }

  setMusic() {
    const { session, settings, panel } = this;
    const Music = settings.source === 'speaker' ? CaSleepSpeaker : CaSleepMusic;
    const own = this.musicKey = {};
    this.message = '';
    const music = new Music(session, settings, (active, message = '') => {
      if (this.musicKey !== own) return; // still fading out after a change
      this.played ||= active;
      this.message = message;
      panel.querySelector('[data-music]').textContent = active ? caT('Musik stoppen') : caT('Musik starten');
      this.controls.querySelector('[role=status]').textContent = message;
      panel.querySelector('[data-music-status]').textContent = message;
      this.changed();
    });
    music.changed = () => { if (this.musicKey === own) this.changed(); };
    this.music = music;
    clearInterval(this.titles);
    // Players report the next song through their entity only.
    if (settings.source === 'speaker') this.titles = setInterval(music.changed, 5000);
  }

  // Load early, so the scene is there even if the connection drops later.
  loadScenes() {
    if (CA_NIGHT_SCENES[this.settings.scene]) this.scenes ??= caNightScenes().catch(() => this.scenes = null);
  }

  selectScene(id) {
    const { settings, panel } = this;
    if (!(id === 'own' ? settings.imageId : Object.hasOwn(CA_NIGHT_NAMES, id)) || id === settings.scene) return;
    settings.scene = id;
    this.save();
    this.endScene?.();
    this.endScene = null;
    panel.querySelector('[data-scene]').hidden = true;
    panel.querySelector('.sky svg').toggleAttribute('hidden', id !== 'moon');
    this.loadScenes();
    this.changed();
    if (this.showing) return this.draw();
  }

  toggleMusic(on) {
    this.musicStopped = !on;
    return on ? this.music.play() : this.music.stop();
  }

  async selectMusic(id) {
    const { settings } = this;
    const speaker = settings.source === 'speaker';
    if (id === (settings.source === 'sound' ? settings.sound : settings.source)) return this.toggleMusic(true);
    if (!this.sources().includes(id)) return;
    const old = this.music;
    const { endsAt } = old;
    const left = old.active && endsAt ? Math.max(15, Math.round((endsAt - Date.now()) / 1000)) : undefined;
    // Playback reads its settings while fading out, so give the old one a copy.
    old.settings = { ...settings };
    this.musicKey = null;
    settings.source = Object.hasOwn(CA_SLEEP_SOUNDS, id) ? 'sound' : id;
    if (settings.source === 'sound') settings.sound = id;
    this.save();
    if (old.active) {
      const stopped = old.stop();
      // The server only accepts a new start after the speaker is free.
      if (speaker) await stopped;
    } else old.close();
    if (this.closed || this.musicKey) return; // closed, or a newer choice won
    this.setMusic();
    this.musicStopped = false;
    return this.music.play(left);
  }

  sources() {
    const { libraryId, player, mediaId } = this.settings;
    return [...Object.keys(CA_SLEEP_SOUNDS), ...(libraryId ? ['library'] : []), ...(player && mediaId ? ['speaker'] : [])];
  }

  skipMusic(step) {
    const { settings, music } = this;
    if (settings.source === 'library' ? settings.folder : settings.source === 'sound' && settings.sound === 'songs') return music.active ? music.skip?.(step) : this.toggleMusic(true);
    if (settings.source !== 'sound') return;
    const sounds = Object.keys(CA_SLEEP_SOUNDS);
    return this.selectMusic(sounds[(sounds.indexOf(settings.sound) + step + sounds.length) % sounds.length]);
  }

  // A connected parent device pressed something. This device keeps the limits.
  control({ command, volume, sound, minutes, scene }) {
    const { settings, session } = this;
    if (command === 'scene') return this.selectScene(scene);
    if (session.context.state !== 'running') void session.context.resume?.().catch(() => {});
    if (command === 'play' || command === 'stop') return this.toggleMusic(command === 'play');
    if (command === 'next' || command === 'previous') return this.skipMusic(command === 'next' ? 1 : -1);
    if (command === 'source') return this.selectMusic(sound);
    if (command === 'timer') {
      settings.minutes = minutes;
      void this.music.setTimer();
    } else if (command === 'volume') {
      settings.volume = Math.min(settings.volumeMax, Math.max(settings.volumeMin, volume));
      this.controls.querySelector('[data-volume]').value = settings.volume;
      void this.music.setVolume();
    } else return;
    this.save();
    this.changed();
  }

  // Show the song in the scene and mirror the player to the connected parents.
  changed() {
    const { settings, music } = this;
    if (!music || this.closed) return;
    const active = !!music.active;
    const name = settings.source === 'sound'
      ? active && settings.sound === 'songs' && music.title || caT(CA_SLEEP_SOUNDS[settings.sound])
      : music.title || (settings.source === 'library' ? settings.libraryTitle : '');
    const song = active ? name : '';
    if (song !== this.song) {
      this.song = song;
      const line = this.panel.querySelector('[data-song]');
      if (song) line.textContent = song;
      line.className = song ? 'shown' : '';
    }
    const endsAt = active ? music.endsAt || 0 : 0;
    const state = {
      playing: active, sound: settings.source === 'sound' ? settings.sound : settings.source,
      title: name.slice(0, 200), volume: settings.volume,
      volume_min: settings.volumeMin, volume_max: settings.volumeMax, error: this.message.slice(0, 200),
      minutes: settings.minutes, sources: this.sources(), skip: !!music.skips, scene: settings.scene,
      ...(settings.imageId && { own_scene: true }),
    };
    this.sound.value = state.sound;
    this.motif.value = settings.scene;
    const key = JSON.stringify([state, endsAt]);
    if (key === this.reported) return;
    this.reported = key;
    this.state = () => ({ ...state,
      remaining: endsAt ? Math.min(3600, Math.max(1, Math.round((endsAt - Date.now()) / 1000))) : 0 });
    void this.report();
  }

  // One message at a time: a moving slider only sends its latest value.
  async report() {
    if (!this.send || this.reporting) return;
    this.reporting = true;
    let sent;
    do {
      sent = this.state;
      try { await this.send(sent()); } catch { /* repeated when a parent connects */ }
    } while (sent !== this.state && !this.closed);
    this.reporting = false;
  }

  setRunning(running) {
    clearTimeout(this.interrupted);
    this.start.disabled = !running;
    if (running || !this.showing) return this.schedule();
    // Starting music interrupts the audio for a moment on some devices.
    // Only a lasting pause uncovers the prompt for the manual activation.
    this.wakeAudio();
    this.interrupted = setTimeout(() => { if (this.showing) this.hide(); }, 5000);
  }

  wakeAudio() {
    const { context } = this.session;
    if (context.state !== 'running') void context.resume?.().catch(() => { /* still paused */ });
  }

  schedule(chosen = false) {
    clearTimeout(this.timer);
    if (this.showing) {
      // An open list sends no events while somebody scrolls through it.
      const choosing = !chosen && [this.sound, this.motif, this.lampMinutes].includes(this.panel.getRootNode?.().activeElement);
      if (!this.controls.hidden) this.timer = setTimeout(() => this.toolbar(false), choosing ? 30000 : 6000);
    } else if (this.settings.delay && !this.start.disabled) {
      this.timer = setTimeout(() => this.show(), this.settings.delay * 1000);
    }
  }

  // A mouse shows the bar without a click. Browsers also report moves of a
  // resting mouse when the page changes below it, so ask for a real distance.
  hover({ pointerType, clientX, clientY }) {
    if (!this.showing || pointerType !== 'mouse') return;
    const [x, y] = this.pointer ?? [clientX, clientY];
    this.pointer ??= [x, y];
    if (Math.hypot(clientX - x, clientY - y) < 8) return;
    this.pointer = [clientX, clientY];
    if (this.controls.hidden) this.toolbar(true);
    else this.schedule();
  }

  toolbar(visible) {
    this.controls.hidden = !visible;
    this.sky.setAttribute('aria-expanded', String(visible));
    if (!visible) this.sky.focus();
    this.schedule();
  }

  show(chosen = false) {
    this.showing = true;
    this.pointer = null;
    this.panel.classList.add('sleeping');
    this.toolbar(false);
    void this.draw();
    // By itself, the screensaver starts the music once. After the timer or a stop
    // by hand, it stays quiet until somebody starts the screensaver.
    const { music, musicSaver } = this.settings;
    if ((music || musicSaver) && !this.music.active && (chosen || !this.played && !this.musicStopped)) {
      void this.toggleMusic(true);
    }
  }

  async draw() {
    if (this.settings.scene === 'own') {
      if (this.showing) this.endScene ??= caPlayPictures(this.session.card, this.settings, this.panel.querySelector('[data-own]'));
      return;
    }
    // Without the module, the starry sky underneath simply stays.
    const scenes = await this.scenes;
    if (!scenes || !this.showing || this.endScene || !CA_NIGHT_SCENES[this.settings.scene]) return;
    // The scene draws the song itself and keeps it below the room climate.
    const room = this.panel.querySelector('[data-room]');
    this.endScene = scenes.play(this.panel.querySelector('[data-scene]'), this.settings.scene, () => this.song || '',
      () => room.offsetHeight ? room.offsetTop + room.offsetHeight + 12 : 0);
  }

  hide() {
    this.showing = false;
    this.endScene?.();
    this.endScene = null;
    this.panel.classList.remove('sleeping');
    this.start.focus();
    this.schedule();
  }

  close(preserve) {
    this.closed = true;
    clearTimeout(this.timer);
    clearTimeout(this.interrupted);
    clearInterval(this.titles);
    this.showing = false;
    this.endScene?.();
    this.panel.onpointerdown = this.panel.onpointermove = this.panel.onkeydown = this.panel.oninput = this.panel.oncancel = null;
    this.music.close(preserve);
  }
}

