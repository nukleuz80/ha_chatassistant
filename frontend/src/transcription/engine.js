import { caEscape } from '../core/escape.js';
import { caExperimentalBadge } from '../core/helpers.js';
import { caT } from '../core/i18n.js';
import { CA_STT_FRAME, CaResampler, CaVad, caFloatToPcm16 } from './vad.js';

const CA_STT_WORKLET = `
class CaSttTap extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buf = new Float32Array(1024);
    this.fill = 0;
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) {
      let i = 0;
      while (i < ch.length) {
        const n = Math.min(this.buf.length - this.fill, ch.length - i);
        this.buf.set(ch.subarray(i, i + n), this.fill);
        this.fill += n;
        i += n;
        if (this.fill === this.buf.length) {
          this.port.postMessage(this.buf.slice(0));
          this.fill = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor('ca-stt-tap', CaSttTap);
`;

// One sentence = one websocket subscription; audio goes as binary messages
export class CaSttSegment {
  constructor(engine, seq) {
    this.engine = engine;
    this.seq = seq;
    this.handlerId = null;
    this.pending = [];
    this.ended = false;
    this.done = false;
    this.unsub = null;
    this._batch = [];
    this._batchLen = 0;
  }

  async open(hass, language) {
    try {
      this.unsub = await hass.connection.subscribeMessage(
        (ev) => this._onEvent(ev),
        language ? { type: 'chatassistant/stt/stream', language } : { type: 'chatassistant/stt/stream' },
        { resubscribe: false }
      );
    } catch (err) {
      this.done = true;
      this.engine._segmentFailed(this, (err && err.code) || 'open_failed');
    }
  }

  _onEvent(ev) {
    if (ev.type === 'ready') {
      this.handlerId = ev.handler_id;
      for (const chunk of this.pending) this._send(chunk);
      this.pending = [];
      if (this.ended) this._send(null);
      return;
    }
    if (ev.type === 'result' || ev.type === 'error') {
      this.done = true;
      this._close();
      if (ev.type === 'result') this.engine._segmentResult(this, ev.text || '');
      else this.engine._segmentFailed(this, ev.code || 'error');
    }
  }

  push(pcm16) {
    if (this.ended || this.done) return;
    this._batch.push(pcm16);
    this._batchLen += pcm16.length;
    if (this._batchLen >= CA_STT_FRAME * 5) this._flush(); // 100 ms per message
  }

  _flush() {
    if (!this._batchLen) return;
    const merged = new Int16Array(this._batchLen);
    let o = 0;
    for (const b of this._batch) { merged.set(b, o); o += b.length; }
    this._batch = [];
    this._batchLen = 0;
    if (this.handlerId === null) this.pending.push(merged);
    else this._send(merged);
  }

  end() {
    if (this.ended) return;
    this._flush();
    this.ended = true;
    if (this.handlerId !== null) this._send(null);
  }

  _send(pcm16) {
    const socket = this.engine._socket();
    if (!socket || socket.readyState !== 1) return;
    const bytes = pcm16 ? new Uint8Array(pcm16.buffer, pcm16.byteOffset, pcm16.byteLength) : null;
    const msg = new Uint8Array(1 + (bytes ? bytes.length : 0));
    msg[0] = this.handlerId;
    if (bytes) msg.set(bytes, 1);
    try { socket.send(msg); } catch (err) { /* connection lost */ }
  }

  _close() {
    const unsub = this.unsub;
    this.unsub = null;
    if (unsub) Promise.resolve().then(() => unsub()).catch(() => {});
  }

  abort() {
    this.end();
    this.done = true;
    this._close();
  }
}

