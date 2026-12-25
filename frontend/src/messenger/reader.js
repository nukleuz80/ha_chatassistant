// ---- Read aloud (v2.57.0) ----------------------------------------------
// Messages are spoken with Home Assistant's own text-to-speech (Nabu Casa
// first). Nothing is stored; text goes only to the chosen TTS engine.
const CA_READ_LONG = 300;
const CA_READ_PRESS_MS = 450;
const CA_TELEGRAM_REACTION_POLL_MS = 20000;
const CA_MESSENGER_TYPING_INTERVAL_MS = 4500;
// Network switch (Wi-Fi <-> mobile): renegotiate instead of hanging up and
// end the call only when nothing works for this long (v2.59.0)
const CA_RECONNECT_MS = 30000;
const CA_RESTART_RETRY_MS = 7000;
const CA_READ_CHUNK = 400;
const CA_READ_SILENT = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';

function caReadEngine(hass) {
  const states = (hass && hass.states) || {};
  if (states['tts.home_assistant_cloud']) return 'tts.home_assistant_cloud';
  return Object.keys(states).find((id) => id.startsWith('tts.')) || '';
}

function caReadLanguage(hass) {
  const lang = String((hass && ((hass.locale && hass.locale.language) || hass.language)) || 'de');
  if (lang.includes('-')) return lang;
  return { de: 'de-DE', en: 'en-US', fr: 'fr-FR', it: 'it-IT', es: 'es-ES', nl: 'nl-NL' }[lang] || '';
}

function caReadClean(text) {
  return String(text || '')
    .replace(/https?:\/\/\S+/g, 'Link')
    .replace(/[*_~`]+/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

// Split at sentence ends so pause/next stay responsive in long messages
function caReadChunks(text, max = CA_READ_CHUNK) {
  const out = [];
  let rest = text;
  while (rest.length > max) {
    let cut = Math.max(rest.lastIndexOf('. ', max), rest.lastIndexOf('! ', max), rest.lastIndexOf('? ', max));
    if (cut < max / 3) cut = rest.lastIndexOf(' ', max);
    if (cut < max / 3) cut = max;
    out.push(rest.slice(0, cut + 1).trim());
    rest = rest.slice(cut + 1).trim();
  }
  if (rest) out.push(rest);
  return out;
}

function caReadDescribe(m, limit) {
  const media = { photo: caT('Foto'), video: caT('Video'), voice: caT('Sprachnachricht'), audio: caT('Audio'), document: caT('Dokument'), sticker: caT('Sticker') }[m.media] || (m.media ? caT('Anhang') : '');
  let text = caReadClean(m.text || (typeof m.transcript === 'string' ? m.transcript : ''));
  if (m.media === 'document' && m.file && m.file.name) text = `${m.file.name}${text ? `. ${text}` : ''}`;
  if (limit && text.length > limit) {
    const cut = text.lastIndexOf(' ', 200);
    text = caT('{0} … lange Nachricht, einzeln anhören.', text.slice(0, cut > 80 ? cut : 200));
  }
  if (media && text) return `${media}: ${text}`;
  return media || text;
}

class CaReader {
  constructor(onChange) {
    this._onChange = onChange;
    this._audio = new Audio();
    this._audio.preload = 'auto';
    // The silent unlock clip ends on its own; that must not count as a finished
    // message, or the reader stops before the speech arrives (v2.58.3)
    this._audio.addEventListener('ended', () => { if (this.active && !this._isSilent()) this._next(); });
    this._audio.addEventListener('error', () => { if (this.active && !this._unlocking && !this._isSilent()) this._next(); });
    this._queue = [];
    this._urls = new Map();
    this.active = false;
    this.paused = false;
    this.label = '';
    this._run = 0;
  }

  _isSilent() {
    return String(this._audio.currentSrc || this._audio.src || '').startsWith('data:');
  }

  // Must run inside the click: iOS only allows sound started by a tap
  unlock() {
    this._unlocking = true;
    this._audio.src = CA_READ_SILENT;
    const done = () => { this._unlocking = false; };
    const p = this._audio.play();
    if (p && p.then) p.then(done, done); else done();
  }

  start(hass, items, opts = {}) {
    this.stop(false);
    this._hass = hass;
    this._engine = opts.engine || caReadEngine(hass);
    if (!this._engine) throw new Error(caT('Keine Sprachausgabe (TTS) in Home Assistant eingerichtet.'));
    this._language = opts.language || caReadLanguage(hass);
    this._queue = items.filter((it) => it && it.text);
    this._run += 1;
    this.active = this._queue.length > 0;
    this.paused = false;
    this._next(true);
  }

  async _url(text) {
    if (this._urls.has(text)) return this._urls.get(text);
    const body = { engine_id: this._engine, message: text };
    if (this._language) body.language = this._language;
    const p = this._hass.callApi('POST', 'tts_get_url', body).then((res) => res.path || res.url);
    this._urls.set(text, p);
    p.catch(() => { if (this._urls.get(text) === p) this._urls.delete(text); });
    return p;
  }

  async _next(first = false) {
    if (!first && this._current && typeof this._current.done === 'function') this._current.done();
    const run = this._run;
    const item = this._queue.shift();
    this._current = item || null;
    if (!item) { this.stop(); return; }
    this.label = item.label || this.label;
    this._changed();
    if (this._queue[0]) this._url(this._queue[0].text).catch(() => {});
    try {
      const url = await this._url(item.text);
      if (run !== this._run) return;
      this._audio.src = url;
      if (!this.paused) await this._audio.play();
    } catch (err) {
      if (run !== this._run) return;
      if (typeof this._onChange === 'function') this._onChange(this, (err && err.message) || caT('Vorlesen ging nicht.'));
      this.stop();
    }
  }

  togglePause() {
    if (!this.active) return;
    this.paused = !this.paused;
    if (this.paused) this._audio.pause(); else this._audio.play().catch(() => {});
    this._changed();
  }

  forget(matches) {
    const current = this._current;
    const removed = this._queue.filter(matches);
    this._queue = this._queue.filter((item) => !matches(item));
    for (const item of removed) {
      this._urls.delete(item.text);
      if (item.done) {
        const last = [current, ...this._queue].findLast((it) =>
          it && it.group === item.group && !matches(it));
        if (last) last.done = item.done;
      }
    }
    if (!current || !matches(current)) return;
    this._urls.delete(current.text);
    this._run += 1;
    this._current = null;
    this._audio.pause();
    this._audio.removeAttribute('src');
    this._audio.load();
    this._next(true);
  }

  // Skip the rest of the current chat (items share a group)
  skipGroup() {
    if (!this.active) return;
    const group = this._current && this._current.group;
    if (this._current && typeof this._current.done === 'function') this._current.done();
    this._current = null;
    while (group && this._queue[0] && this._queue[0].group === group) {
      const it = this._queue.shift();
      if (typeof it.done === 'function') it.done();
    }
    this._audio.pause();
    this.paused = false;
    this._next(true);
  }

  stop(notify = true) {
    this._run += 1;
    this._queue = [];
    this._current = null;
    this.active = false;
    this.paused = false;
    this.label = '';
    try { this._audio.pause(); } catch (err) { /* nothing playing */ }
    this._urls.clear();
    if (notify) this._changed();
  }

  _changed() {
    if (typeof this._onChange === 'function') this._onChange(this, null);
  }
}

