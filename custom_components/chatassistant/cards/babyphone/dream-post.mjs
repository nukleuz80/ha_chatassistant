/**
 * Dream jar post: the family speaks a greeting into a jar, a parent listens and
 * releases it, and in the screensaver "Dream jars" of the nursery it glows golden.
 *
 * Loaded by the card only when needed. Names from Home Assistant are set as text,
 * never as HTML.
 */

export const TEXTS = {
  de: {
    title: 'Traumglas-Post', close: 'Schließen', loading: 'Wird geladen …',
    intro: 'Sprich einen Gruß in ein Traumglas. Im Bildschirmschoner „Traumgläser (3D)“ des Babyphones leuchtet es dann golden.',
    off: 'Die Traumglas-Post ist ausgeschaltet. Ein Administrator kann sie hier einschalten.',
    enable: 'Traumglas-Post einschalten', enableHint: 'Ohne Freigabe hört das Kind nichts.',
    night: 'Nachts nur durch Antippen öffnen', from: 'Von', to: 'Bis', hour: '{0} Uhr',
    nightHint: 'Sonst öffnet sich ein neues Glas auch, wenn die Einschlafmusik startet.',
    newJar: 'Neues Traumglas', dream: 'Welcher Traum kommt heraus?',
    dreams: {
      whale: 'Wal', sheep: 'Schäfchen', balloon: 'Heißluftballon', tree: 'Traumbaum', windmill: 'Windmühle',
      cottage: 'Häuschen', mushrooms: 'Pilze', moon: 'Mond', boat: 'Segelboot', redpanda: 'Roter Panda', carousel: 'Karussell',
    },
    record: 'Aufnehmen', stop: 'Aufnahme beenden', again: 'Neu aufnehmen', left: 'Noch {0} s',
    recorded: 'Deine Aufnahme', send: 'Zur Freigabe senden', sendNow: 'Ins Kinderzimmer stellen', sending: 'Wird gesendet …',
    sent: 'Gesendet. Ein Elternteil hört es an und gibt es frei.', sentNow: 'Das Glas steht im Kinderzimmer bereit.',
    noRecorder: 'Dieser Browser kann nicht aufnehmen.', noMicrophone: 'Kein Zugriff aufs Mikrofon.',
    short: 'Die Aufnahme ist zu kurz oder leer. Bitte noch einmal.',
    jars: 'Traumgläser', count: '{0} von {1}', empty: 'Noch kein Traumglas.',
    you: 'Du', someone: 'Jemand aus der Familie', seconds: '{0} s',
    waiting: 'Wartet auf Freigabe', ready: 'Steht bereit', opened: 'Geöffnet am {0}',
    listen: 'Anhören', release: 'Freigeben', releaseHint: 'Zum Freigeben erst anhören.', keep: 'Behalten',
    keepHint: 'Sonst verschwindet es am {0}.', remove: 'Löschen', sure: 'Wirklich löschen?',
    failed: 'Das hat nicht geklappt. Bitte noch einmal versuchen.', full: 'Es gibt schon 30 Traumgläser. Lösche zuerst eins.',
    open: 'Goldenes Traumglas öffnen', shut: 'Traumglas schließen',
    unheard: 'Das Traumglas ließ sich nicht abspielen. Verbindung und Echounterdrückung prüfen.',
  },
  en: {
    title: 'Dream jar post', close: 'Close', loading: 'Loading …',
    intro: 'Speak a greeting into a dream jar. It then glows golden in the baby monitor screensaver “Dream jars (3D)”.',
    off: 'The dream jar post is switched off. An administrator can switch it on here.',
    enable: 'Switch on the dream jar post', enableHint: 'Without a release, the child hears nothing.',
    night: 'At night, open only when tapped', from: 'From', to: 'To', hour: '{0}:00',
    nightHint: 'Otherwise a new jar also opens when the sleep music starts.',
    newJar: 'New dream jar', dream: 'Which dream comes out?',
    dreams: {
      whale: 'Whale', sheep: 'Sheep', balloon: 'Hot-air balloon', tree: 'Dream tree', windmill: 'Windmill',
      cottage: 'Cottage', mushrooms: 'Mushrooms', moon: 'Moon', boat: 'Sailboat', redpanda: 'Red panda', carousel: 'Carousel',
    },
    record: 'Record', stop: 'Stop recording', again: 'Record again', left: '{0} s left',
    recorded: 'Your recording', send: 'Send for release', sendNow: 'Put it in the nursery', sending: 'Sending …',
    sent: 'Sent. A parent listens to it and releases it.', sentNow: 'The jar is ready in the nursery.',
    noRecorder: 'This browser cannot record.', noMicrophone: 'No access to the microphone.',
    short: 'The recording is too short or empty. Please try again.',
    jars: 'Dream jars', count: '{0} of {1}', empty: 'No dream jar yet.',
    you: 'You', someone: 'Someone in the family', seconds: '{0} s',
    waiting: 'Waiting for release', ready: 'Ready', opened: 'Opened on {0}',
    listen: 'Listen', release: 'Release', releaseHint: 'Listen first, then release.', keep: 'Keep',
    keepHint: 'Otherwise it disappears on {0}.', remove: 'Delete', sure: 'Really delete?',
    failed: 'That did not work. Please try again.', full: 'There are already 30 dream jars. Delete one first.',
    open: 'Open the golden dream jar', shut: 'Close the dream jar',
    unheard: 'The dream jar could not be played. Check the connection and echo cancellation.',
  },
};