export class TranscriptionEngine {
  constructor({ onLocal, onChange, getHass } = {}) {
    this._onLocal = onLocal || (() => {});
    this._onChange = onChange || (() => {});
    this._getHass = getHass || (() => null);
    this._lines = [];
    this._log = []; // every finished line of the call, for the history (v2.11.50)
    this.mode = 'off'; // active way: 'ha' | 'browser' | 'off'
    this.status = 'idle'; // idle | listening | speaking | muted | error | unavailable
    this.statusText = '';
    this._wanted = 'auto';
    this._info = null;
    this._infoAt = 0;
    this._muted = false;
    this._running = false;
    this._seq = 0;
    this._segments = new Set();
    this._results = new Map();
    this._nextOut = 1;
    this._failures = 0;
    this._ctx = null;
    this._recognition = null;
    this._lastInterimSent = 0;
    this._interimTimer = null;
    this._sweep = null;
    this._speaker = 'Ich';
    this._hideOutput = false;
    this._requireHa = false;
    this._haOnly = false;
  }

  // 'auto' | 'ha' | 'browser' | 'off' (card option overrides the integration)
  configure(mode) {
    this._wanted = mode || 'auto';
  }

  async _loadInfo() {
    const hass = this._getHass();
    if (!hass || !hass.connection) return null;
    if (this._info && Date.now() - this._infoAt < 60000) return this._info;
    try {
      this._info = await hass.connection.sendMessagePromise({ type: 'chatassistant/stt/info' });
    } catch (err) {
      this._info = { available: false, error: 'old_backend', call_mode: 'auto' };
    }
    this._infoAt = Date.now();
    return this._info;
  }

  get engineName() {
    return this._info?.engine_name || 'Home Assistant';
  }

  _language() {
    const info = this._info || {};
    if (info.language) return info.language;
    const hass = this._getHass();
    const lang = (hass && (hass.locale && hass.locale.language || hass.language)) || navigator.language || 'de';
    return lang.includes('-') ? lang : `${lang}-${lang.toUpperCase()}`;
  }

  // iOS only runs an AudioContext created or resumed inside a tap. start()
  // waits for the backend first, so the tap handler calls this beforehand
  // (v2.11.49)
  prime() {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    try {
      if (!this._primedCtx || this._primedCtx.state === 'closed') this._primedCtx = new Ctx();
      if (this._primedCtx.state === 'suspended') this._primedCtx.resume().catch(() => {});
    } catch (err) {
      this._primedCtx = null;
    }
  }

  async start(stream, muted = false, options = {}) {
    this.stop();
    this._running = true;
    this._muted = !!muted;
    this._speaker = options.speaker || 'Ich';
    this._hideOutput = Boolean(options.hideOutput);
    this._requireHa = Boolean(options.requireHa);
    const runId = ++this._runId;
    const info = await this._loadInfo();
    if (!this._running || runId !== this._runId) return;
    let wanted = this._wanted;
    if (wanted === 'auto') wanted = (info && info.call_mode) || 'auto';
    const hasBrowser = !!(window.SpeechRecognition || window.webkitSpeechRecognition);
    const hasHa = !!(info && info.available) && !!stream && stream.getAudioTracks().length > 0
      && !!(window.AudioContext || window.webkitAudioContext);
    let mode = 'off';
    if (this._requireHa) mode = hasHa ? 'ha' : 'off';
    // 'ha' never falls back to the browser: Chrome sends the audio to Google (D8)
    else if (wanted === 'ha') mode = hasHa ? 'ha' : 'off';
    else if (wanted === 'browser') mode = hasBrowser ? 'browser' : (hasHa ? 'ha' : 'off');
    else if (wanted !== 'off') mode = hasHa ? 'ha' : (hasBrowser ? 'browser' : 'off');
    this.mode = mode;
    this._haOnly = this._requireHa || wanted === 'ha';
    this._sweep = setInterval(() => this._expire(), 2000);
    if (mode === 'ha') {
      this._setStatus('listening', caT('Untertitel: {0}', this.engineName));
      await this._startHa(stream, runId);
    } else if (mode === 'browser') {
      this._setStatus('listening', caT('Untertitel: Browser-Spracherkennung'));
      this._startBrowser();
    } else {
      this._setStatus(wanted === 'off' ? 'idle' : 'unavailable',
        wanted === 'off' ? '' : caT('Untertitel nicht verfügbar'));
    }
  }