export const DREAM_ICONS = {
  whale: 'fish', sheep: 'sheep', balloon: 'airballoon', tree: 'tree', windmill: 'wind-turbine',
  cottage: 'home', mushrooms: 'mushroom', moon: 'moon-waning-crescent', boat: 'sail-boat',
  redpanda: 'paw', carousel: 'ferris-wheel',
};

const RATE = 24000; // speech stays clear, and 60 seconds fit into 3 MB
const POLL_MS = 60000, LOAD_MS = 15000;
const within = (promise, ms) => {
  let timer;
  return Promise.race([promise, new Promise((_, reject) => { timer = setTimeout(reject, ms, Error('timeout')); })])
    .finally(() => clearTimeout(timer));
};

/** One channel as a WAV file. Every browser can play it, whatever recorded it. */
export function wav(samples, rate = RATE) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (at, value) => [...value].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, 'WAVEfmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((v, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true));
  return view.buffer;
}

/** Mix to one channel, at most the given seconds, with an even loudness. Null without a voice. */
export function level(channels, seconds, rate = RATE) {
  const length = Math.min(channels[0]?.length ?? 0, Math.floor(seconds * rate));
  const samples = new Float32Array(length);
  let peak = 0;
  for (let i = 0; i < length; i++) {
    for (const channel of channels) samples[i] += channel[i] / channels.length;
    peak = Math.max(peak, Math.abs(samples[i]));
  }
  if (length < rate || peak < 0.003) return null;
  const gain = Math.min(10, 0.85 / peak); // a whisper gets louder, a shout does not
  return samples.map(v => v * gain);
}

/** The jar a tap opens: first the oldest new one, then again the last one, then older ones. */
export function nextJar(jars, last = null) {
  const fresh = jars.filter(jar => jar.opened_at === null).sort((a, b) => a.created - b.created);
  if (fresh.length) return fresh[0];
  const old = jars.filter(jar => jar.opened_at !== null).sort((a, b) => b.opened_at - a.opened_at);
  return old[(old.findIndex(jar => jar.id === last) + 1) % old.length] ?? null;
}

/**
 * The jars on the nursery device. Its voice is own sound like the sleep music: while it
 * plays, the detection keeps running, and hush() makes the room quiet for a second look.
 *
 * env: hass(), session, volume(), echo(), quiet(on), music(), changed(), failed(text), german
 */
export class JarPlayer {
  constructor(env) {
    this.env = env;
    this.jars = [];
    this.last = null;
    this.t = TEXTS[env.german ? 'de' : 'en'];
  }

  /** Something is loading or playing. */
  get busy() { return !!this.jar; }

  /** The voice can be heard, or is only paused for a listening check. */
  get active() { return !!this.buffer; }

  /** What the scene draws. */
  view() {
    const jar = this.jar ?? nextJar(this.jars, this.last);
    return jar && { dream: jar.dream, fresh: jar.opened_at === null, open: this.active };
  }

  show() {
    if (this.timer || this.ended) return;
    this.timer = setInterval(() => this.refresh(), POLL_MS);
    return this.refresh();
  }

  hide() {
    clearInterval(this.timer);
    this.timer = null;
    this.stop();
  }

  /** The sleep music started: a new jar may open, but only once the list is there. */
  musicStarted() {
    this.due = true;
    if (this.timer) return this.refresh();
  }

  async refresh() {
    let result;
    try {
      result = await this.env.hass().callWS({ type: 'chatassistant/dream_post', action: 'list' });
    } catch { return; } // offline or an older Home Assistant part: keep what is there
    if (!this.timer) return;
    // An administrator also gets the jars that nobody has released yet.
    this.jars = result.settings.enabled ? result.jars.filter(jar => jar.released) : [];
    this.env.changed();
    if (!this.due) return;
    this.due = false;
    if (this.env.music() && this.jars.some(jar => jar.opened_at === null)) return this.open('music');
  }

  tap() {
    if (this.busy) this.stop();
    else return this.open('tap');
  }

  async open(trigger) {
    const { env } = this, { session } = env;
    const jar = nextJar(this.jars, this.last);
    // A parent who is talking comes first.
    if (!jar || this.busy || this.ended || performance.now() < session.talking) return;
    this.jar = jar;
    const mine = () => this.jar === jar && !this.ended;
    env.failed('');
    try {
      if (!await env.echo()) throw Error('echo');
      const response = await within(env.hass().fetchWithAuth(`/api/chatassistant/dream_post/${jar.id}`), LOAD_MS);
      if (!response.ok) throw Error(`HTTP ${response.status}`);
      const data = await within(response.arrayBuffer(), LOAD_MS);
      const buffer = await session.context.decodeAudioData(data);
      if (!mine()) return;
      const opened = await env.hass().callWS({
        type: 'chatassistant/dream_post', action: 'open', jar_id: jar.id, trigger,
      });
      Object.assign(jar, { opened_at: opened.opened_at });
      if (!mine() || performance.now() < session.talking) return this.finish(jar);
      this.buffer = buffer;
      this.last = jar.id;
      this.at = 0;
      env.quiet(true);
      this.play();
      env.changed();
    } catch (error) {
      if (!mine()) return;
      this.finish(jar);
      if (error?.translation_key === 'dream_post_tap_only') return;
      console.warn('[Babyphone] dream jar', error);
      env.failed(this.t.unheard);
      void this.refresh();
    }
  }

  play() {
    const { context } = this.env.session, { jar } = this;
    const source = this.source = context.createBufferSource(), gain = this.gain = context.createGain();
    source.buffer = this.buffer;
    gain.gain.value = this.env.volume();
    // Output only, like the music. Never mix it into the detection or the live sound.
    source.connect(gain).connect(context.destination);
    source.onended = () => { if (this.source === source) this.finish(jar); };
    this.since = context.currentTime;
    source.start(0, this.at);
    // A stalled audio clock never reports the end.
    clearTimeout(this.limit);
    this.limit = setTimeout(() => this.finish(jar), 1000 * (this.buffer.duration - this.at) + 5000);
  }

  silence() {
    const { source, gain } = this;
    this.source = this.gain = null;
    clearTimeout(this.limit);
    if (!source) return;
    source.onended = null;
    try { source.stop(); } catch { /* it never started */ }
    source.disconnect();
    gain.disconnect();
  }

  /** Quiet for a listening check. The words are not lost. */
  hush() {
    if (!this.source) return;
    this.at = Math.max(0, this.at + this.env.session.context.currentTime - this.since - 0.4);
    this.silence();
  }

  release() {
    if (this.buffer && !this.source) this.play();
  }

  setVolume() {
    this.gain?.gain.setTargetAtTime(this.env.volume(), this.env.session.context.currentTime, 0.03);
  }

  stop() {
    if (this.jar) this.finish(this.jar);
  }