  stop() {
    this._running = false;
    this._runId = (this._runId || 0) + 1;
    if (this._sweep) { clearInterval(this._sweep); this._sweep = null; }
    if (this._interimTimer) { clearTimeout(this._interimTimer); this._interimTimer = null; }
    for (const seg of this._segments) seg.abort();
    this._segments.clear();
    this._results.clear();
    this._current = null;
    if (this._ctx) {
      try { this._ctx.close(); } catch (err) { /* already closed */ }
      this._ctx = null;
    }
    if (this._recognition) {
      const rec = this._recognition;
      this._recognition = null;
      try { rec.abort(); } catch (err) { /* not started */ }
    }
    this._lines = [];
    this.mode = 'off';
    this.status = 'idle';
    this.statusText = '';
    this._failures = 0;
  }

  setMuted(muted) {
    this._muted = !!muted;
    if (!this._running) return;
    if (this._muted) {
      if (this._current) { this._current.end(); this._current = null; }
      if (this._vad) this._vad._reset();
      if (!this._hideOutput) this._dropLive(this._speaker);
      if (this._recognition) {
        const rec = this._recognition;
        this._recognition = null;
        try { rec.abort(); } catch (err) { /* ignore */ }
      }
      this._setStatus('muted', caT('Stumm – keine Untertitel'));
    } else {
      if (this.mode === 'browser' && !this._recognition) this._startBrowser();
      this._setStatus('listening', this.mode === 'ha' ? caT('Untertitel aktiv') : caT('Untertitel: Browser-Spracherkennung'));
    }
  }

  // ---- Home Assistant speech-to-text ------------------------------------

  _socket() {
    const hass = this._getHass();
    return hass && hass.connection && hass.connection.socket;
  }