  finish(jar) {
    if (this.jar !== jar) return;
    this.silence();
    const played = this.active;
    this.jar = this.buffer = null;
    if (played) this.env.quiet(false);
    this.env.changed();
  }

  end() {
    this.hide();
    this.ended = true;
  }
}

const STYLE = `
  :host { all: initial; color-scheme: inherit; font-family: var(--ha-font-family-body, Roboto, "Noto Sans", sans-serif); font-size: 16px; line-height: 1.4; }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  dialog {
    --line: color-mix(in srgb, var(--primary-text-color, #212121) 18%, transparent);
    --soft: color-mix(in srgb, var(--primary-text-color, #212121) 6%, transparent);
    --accent: var(--primary-color, #03a9f4);
    --fill: color-mix(in srgb, var(--accent) 70%, #000);
    width: min(560px, calc(100vw - 32px)); max-width: none; max-height: calc(100dvh - 32px); padding: 0;
    border: 1px solid var(--line); border-radius: 18px; overflow: hidden;
    background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121);
  }
  dialog[open] { display: flex; flex-direction: column; }
  dialog::backdrop { background: rgba(0, 0, 0, .5); }
  header { display: flex; align-items: center; gap: 10px; padding: 8px 8px 8px 20px; border-bottom: 1px solid var(--line); }
  h2 { flex: 1; margin: 0; font-size: 1.15rem; font-weight: 500; }
  header button { border: 0; background: none; min-width: 44px; padding: 0; }
  main { min-width: 0; overflow-y: auto; padding: 16px 20px 20px; }
  main > * + * { margin-top: 12px; }
  h3 { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin: 20px 0 0; font-size: 1rem; }
  p { margin: 0; }
  small { display: block; color: var(--secondary-text-color, #5f6368); font-size: .85rem; font-weight: 400; }
  .switch { display: flex; align-items: center; gap: 12px; min-height: 44px; cursor: pointer; }
  .switch span { flex: 1; min-width: 0; }
  input[type=checkbox] { flex: none; appearance: none; width: 38px; height: 22px; margin: 0; padding: 3px; border-radius: 11px; background: var(--secondary-text-color, #5f6368); cursor: pointer; }
  input[type=checkbox]::before { content: ""; display: block; width: 16px; height: 16px; border-radius: 50%; background: var(--card-background-color, #fff); }
  input[type=checkbox]:checked { background: var(--accent); }
  input[type=checkbox]:checked::before { transform: translateX(16px); }
  .settings { padding: 8px 14px 12px; border: 1px solid var(--line); border-radius: 12px; }
  .hours { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 4px; }
  .hours label { display: grid; gap: 4px; font-size: .85rem; }
  select { min-height: 44px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--card-background-color, #fff); color: inherit; font: inherit; }
  .dreams { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 0; padding: 0; border: 0; }
  .dreams legend { padding: 0 0 8px; }
  .dreams label { display: grid; justify-items: center; align-content: center; gap: 4px; min-height: 68px; padding: 6px 4px; border: 1px solid var(--line); border-radius: 12px; font-size: .85rem; text-align: center; overflow-wrap: anywhere; cursor: pointer; }
  .dreams input { position: absolute; opacity: 0; pointer-events: none; }
  .dreams label:has(:checked) { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); background: color-mix(in srgb, #e0a03a 18%, transparent); font-weight: 600; }
  .dreams label:has(:focus-visible) { outline: 2px solid var(--accent); outline-offset: 2px; }
  button { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 44px; padding: 8px 16px; border: 1px solid var(--line); border-radius: 8px; cursor: pointer; background: var(--card-background-color, #fff); color: inherit; font: inherit; font-size: .9rem; font-weight: 600; --mdc-icon-size: 20px; }
  button.main { border-color: transparent; background: var(--fill); color: #fff; }
  button.recording { border-color: transparent; background: var(--error-color, #c62828); color: #fff; }
  button.wide { width: 100%; }
  button:disabled { opacity: .55; cursor: default; }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  progress { appearance: none; display: block; width: 100%; height: 6px; margin-top: 8px; border: 0; border-radius: 3px; overflow: hidden; background: var(--soft); }
  progress::-webkit-progress-bar { background: var(--soft); }
  progress::-webkit-progress-value { background: #e0a03a; }
  progress::-moz-progress-bar { background: #e0a03a; }
  audio { display: block; width: 100%; height: 44px; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; }
  .row button { flex: 1 1 auto; }
  ul { display: grid; gap: 10px; margin: 12px 0 0; padding: 0; list-style: none; }
  li { display: grid; gap: 10px; padding: 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--soft); }
  li.waiting { border-color: #e0a03a; }
  .jar { display: flex; align-items: center; gap: 12px; }
  .jar > ha-icon { flex: none; display: grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: color-mix(in srgb, #e0a03a 28%, transparent); --mdc-icon-size: 22px; }
  .jar > div { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .status:empty { display: none; }
  .error { color: var(--error-color, #db4437); }
  @media (max-width: 480px) {
    dialog { width: 100vw; height: 100dvh; max-height: none; margin: 0; border: 0; border-radius: 0; }
    header { padding: max(8px, env(safe-area-inset-top)) 8px 8px 16px; }
    main { padding: 14px 16px calc(20px + env(safe-area-inset-bottom)); }
  }
`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null) continue;
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}
const icon = name => el('ha-icon', { icon: `mdi:${name}`, 'aria-hidden': 'true' });

/** env: hass(), german, capture() for a microphone stream, recorder(stream) → { recorder } */
export async function openPost({ hass, german, capture, recorder: record }) {
  const t = TEXTS[german ? 'de' : 'en'];
  const fill = (text, ...values) => values.reduce((all, value, i) => all.replace(`{${i}}`, value), text);
  const call = (action, data = {}) => hass().callWS({ type: 'chatassistant/dream_post', action, ...data });
  const day = seconds => new Date(seconds * 1000).toLocaleDateString(german ? 'de' : 'en', { day: 'numeric', month: 'long' });
  const button = (text, onclick, className = '', name = null) =>
    el('button', { type: 'button', onclick, className }, name && icon(name), text);
  const admin = hass().user?.is_admin === true;
  const urls = new Set(), heard = new Set();
  let state, dream = 'moon', take = null, recording = null, sending = false, closed = false;

  const host = document.createElement('div');
  const main = el('main', {}, el('p', { role: 'status', textContent: t.loading }));
  const dialog = el('dialog', { 'aria-label': t.title }, el('header', {}, el('h2', { textContent: t.title }),
    el('button', { type: 'button', 'aria-label': t.close, onclick: () => dialog.close() }, icon('close'))), main);
  host.attachShadow({ mode: 'open' }).append(el('style', { textContent: STYLE }), dialog);
  document.body.append(host);
  dialog.onclose = () => {
    closed = true;
    recording?.cancel();
    for (const url of urls) URL.revokeObjectURL(url);
    host.remove();
  };
  dialog.showModal();

  const status = el('p', { className: 'status', role: 'status' });
  const say = (text = '', error = false) => {
    status.textContent = text;
    status.className = error ? 'status error' : 'status';
  };
  const explain = error => say({ dream_post_full: t.full, dream_post_off: t.off }[error?.translation_key ?? error?.code] ?? t.failed, true);
  const player = blob => {
    const url = URL.createObjectURL(blob);
    urls.add(url);
    return el('audio', { controls: true, src: url });
  };

  const settings = el('div'), create = el('div'), list = el('div');

  // ── Settings, administrators only ──
  const configure = async (field, data) => {
    field.disabled = true;
    try { state = await call('configure', data); } catch (error) { explain(error); }
    draw();
  };
  const drawSettings = () => {
    const { enabled, night } = state.settings;
    if (!admin) return settings.replaceChildren();
    const hour = (label, index) => el('label', {}, label, el('select', {
      onchange() { void configure(this, { night: night.map((v, i) => i === index ? Number(this.value) : v) }); },
    }, Array.from({ length: 24 }, (_, n) => el('option', { value: String(n), selected: n === night[index], textContent: fill(t.hour, n) }))));
    settings.replaceChildren(el('div', { className: 'settings' },
      el('label', { className: 'switch' }, el('span', {}, t.enable, el('small', { textContent: t.enableHint })),
        el('input', { type: 'checkbox', role: 'switch', checked: enabled, onchange() { void configure(this, { enabled: this.checked }); } })),
      enabled && el('p', {}, t.night, el('small', { textContent: t.nightHint })),
      enabled && el('div', { className: 'hours' }, hour(t.from, 0), hour(t.to, 1))));
  };

  // ── A new jar ──
  const start = async () => {
    say();
    if (recording) return recording.stop();
    if (!window.MediaRecorder || !navigator.mediaDevices?.getUserMedia) return say(t.noRecorder, true);
    let stream, cancelled = false;
    const release = () => stream?.getTracks().forEach(track => track.stop());
    recording = { stop() {}, cancel() { cancelled = true; } };
    try { stream = await capture(); } catch {
      recording = null;
      return say(t.noMicrophone, true);
    }
    if (cancelled) return release();
    const chunks = [], seconds = state.settings.max_seconds;
    let recorder, timer;
    const done = () => {
      clearInterval(timer);
      release();
      recording = null;
    };
    try {
      ({ recorder } = record(stream));
      recorder.ondataavailable = ({ data }) => { if (data?.size) chunks.push(data); };
      recorder.onstop = async () => {
        done();
        if (cancelled) return;
        try {
          const decoder = new OfflineAudioContext(1, 1, RATE);
          const sound = await decoder.decodeAudioData(await new Blob(chunks).arrayBuffer());
          const samples = level(Array.from({ length: sound.numberOfChannels }, (_, i) => sound.getChannelData(i)), seconds);
          take = samples && { blob: new Blob([wav(samples)], { type: 'audio/wav' }), seconds: samples.length / RATE };
        } catch { take = null; }
        if (closed) return;
        drawCreate();
        if (!take) say(t.short, true);
      };
      recorder.start(1000);
    } catch {
      done();
      drawCreate();
      return say(t.failed, true);
    }
    const began = performance.now();
    const finish = () => { if (recorder.state !== 'inactive') recorder.stop(); };
    recording = { stop: finish, cancel() { cancelled = true; finish(); } };
    take = null;
    drawCreate();
    timer = setInterval(() => {
      const left = seconds - (performance.now() - began) / 1000;
      const meter = create.querySelector('progress'), clock = create.querySelector('[data-clock]');
      if (meter) meter.value = seconds - left;
      if (clock) clock.textContent = fill(t.left, Math.max(0, Math.ceil(left)));
      if (left <= 0) finish();
    }, 250);
  };
  const send = async () => {
    if (sending || !take) return;
    sending = true;
    say(t.sending);
    drawCreate();
    try {
      const form = new FormData();
      form.append('dream', dream);
      form.append('seconds', take.seconds.toFixed(1));
      form.append('file', take.blob, 'jar.wav');
      const response = await within(hass().fetchWithAuth('/api/chatassistant/dream_post', { method: 'POST', body: form }), 60000);
      const jar = await response.json().catch(() => ({}));
      if (!response.ok) throw jar;
      take = null; // it is stored; a second try must not send it twice
      // A parent has just heard the own recording.
      state = await call(...admin ? ['release', { jar_id: jar.id }] : ['list']);
      say(admin ? t.sentNow : t.sent);
    } catch (error) { explain(error); }
    sending = false;
    if (!closed) draw();
  };
  const drawCreate = () => {
    if (!state.settings.enabled) return create.replaceChildren(!admin && el('p', { textContent: t.off }));
    create.replaceChildren(el('h3', { textContent: t.newJar }),
      el('fieldset', { className: 'dreams', disabled: sending }, el('legend', { textContent: t.dream }),
        Object.entries(t.dreams).map(([id, name]) => el('label', {},
          el('input', { type: 'radio', name: 'dream', value: id, checked: id === dream, onchange() { dream = id; } }),
          icon(DREAM_ICONS[id]), name))),
      el('div', { style: 'margin-top:12px' }, take ? [
        el('small', { textContent: t.recorded }), player(take.blob),
        el('div', { className: 'row', style: 'margin-top:8px' },
          el('button', { type: 'button', disabled: sending, onclick: start }, icon('microphone'), t.again),
          el('button', { type: 'button', className: 'main', disabled: sending, onclick: send }, icon('creation'), admin ? t.sendNow : t.send)),
      ] : [
        button(recording ? t.stop : t.record, start, recording ? 'wide recording' : 'wide main', recording ? 'stop' : 'microphone'),
        recording && el('progress', { max: state.settings.max_seconds, value: 0, 'aria-label': t.record }),
        recording && el('small', { 'data-clock': '', textContent: fill(t.left, state.settings.max_seconds) }),
      ]));
  };

  // ── All jars this user may see ──
  const change = async (action, data) => {
    say();
    try { state = await call(action, data); } catch (error) { explain(error); }
    if (!closed) draw();
  };
  const nameOf = jar => jar.own ? t.you
    : Object.entries(hass().states ?? {}).find(([id, person]) =>
      jar.sender && id.startsWith('person.') && person.attributes?.user_id === jar.sender)?.[1].attributes.friendly_name || t.someone;
  const row = jar => {
    const release = admin && !jar.released && button(t.release, () => change('release', { jar_id: jar.id }), 'main', 'check');
    if (release) release.disabled = !heard.has(jar.id);
    const hint = release && el('small', { textContent: t.releaseHint, hidden: heard.has(jar.id) });
    const sound = el('div', { hidden: true });
    const listen = button(t.listen, async () => {
      listen.disabled = true;
      try {
        const response = await within(hass().fetchWithAuth(`/api/chatassistant/dream_post/${jar.id}`), LOAD_MS);
        if (!response.ok) throw Error(`HTTP ${response.status}`);
        const audio = player(await within(response.blob(), LOAD_MS));
        audio.onplaying = () => {
          heard.add(jar.id);
          if (release) release.disabled = !(hint.hidden = true);
        };
        sound.replaceChildren(audio);
        sound.hidden = false;
        listen.hidden = true;
        // Some browsers want a second tap, then the controls are there.
        audio.play().catch(() => audio.focus());
      } catch (error) {
        listen.disabled = false;
        explain(error);
      }
    }, '', 'play');
    const remove = (admin || jar.own) && button(t.remove, () => {
      if (remove.dataset.sure) return void change('delete', { jar_id: jar.id });
      remove.dataset.sure = '1';
      remove.lastChild.textContent = t.sure;
    }, '', 'delete-outline');
    const phase = !jar.released ? t.waiting : jar.opened_at === null ? t.ready : fill(t.opened, day(jar.opened_at));
    return el('li', { className: jar.released ? '' : 'waiting' },
      el('div', { className: 'jar' }, icon(DREAM_ICONS[jar.dream] ?? 'creation'),
        el('div', {}, nameOf(jar), el('small', {
          textContent: [t.dreams[jar.dream], fill(t.seconds, Math.round(jar.seconds)), day(jar.created)].filter(Boolean).join(' · '),
        }), el('small', { textContent: phase }))),
      sound,
      admin && jar.released && el('label', { className: 'switch' },
        el('span', {}, t.keep, jar.expires && el('small', { textContent: fill(t.keepHint, day(jar.expires)) })),
        el('input', { type: 'checkbox', role: 'switch', checked: jar.kept, onchange() { void change('keep', { jar_id: jar.id, keep: this.checked }); } })),
      hint, el('div', { className: 'row' }, listen, release, remove));
  };
  const drawList = () => {
    const { jars, settings: { max_jars: most } } = state;
    if (!jars.length && !state.settings.enabled) return list.replaceChildren();
    // What waits for a parent comes first.
    const sorted = [...jars].sort((a, b) => a.released - b.released);
    list.replaceChildren(el('h3', {}, t.jars, admin && el('small', { textContent: fill(t.count, jars.length, most) })),
      jars.length ? el('ul', {}, sorted.map(row)) : el('p', { textContent: t.empty }));
  };
  const draw = () => {
    drawSettings();
    drawCreate();
    drawList();
  };

  try {
    state = await call('list');
  } catch {
    main.replaceChildren(el('p', { className: 'error', role: 'alert', textContent: t.failed }));
    return;
  }
  main.replaceChildren(el('p', { textContent: t.intro }), settings, create, status, list);
  draw();
}