  async _startHa(stream, runId) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    let ctx;
    try {
      ctx = (this._primedCtx && this._primedCtx.state !== 'closed') ? this._primedCtx : new Ctx();
      this._primedCtx = null;
    } catch (err) {
      this._fallbackToBrowser('audio');
      return;
    }
    this._ctx = ctx;
    if (ctx.state === 'suspended') {
      try { await ctx.resume(); } catch (err) { /* checked below */ }
    }
    if (ctx.state !== 'running') {
      // Audio blocked (no tap): rather browser recognition than silence
      console.warn('[ChatAssistant] AudioContext state', ctx.state, '– using browser recognition');
      this._fallbackToBrowser('audio_suspended');
      return;
    }
    const source = ctx.createMediaStreamSource(new MediaStream(stream.getAudioTracks()));
    this._resampler = new CaResampler(ctx.sampleRate);
    this._vad = new CaVad({ maxFrames: Math.min(750, ((this._info && this._info.max_seconds) || 30) * 50 - 50) });
    this._frameBuf = new Float32Array(CA_STT_FRAME);
    this._frameFill = 0;
    const onAudio = (samples) => {
      if (!this._running || runId !== this._runId) return;
      this._onSamples(samples);
    };
    let tapped = false;
    if (ctx.audioWorklet && window.AudioWorkletNode) {
      let url = null;
      try {
        url = URL.createObjectURL(new Blob([CA_STT_WORKLET], { type: 'application/javascript' }));
        await ctx.audioWorklet.addModule(url);
        if (runId !== this._runId) return;
        const node = new AudioWorkletNode(ctx, 'ca-stt-tap');
        node.port.onmessage = (e) => onAudio(e.data);
        source.connect(node);
        // A silent sink keeps the graph running without echoing the microphone
        const sink = ctx.createGain();
        sink.gain.value = 0;
        node.connect(sink).connect(ctx.destination);
        tapped = true;
      } catch (err) {
        console.debug('[ChatAssistant] AudioWorklet not usable, using ScriptProcessor', err);
      } finally {
        if (url) URL.revokeObjectURL(url);
      }
    }
    if (!tapped && ctx.createScriptProcessor) {
      const proc = ctx.createScriptProcessor(4096, 1, 1);
      proc.onaudioprocess = (e) => onAudio(new Float32Array(e.inputBuffer.getChannelData(0)));
      const sink = ctx.createGain();
      sink.gain.value = 0;
      source.connect(proc);
      proc.connect(sink).connect(ctx.destination);
      tapped = true;
    }
    if (!tapped) {
      this._fallbackToBrowser('audio');
      return;
    }
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});
  }

  _onSamples(samples) {
    const out = this._resampler.process(samples);
    let i = 0;
    while (i < out.length) {
      const take = Math.min(CA_STT_FRAME - this._frameFill, out.length - i);
      this._frameBuf.set(out.subarray(i, i + take), this._frameFill);
      this._frameFill += take;
      i += take;
      if (this._frameFill === CA_STT_FRAME) {
        this._onFrame(this._frameBuf.slice(0));
        this._frameFill = 0;
      }
    }
  }

  _onFrame(frame) {
    if (this._muted) return;
    for (const ev of this._vad.feed(frame)) {
      if (ev.type === 'start') {
        const seg = new CaSttSegment(this, ++this._seq);
        this._segments.add(seg);
        this._current = seg;
        seg.open(this._getHass(), this._info && this._info.language);
        for (const f of ev.frames) seg.push(caFloatToPcm16([f]));
        if (!this._hideOutput) this._setLive(this._speaker, '🎙️ …');
        this._setStatus('speaking', caT('Hört zu …'));
      } else if (ev.type === 'frame') {
        if (this._current) this._current.push(caFloatToPcm16([ev.frame]));
      } else if (ev.type === 'end') {
        if (this._current) this._current.end();
        this._current = null;
        this._setStatus('listening', caT('Untertitel aktiv'));
      }
    }
  }

  // Results arrive per sentence; show them in the order they were spoken
  _segmentResult(seg, text) {
    this._failures = 0;
    this._results.set(seg.seq, text);
    this._drainResults();
  }

  _segmentFailed(seg, code) {
    this._results.set(seg.seq, '');
    this._drainResults();
    if (code === 'too_many_streams') return;
    this._failures += 1;
    console.warn('[ChatAssistant] Speech-to-text error:', code);
    if (code === 'no_engine' || code === 'unsupported_language' || code === 'unsupported_format'
        || code === 'unknown_command' || this._failures >= 3) {
      this._info = null;
      this._fallbackToBrowser(code);
    } else {
      this._setStatus('error', caT('Spracherkennung hakt …'));
    }
  }

  _drainResults() {
    while (this._results.has(this._nextOut)) {
      const text = (this._results.get(this._nextOut) || '').trim();
      this._results.delete(this._nextOut);
      for (const seg of this._segments) if (seg.seq === this._nextOut) this._segments.delete(seg);
      this._nextOut += 1;
      if (text) {
        this._commit(this._speaker, text);
        this._onLocal(text, true);
      }
    }
    const stillOpen = [...this._segments].some((s) => !s.done && s !== this._current);
    if (!stillOpen && !this._current && !this._hideOutput) this._dropLive(this._speaker);
    this._onChange();
  }

  _fallbackToBrowser(reason) {
    if (!this._running) return;
    for (const seg of this._segments) seg.abort();
    this._segments.clear();
    this._results.clear();
    this._current = null;
    if (this._ctx) {
      try { this._ctx.close(); } catch (err) { /* ignore */ }
      this._ctx = null;
    }
    if (!this._hideOutput) this._dropLive(this._speaker);
    if (!this._requireHa && !this._haOnly && (window.SpeechRecognition || window.webkitSpeechRecognition)) {
      this.mode = 'browser';
      this._setStatus('listening', caT('Untertitel: Browser-Spracherkennung'));
      if (!this._muted) this._startBrowser();
    } else {
      this.mode = 'off';
      this._setStatus('unavailable', caT('Untertitel nicht verfügbar ({0})', reason));
    }
  }

  // ---- Browser speech recognition ----------------------------------------

  _startBrowser() {
    const SpeechRecClass = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecClass || this._muted || this._recognition) return;
    let rec;
    try {
      rec = new SpeechRecClass();
    } catch (err) {
      this._setStatus('unavailable', caT('Untertitel nicht verfügbar'));
      return;
    }
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = this._language();
    let errors = 0;
    rec.onresult = (event) => {
      errors = 0;
      let finalText = '';
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        const r = event.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interim += r[0].transcript;
      }
      finalText = finalText.trim();
      interim = interim.trim();
      if (finalText) {
        this._commit(this._speaker, finalText);
        this._onLocal(finalText, true);
        if (this._interimTimer) { clearTimeout(this._interimTimer); this._interimTimer = null; }
      }
      if (interim) {
        if (!this._hideOutput) this._setLive(this._speaker, interim);
        this._sendInterim(interim);
      }
      this._onChange();
    };
    rec.onerror = (e) => {
      errors += 1;
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed' || e.error === 'language-not-supported') {
        this._recognition = null;
        this._setStatus('unavailable', e.error === 'language-not-supported'
          ? caT('Sprache vom Browser nicht unterstützt') : caT('Browser erlaubt keine Spracherkennung'));
      } else if (e.error !== 'no-speech' && e.error !== 'aborted') {
        console.warn('[ChatAssistant] Speech event:', e.error);
      }
    };
    rec.onend = () => {
      if (this._recognition !== rec || !this._running || this._muted) return;
      // Chrome ends after silence or network hiccups: restart, slower after errors
      setTimeout(() => {
        if (this._recognition !== rec) return;
        try { rec.start(); } catch (err) { /* already running */ }
      }, Math.min(5000, 250 * 2 ** Math.min(errors, 4)));
    };
    this._recognition = rec;
    try {
      rec.start();
    } catch (err) {
      this._recognition = null;
      console.warn('[ChatAssistant] Speech error:', err);
    }
  }

  // Interim words reach the partner at most every 400 ms
  _sendInterim(text) {
    this._pendingInterim = text;
    if (this._interimTimer) return;
    const wait = Math.max(0, 400 - (Date.now() - this._lastInterimSent));
    this._interimTimer = setTimeout(() => {
      this._interimTimer = null;
      if (!this._running || !this._pendingInterim) return;
      this._lastInterimSent = Date.now();
      this._onLocal(this._pendingInterim, false);
      this._pendingInterim = '';
    }, wait);
  }

  // ---- subtitle lines ----------------------------------------------------

  // Peer text: interim updates replace the live line of that speaker
  addSubtitle(sender, text, isFinal = true) {
    const clean = String(text || '').trim();
    if (!clean) return;
    if (isFinal) this._commit(sender, clean);
    else this._setLive(sender, clean);
  }

  _setLive(sender, text) {
    const line = this._lines.find((l) => l.sender === sender && !l.final);
    if (line) {
      line.text = text;
      line.ts = Date.now();
    } else {
      this._lines.push({ sender, text, final: false, ts: Date.now() });
    }
    this._trim();
  }

  _dropLive(sender) {
    this._lines = this._lines.filter((l) => l.final || l.sender !== sender);
  }

  _commit(sender, text) {
    this._log.push({ sender, text, time: Date.now() / 1000 });
    if (this._log.length > 2000) this._log.shift();
    let line = this._lines.find((l) => l.sender === sender && !l.final);
    if (line) {
      line.text = text;
      line.final = true;
      line.ts = Date.now();
      // Keep the order of speaking: move the finished line behind older ones
      this._lines = this._lines.filter((l) => l !== line);
      const firstLive = this._lines.findIndex((l) => !l.final);
      if (firstLive === -1) this._lines.push(line);
      else this._lines.splice(firstLive, 0, line);
    } else {
      const firstLive = this._lines.findIndex((l) => !l.final);
      const entry = { sender, text, final: true, ts: Date.now() };
      if (firstLive === -1) this._lines.push(entry);
      else this._lines.splice(firstLive, 0, entry);
      line = entry;
    }
    this._trim();
    if (sender !== 'Ich') this._translateLine(line);
  }

  // Live translation of peer captions into the household language (1.1.0).
  // Only shown on screen; the saved transcript keeps the spoken words.
  async _translateLine(line) {
    const hass = this._getHass();
    if (!hass || !hass.connection || !line) return;
    if (!this._tlInfo || Date.now() - (this._tlInfoAt || 0) > 60000) {
      this._tlInfoAt = Date.now();
      try {
        this._tlInfo = await hass.connection.sendMessagePromise({ type: 'chatassistant/translate/info' });
      } catch (_err) {
        this._tlInfo = { enabled: false };
      }
    }
    if (!this._tlInfo?.enabled || !this._tlInfo.auto) return;
    const source = line.text;
    try {
      const res = await hass.connection.sendMessagePromise({
        type: 'chatassistant/translate/text', text: source.slice(0, 2000), skip_native: true,
      });
      if (!res || !res.text || res.language === res.target || line.text !== source) return;
      line.translation = res.text;
      line.tlLang = String(res.language || '').toUpperCase();
      line.ts = Date.now();
      this._onChange();
    } catch (_err) {
      // Captions stay untranslated; the call goes on.
    }
  }

  clearLog() {
    this._log = [];
  }

  get log() {
    return this._log.slice();
  }

  _trim() {
    const live = this._lines.filter((l) => !l.final);
    const finals = this._lines.filter((l) => l.final).slice(-Math.max(1, 4 - live.length));
    this._lines = this._lines.filter((l) => !l.final || finals.includes(l));
  }

  // Finished lines fade out after 15 s of quiet; live lines after 8 s
  _expire() {
    const now = Date.now();
    const before = this._lines.length;
    this._lines = this._lines.filter((l) => now - l.ts < (l.final ? 15000 : 8000));
    if (this._lines.length !== before) this._onChange();
  }

  _setStatus(status, text) {
    this.status = status;
    this.statusText = text || '';
    this._statusAt = Date.now();
    this._onChange();
  }

  renderSubtitles(container) {
    if (!container) return;
    const showStatus = this.statusText && (
      ['error', 'unavailable', 'muted'].includes(this.status) || Date.now() - (this._statusAt || 0) < 4000);
    const status = showStatus
      ? `<div class="transcript-status ${this.status}"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${this._escape(this.statusText)}</div>` : '';
    container.innerHTML = status + this._lines.map((t) => `
      <div class="transcript-line ${t.sender === 'Ich' ? 'me' : 'peer'}${t.final ? '' : ' live'}">
        <span class="transcript-sender">${this._escape(t.sender === 'Ich' ? caT('Ich') : t.sender)}:</span>
        <span class="transcript-text${t.translation ? ' original' : ''}">${this._escape(t.text)}</span>
        ${t.translation ? `<div class="transcript-translation" title="${this._escape(caT('Automatisch übersetzt aus {0}', t.tlLang || ''))}"><ha-icon class="ca-i" icon="mdi:translate"></ha-icon> ${this._escape(t.translation)} ${caExperimentalBadge()}</div>` : ''}
      </div>
    `).join('');
    if (showStatus && !['error', 'unavailable', 'muted'].includes(this.status)) {
      clearTimeout(this._statusTimer);
      this._statusTimer = setTimeout(() => this._onChange(), 4100);
    }
  }

  _escape(str) {
    return caEscape(str);
  }
}

