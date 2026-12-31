'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const devices = source.match(/^const CA_DEV_KEYS.*$/m)[0] + source.slice(source.indexOf('function caDevicePref'), source.indexOf('function caDeviceLabel')) +
  source.slice(source.indexOf('function safeGetStorage'), source.indexOf('\n}\n', source.indexOf('function safeSetStorage')) + 3);
const code = devices + source.slice(source.indexOf('function caCameraStatusHtml'), source.indexOf('function caCameraTalkHtml')) +
  source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));

function load(globals = {}) {
  const ctx = { clearInterval, clearTimeout, setTimeout, setInterval() {}, performance, CA_VERSION: "test", window: new EventTarget(), crypto: globalThis.crypto, ...globals };
  // Zoom and photo need a real browser, see tests/ui/babyphone-zoom.test.mjs
  vm.runInNewContext(code + '\nCaBabyZoom = class { close() {} };\nObject.assign(this, { caBabyStart, caBabyReceivers, caAppBatteries, caBattery, CaSoundProfiles, CaNoiseDetector, CaBabyphone, CaCryDetector, CaCryMonitor, CaCryBuffer, CaSleepMusic, CaSleepSpeaker, CaBabyScreensaver, CA_NIGHT_SCENES });', ctx);
  // Most tests watch a single room.
  Object.defineProperty(ctx.CaBabyphone.prototype, 'only', { get() { return [...this.views.values()][0] ?? null; } });
  return ctx;
}

const options = { sensitivity: 60, duration: 1, cooldown: 5 };

test('noise requires continuous RMS above threshold and observes the cooldown', () => {
  const { CaNoiseDetector } = load();
  const noise = new CaNoiseDetector(options);
  const loud = [0.02, -0.02];
  // Too long without a look at the sound starts again.
  for (const t of [0, 500, 2100, 2600]) assert.equal(noise.sample(loud, t), false);
  assert.equal(noise.sample([0, 0], 2700), false);
  for (let t = 2800; t <= 8800; t += 100) {
    assert.equal(noise.sample(loud, t), t === 3800 || t === 8800);
  }
  const low = new CaNoiseDetector({ ...options, sensitivity: 10 });
  for (const t of [0, 500, 1000]) assert.equal(low.sample(loud, t), false);
});

test('a late permission grant after stop releases camera and mic without going live', async () => {
  let resolveMedia;
  const media = new Promise(resolve => { resolveMedia = resolve; });
  let asked;
  const requested = new Promise(resolve => { asked = resolve; });
  let stopped = 0;
  let closed = 0;
  const { CaBabyphone } = load({
    navigator: { mediaDevices: { getUserMedia: () => { asked(); return media; } } },
    AudioContext: class { close() { closed++; } },
    caT: String,
  });
  const commands = [];
  const monitor = new CaBabyphone({ _hass: { connection: new EventTarget() } });
  monitor.panel = (html, close, config) => {
    assert.ok(config.sender);
    assert.match(html, /doorbell-media[^]*doorbell-player" data-preview autoplay muted playsinline/);
    assert.match(html, /ca-camera-actions[^]*data-dark[^]*data-missed hidden[^]*baby-stop" data-close/);
    return { querySelector: () => ({}), classList: { toggle() {} }, close() {} };
  };
  monitor.send = async action => { commands.push(action); return true; };
  const pending = monitor.start({ ...options, token: 'test' });
  await requested;
  monitor.close();
  resolveMedia({ getTracks: () => ['audio', 'video'].map(() => ({ stop() { stopped++; } })) });
  await pending;
  assert.equal(stopped, 2);
  assert.equal(closed, 1);
  assert.deepEqual(commands, ['stop']);
});

test('two viewers use refreshed TURN settings on separate send-only connections and leaving closes only one', async () => {
  const closed = [];
  const directions = [];
  const servers = [{ urls: 'turn:relay.invalid', credential: 'fresh' }];
  const { CaBabyphone } = load({
    RTCPeerConnection: class {
      constructor(config) {
        assert.equal(config.iceServers, servers);
        this.iceGatheringState = 'complete';
      }
      addTransceiver(track, init) { directions.push([track, init.direction]); }
      createOffer() { return { sdp: 'local' }; }
      setLocalDescription(desc) { this.localDescription = desc; }
      close() { closed.push(this); }
    },
  });
  const monitor = new CaBabyphone({
    _initialIceServers: [], _webrtc: { _iceServers: servers }, _icePrivacyMode: 'local_or_own_turn',
  });
  monitor.session = { token: 'live', stream: { getTracks: () => ['audio', 'video'] } };
  const offers = [];
  monitor.send = async (action, data) => offers.push([action, data.peer, data.sdp]);
  await monitor.event({ action: 'watch', token: 'old', peer: 'unknown' });
  for (const peer of ['a', 'b']) await monitor.event({ action: 'watch', token: 'live', peer });
  assert.deepEqual(offers, [['offer', 'a', 'local'], ['offer', 'b', 'local']]);
  assert.deepEqual(directions, [
    ['audio', 'sendonly'], ['video', 'sendonly'], ['audio', 'sendonly'], ['video', 'sendonly'],
  ]);
  const first = monitor.peers.get('a');
  await monitor.event({ action: 'leave', token: 'live', peer: 'a' });
  assert.deepEqual(closed, [first]);
  assert.deepEqual([...monitor.peers.keys()], ['b']);
  const tracks = [{ kind: 'audio' }, { kind: 'video' }];
  monitor.session.stream.getTracks = () => tracks;
  await monitor.event({ action: 'watch', token: 'live', peer: 'a', video: false });
  assert.deepEqual(directions.slice(4), [[tracks[0], 'sendonly']]);
});

test('YAMNet allows a breath, expires old hits and never double-counts overlap', () => {
  const { CaCryDetector } = load();
  const cry = new CaCryDetector(options);
  const sequence = [0.2, 0.9, 0, 0.19, 0.8];
  const events = sequence.map((score, i) => cry.classify(score, i * 500));
  assert.deepEqual(events.slice(0, 4), [null, null, null, null]);
  assert.equal(events[4].trigger, 'yamnet');
  assert.equal(events[4].score, 0.8);
  assert.equal(events[4].seconds, 2);
  for (let t = 2500; t < 7000; t += 500) assert.equal(cry.classify(0.9, t), null);
  assert.equal(cry.classify(0.9, 7000).seconds, 3);
  assert.equal(cry.classify(1, 15000), null);
  for (const [i, score] of [0, NaN, 0, 0, 1].entries()) {
    assert.equal(cry.classify(score, 15500 + i * 500), null);
  }
});

test('YAMNet respects duration, each sensitivity boundary and the independent RMS gate', () => {
  const { CaCryDetector } = load();
  for (const [level, cutoff] of [['low', 0.3], ['medium', 0.2], ['high', 0.15]]) {
    const cry = new CaCryDetector({ ...options, duration: 3, cry_sensitivity: level });
    for (const [i, score] of [cutoff, 0, cutoff - 0.001, 0, cutoff, 1].entries()) {
      assert.equal(cry.classify(score, i * 500), null);
    }
    assert.equal(cry.classify(cutoff, 3000).seconds, 3);
    assert.ok(cry.loud([0.005]));
  }
  const strict = new CaCryDetector({ ...options, sensitivity: 100, cry_prefilter: 60 });
  assert.equal(strict.loud([0.005]), false);
});

test('local classifier loads on start, prefilters silence and falls back once on failure', async () => {
  const urls = [], sent = [], modes = [], events = [];
  let worker, terminated = 0, disconnected = 0, time = 0;
  const { CaCryMonitor } = load({
    performance: { now: () => time },
    Worker: class {
      constructor(url) { urls.push(url); worker = this; }
      postMessage(data) { sent.push(data); }
      terminate() { terminated++; }
    },
    AudioWorkletNode: class {
      constructor() { this.port = { close() {} }; }
      connect() {}
      disconnect() { disconnected++; }
    },
  });
  const session = {
    context: { state: 'running', audioWorklet: { addModule: url => urls.push(url) } },
    input: { connect() {}, disconnect() {} },
  };
  const monitor = new CaCryMonitor(session, options, e => events.push(e), m => modes.push(m));
  assert.equal(urls.length, 0);
  await monitor.start();
  assert.deepEqual(urls, ['/chatassistant_card/babyphone/pcm.js?v=test',
    '/chatassistant_card/babyphone/classifier.js?v=test']);
  worker.onmessage({ data: { ready: true } });
  for (const sample of [0.005, 0, 0, 0, 0.1]) {
    time += 500;
    monitor.pcm.port.onmessage({ data: Float32Array.of(sample) });
    if (sample) worker.onmessage({ data: { score: 0.8 } });
  }
  assert.equal(sent.length, 2);
  assert.equal(events.length, 1);
  assert.deepEqual(Object.keys(events[0]), ['trigger', 'score', 'seconds']);
  // Inference takes 600 ms. Skip the overlapping block without queuing it.
  for (const start of [10000, 11000]) {
    time = start;
    monitor.window(Float32Array.of(0.1));
    time += 500;
    monitor.window(Float32Array.of(0.1));
    time += 100;
    worker.onmessage({ data: { score: 0.8 } });
  }
  assert.equal(sent.length, 4);
  assert.equal(events.length, 2);
  worker.onmessage({ data: { failed: true } });
  worker.onerror();
  monitor.close();
  assert.deepEqual(modes, ['yamnet', 'level']);
  assert.equal(terminated, 1);
  assert.equal(disconnected, 1);
});

test('a failed or cancelled worklet load cannot leave a classifier running', async () => {
  const { CaCryMonitor } = load();
  const modes = [];
  const monitor = new CaCryMonitor({ context: {} }, options, null, m => modes.push(m));
  await monitor.start();
  assert.deepEqual(modes, ['level']);
  const cancelled = new CaCryMonitor({
    context: { audioWorklet: { addModule: async () => {} } },
  }, options, null, m => modes.push(m));
  const pending = cancelled.start();
  cancelled.close();
  await pending;
  assert.deepEqual(modes, ['level']);
});

test('fallback keeps the three cry classes separate from other bundled scores', async () => {
  const script = fs.readFileSync(path.join(__dirname,
    '../custom_components/chatassistant/cards/babyphone/classifier.js'), 'utf8');
  const root = 'https://test.invalid/chatassistant_card/babyphone/';
  const messages = [];
  const ctx = {
    URL, location: new URL(root + 'classifier.js?v=fixture'),
    self: { postMessage: m => messages.push(m) },
    loadModule(url) {
      assert.equal(url, root + 'audio_bundle.mjs?v=fixture');
      return { AudioClassifier: { createFromOptions(files, opts) {
        assert.equal(files.wasmLoaderPath, root + 'audio_wasm_nosimd_internal.js?v=fixture');
        assert.equal(files.wasmBinaryPath, root + 'audio_wasm_nosimd_internal.wasm?v=fixture');
        assert.equal(opts.baseOptions.modelAssetPath, root + 'yamnet.tflite?v=fixture');
        assert.equal(opts.categoryAllowlist, undefined);
        return { classify(samples, rate) {
          assert.equal(samples.length, 46800);
          assert.equal(rate, 48000);
          return [{ classifications: [{ categories: [{ index: 19, score: 0.3 }, { index: 20, score: 0.5 }, { index: 21, score: 0.7 }, { index: 118, score: 0.95 }] }] }];
        } };
      } } };
    },
  };
  await vm.runInNewContext(script.replace('await import(', 'await loadModule('), ctx);
  assert.equal(messages[0].ready, true);
  ctx.self.onmessage({ data: new Float32Array(48000) });
  assert.equal(messages[1].score, 0.7);
  assert.equal(messages[1].scores[118], 0.95);
});

test('the PCM worklet preserves partial audio blocks across one-second boundaries', () => {
  const script = fs.readFileSync(path.join(__dirname,
    '../custom_components/chatassistant/cards/babyphone/pcm.js'), 'utf8');
  const chunks = [];
  let processor;
  vm.runInNewContext(script, {
    sampleRate: 6,
    AudioWorkletProcessor: class {
      constructor() { this.port = { postMessage: buffer => chunks.push([...buffer]) }; }
    },
    registerProcessor(name, Processor) { processor = new Processor(); },
  });
  for (let i = 0; i < 12; i += 4) {
    processor.process([[Float32Array.of(i, i + 1, i + 2, i + 3)]]);
  }
  assert.deepEqual(chunks, [[0, 1, 2, 3, 4, 5], [3, 4, 5, 6, 7, 8], [6, 7, 8, 9, 10, 11]]);
});

test('the listening filter lowers steady noise and leaves crying as it is', () => {
  const script = fs.readFileSync(path.join(__dirname,
    '../custom_components/chatassistant/cards/babyphone/listen.js'), 'utf8');
  const rate = 48000, length = rate * 6;
  let seed = 1;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  // The microphone is silent for a moment before it delivers the room.
  const noise = Float32Array.from({ length }, (_, i) => i < rate / 5 ? 0 : 0.01 * (random() + random() + random() - 1.5));
  const cry = gain => Float32Array.from({ length }, (_, i) => {
    const t = i / rate;
    return t > 3 && t % 1.3 < 0.9 ? gain * (Math.sin(2 * Math.PI * 450 * t) + 0.4 * Math.sin(2 * Math.PI * 1350 * t)) : 0;
  });
  const run = (sound, strong) => {
    const beats = [];
    let Processor;
    // A plain function keeps the numbers fast, a VM context would not.
    new Function('sampleRate', 'AudioWorkletProcessor', 'registerProcessor', script)(rate,
      class { constructor() { this.port = { postMessage: beat => beats.push(beat) }; } },
      (name, type) => { assert.equal(name, 'babyphone-listen'); Processor = type; });
    const processor = new Processor({ processorOptions: { strong } });
    const out = new Float32Array(length);
    for (let i = 0; i < length; i += 128) {
      const block = new Float32Array(128);
      assert.equal(processor.process([[sound.subarray(i, i + 128)]], [[block]]), true);
      out.set(block, i);
    }
    assert.equal(processor.process([[]], [[new Float32Array(128)]]), true);
    return { out, beats };
  };
  const level = (sound, from, to) => {
    let sum = 0;
    for (let i = from * rate; i < to * rate; i++) sum += sound[i] ** 2;
    return 10 * Math.log10(sum / ((to - from) * rate));
  };
  const mixed = gain => cry(gain).map((v, i) => v + noise[i]);
  for (const [strong, least, most] of [[false, 8, 13], [true, 13, 21]]) {
    const quieter = level(noise, 2, 6) - level(run(noise, strong).out, 2, 6);
    assert.ok(quieter > least && quieter < most, String(quieter));
    assert.ok(Math.abs(level(cry(0.1), 4, 6) - level(run(mixed(0.1), strong).out, 4, 6)) < 0.5);
    // Whimpering near the noise stays as loud as it is.
    assert.ok(Math.abs(level(cry(0.01), 4, 6) - level(run(mixed(0.01), strong).out, 4, 6)) < 1.5);
  }
  // Without noise the sound only arrives a moment later, from the first pause on.
  const clean = cry(0.1);
  const { out, beats } = run(clean, false);
  for (let i = 260000; i < 265000; i++) assert.ok(Math.abs(out[i] - clean[i - 512]) < 1e-5);
  assert.ok(beats.includes(true) && beats[0] === false);
});

test('parents get the filtered sound while it flows and the microphone otherwise', async () => {
  let node, now = 0, tick, loads = true, heard;
  const closed = [];
  const link = { connect: next => next, disconnect() {} };
  const filtered = { kind: 'audio', id: 'filtered', stop() { closed.push('track'); } };
  class AudioContext {
    state = 'running';
    audioWorklet = { addModule: async url => { assert.match(url, /listen\.js/); if (!loads) throw Error(); } };
    createMediaStreamDestination() { return { ...link, stream: { getAudioTracks: () => [filtered], getTracks: () => [filtered] } }; }
    createMediaStreamSource(stream) { heard = stream.tracks[0]; return link; }
    createBiquadFilter() { return { ...link, frequency: {} }; }
    async close() { closed.push('context'); }
  }
  const { CaBabyphone } = load({
    AudioContext, caT: String, console: { warn() {} },
    AudioWorkletNode: class { port = {}; constructor() { node = this; } connect(next) { return next; } },
    MediaStream: class { constructor(tracks) { this.tracks = tracks; } },
    performance: { now: () => now }, setInterval: fn => { tick = fn; return 1; },
  });
  const monitor = new CaBabyphone({ _hass: {} });
  const mic = { kind: 'audio', id: 'mic', stop() {} };
  const sender = { track: mic, async replaceTrack(track) { this.track = track; } };
  monitor.peers.set('mum', { getSenders: () => [sender] });
  const open = async () => {
    const tracks = [mic];
    const session = monitor.session = {
      panel: { querySelector: () => ({}) },
      stream: { getAudioTracks: () => tracks, removeTrack: track => tracks.splice(tracks.indexOf(track), 1), addTrack: track => tracks.push(track) },
    };
    monitor.filterSound(session);
    await new Promise(setImmediate);
    return session;
  };
  const beat = (...sounds) => { for (const sound of sounds) node.port.onmessage({ data: sound }); };
  const session = await open();
  // Not before sound really came through.
  beat(true, true, true, false, true, true, true);
  assert.equal(sender.track, mic);
  beat(true);
  assert.equal(sender.track, filtered);
  // A repair opens the microphone again: the parents keep the filtered track.
  const next = { kind: 'audio', id: 'next', stop() {} };
  monitor.observeLocalTrack = () => {};
  monitor.replaceLocalTrack(session, mic, next);
  assert.equal(sender.track, filtered);
  assert.equal(heard, next);
  now = 1900;
  tick();
  assert.equal(sender.track, filtered);
  now = 2100;
  tick();
  assert.equal(sender.track, next);
  beat(true, true, true, true);
  assert.equal(sender.track, filtered);
  node.onprocessorerror();
  assert.equal(sender.track, next);
  assert.deepEqual(closed, ['track', 'context']);
  // Neither a missing file nor the switch costs the sound.
  loads = false;
  sender.track = mic;
  assert.equal((await open()).filter.track, null);
  assert.equal(sender.track, mic);
  monitor.night = { denoise: 'off' };
  assert.equal((await open()).filter, undefined);
});

test('the worker exposes pooled features, applies private weights and falls back on load errors', async () => {
  const dir = path.join(__dirname, '../custom_components/chatassistant/cards/babyphone');
  const script = fs.readFileSync(path.join(dir, 'classifier.js'), 'utf8');
  const head = JSON.parse(fs.readFileSync(path.join(dir, 'cry.json')));
  const model = fs.readFileSync(path.join(dir, 'yamnet.tflite'));
  const root = 'https://test.invalid/babyphone/';
  for (const scenario of ['loaded', 'missing', 'invalid', 'changed model', 'rejected']) {
    const calls = [];
    let runs = 0;
    const messages = [];
    const ctx = {
      URL, AbortSignal, crypto: globalThis.crypto,
      location: new URL(root + 'classifier.js?v=fixture'),
      self: { postMessage: m => messages.push(m) },
      fetch(url) {
        if (url === root + 'cry.json?v=fixture') {
          return { ok: scenario !== 'missing', json: () =>
            scenario === 'invalid' ? { ...head, kernel: [1] } : head };
        }
        assert.equal(url, root + 'yamnet.tflite?v=fixture');
        const bytes = Uint8Array.from(model);
        if (scenario === 'changed model') bytes[100] ^= 1;
        return { ok: true, arrayBuffer: () => bytes.buffer };
      },
      loadModule() {
        return { AudioClassifier: { createFromOptions(files, opts) {
          calls.push(opts);
          if (scenario === 'rejected' && opts.baseOptions.modelAssetBuffer) throw Error();
          return { classify() {
            runs++;
            if (scenario === 'loaded') {
              const categories = Array.from({ length: 1024 }, (_, index) =>
                ({ index, score: index === 0 ? 1 : 0 })).reverse();
              return [{ classifications: [{ categories }] }];
            }
            return [{ classifications: [{ categories: [{ index: 20, score: 0.6 }] }] }];
          } };
        } } };
      },
    };
    await vm.runInNewContext(script.replace('await import(', 'await loadModule('), ctx);
    assert.equal(messages[0].ready, true);
    assert.equal(calls.length, scenario === 'rejected' ? 2 : 1);
    const { categoryAllowlist, baseOptions } = calls.at(-1);
    if (scenario === 'loaded') {
      assert.equal(categoryAllowlist, undefined);
      const graph = Buffer.from(baseOptions.modelAssetBuffer);
      assert.equal(graph.readUInt32LE(3836240), 45);
      assert.equal(graph.readUInt32LE(3836460), 115);
      assert.equal(graph.readUInt32LE(3839692), 1024);
      assert.equal(graph.readUInt32LE(912), 0);
      assert.equal(graph[3652], model[3652]);
    } else {
      assert.equal(baseOptions.modelAssetPath, root + 'yamnet.tflite?v=fixture');
      assert.equal(categoryAllowlist, undefined);
    }
    ctx.self.onmessage({ data: { classes: [70, 118, 393] } });
    ctx.self.onmessage({ data: new Float32Array(16000) });
    assert.equal(runs, 1);
    if (scenario !== 'loaded') {
      assert.equal(messages[1].score, 0.6);
      continue;
    }
    assert.deepEqual({ ...messages[1].scores }, { 70: 106 / 256, 118: 106 / 256, 393: 128 / 256 });
    assert.equal(messages[1].embedding[0], 1);
    assert.equal(messages[1].embedding[1023], 0);
    assert.equal(messages[1].score, 106 / 256);
    ctx.self.onmessage({ data: { weights: { ...head, bias: 30000 } } });
    ctx.self.onmessage({ data: new Float32Array(16000) });
    assert.ok(messages[2].score > 0.99);
    assert.deepEqual(messages[2].scores, messages[1].scores);
    ctx.self.onmessage({ data: { weights: null } });
    ctx.self.onmessage({ data: new Float32Array(16000) });
    assert.equal(messages[3].score, messages[1].score);
    // What ratings taught about dogs, never beyond its limit.
    const dog = { model: head.model, bias: 0.25, kernel: Array(1024).fill(0), limit: 0.7 };
    dog.kernel[0] = -1.25;
    for (const [learned, shift] of [[dog, -1], [{ ...dog, bias: 9 }, 0.7], [{ ...dog, model: 'other' }, 0], [{ ...dog, kernel: [1] }, 0], [null, 0]]) {
      ctx.self.onmessage({ data: { weights: null, dog: learned } });
      ctx.self.onmessage({ data: new Float32Array(16000) });
      assert.equal(messages.at(-1).dog, shift);
      assert.equal(messages.at(-1).score, messages[1].score);
    }
  }
});

test('babyphone requests unprocessed mono and shows only reported settings', async () => {
  const calls = [];
  const stream = { getAudioTracks: () => [{ getSettings: () => ({
    echoCancellation: true, noiseSuppression: false, channelCount: 2, deviceId: 'private',
  }) }] };
  const { CaBabyphone } = load({
    caT: String,
    navigator: { mediaDevices: { getUserMedia: async constraints => {
      calls.push(constraints);
      return stream;
    } } },
  });
  const baby = new CaBabyphone({});
  const session = baby.session = {};
  session.stream = await baby.capture(session);
  assert.deepEqual(structuredClone(calls), [{
    audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 },
    video: true,
  }]);
  assert.equal(baby.microphoneStatus(session),
    'Mikrofon – Echounterdrückung: An · Rauschunterdrückung: Aus · Kanäle: 2');
  session.stream = { getAudioTracks: () => [{ getSettings: () => ({}) }] };
  assert.equal(baby.microphoneStatus(session), '');
});

test('only an active overconstrained request retries and reports the reason', async () => {
  const calls = [];
  let name = 'OverconstrainedError';
  const { CaBabyphone } = load({
    caT: String,
    navigator: { mediaDevices: { getUserMedia: async constraints => {
      calls.push(constraints);
      if (constraints.audio !== true) throw Object.assign(new Error(), { name });
      return { getAudioTracks: () => [{}] };
    } } },
  });
  const baby = new CaBabyphone({});
  const session = baby.session = {};
  session.stream = await baby.capture(session);
  assert.deepEqual(structuredClone(calls[1]), { audio: true, video: true });
  assert.match(baby.microphoneStatus(session), /OverconstrainedError/);
  baby.session = null;
  await assert.rejects(baby.capture(session), /stopped/);
  assert.equal(calls.length, 2);
  baby.session = {};
  name = 'NotAllowedError';
  await assert.rejects(baby.capture(baby.session), { name });
  assert.equal(calls.length, 3);
});

test('auto gate uses 25 s of RMS, ignores outliers and stays fixed afterwards', () => {
  const { CaCryDetector } = load();
  for (const floor of [0.0005, 0.02]) {
    const cry = new CaCryDetector(options);
    const initial = cry.threshold;
    for (let i = 0; i < 24; i++) {
      cry.loud([0.3]);
      cry.loud([0]);
    }
    assert.equal(cry.threshold, initial);
    cry.loud([0, 0, 0, -2 * floor]);
    assert.equal(cry.threshold, 2 * floor);
    for (let i = 0; i < 60; i++) assert.equal(cry.loud([floor]), false);
    assert.equal(cry.loud([2 * floor]), true);
  }
  const manual = new CaCryDetector({ ...options, cry_prefilter: 60 });
  const auto = new CaCryDetector({ ...options, cry_prefilter: 'auto' });
  for (let i = 0; i < 60; i++) {
    manual.loud([0]);
    assert.equal(auto.loud([0]), false);
  }
  assert.equal(manual.threshold, 0.01);
  assert.equal(auto.loud([0.0005]), true);
});

test('feature ring expires by time, snapshots an alarm once and never retains PCM', () => {
  const { CaCryBuffer } = load();
  const buffer = new CaCryBuffer();
  for (let i = 0; i < 50; i++) buffer.add(new Float32Array(1024).fill(i), i * 500);
  buffer.add(new Float32Array(16000), 25000);
  assert.equal(buffer.frames.length, 30);
  assert.equal(buffer.frames[0].at, 10000);
  assert.equal(buffer.recent(24500).length, 20);
  buffer.snapshot('current', 24500, 2);
  assert.equal(buffer.take('old', 30000).length, 0);
  assert.equal(buffer.take(null, 40000).length, 0);
  const frames = buffer.take('current', 40000);
  assert.equal(frames.length, 6);
  assert.equal(frames[0][0], 44);
  assert.equal(buffer.take('current', 40000).length, 0);
});

test('both rating buttons send only the active alert reference and label', async () => {
  const { CaBabyphone } = load({ caT: String, caEscape: String });
  const monitor = new CaBabyphone({ _stations: [] });
  const buttons = { '[data-yes]': {}, '[data-no]': {} };
  const sent = [];
  monitor.send = async (action, data) => { sent.push({ action, ...data }); return true; };
  monitor.panel = html => {
    assert.match(html, /ca-camera-actions[^]*ca-camera-tiles[^]*data-yes aria-label="Stimmt"/);
    assert.match(html, /data-no aria-label="Fehlalarm"/);
    return { querySelector: key => buttons[key], close() {} };
  };
  for (const [i, button] of Object.values(buttons).entries()) {
    await monitor.event({ action: 'alert', source: 'cam', token: 'live', trigger: 'yamnet', alert_id: String(i) });
    await button.onclick();
    assert.deepEqual(sent[i], { action: 'feedback', source: 'cam', token: 'live', alert_id: String(i), label: !i });
  }
});

test('missed cry requests ten seconds and only the camera uploads features', async () => {
  const { CaBabyphone, CaCryBuffer } = load({
    caT: String, document: { createElement: () => ({}) }, performance: { now: () => 11000 },
    setTimeout() {},
  });
  const monitor = new CaBabyphone({ _stationId: 'cam' });
  const sent = [];
  monitor.send = async (action, data) => { sent.push({ action, ...data }); return true; };
  const buffer = new CaCryBuffer();
  buffer.add(new Float32Array(1024), 500);
  buffer.add(new Float32Array(1024), 10500);
  const session = monitor.session = { token: 'live', cry: { buffer }, panel: { querySelector: () => ({ hidden: true }) } };
  monitor.missed(session);
  assert.equal(session.missed.hidden, false);
  await session.missed.onclick();
  assert.deepEqual(sent[0], { action: 'missed', source: 'cam', token: 'live' });
  await monitor.event({ action: 'collect', token: 'old', ticket: 'invalid' });
  await monitor.event({ action: 'collect', token: 'live', ticket: 'once' });
  assert.equal(sent.length, 2);
  assert.equal(sent[1].action, 'examples');
  assert.equal(sent[1].frames.length, 1);
  assert.equal(sent[1].frames[0].length, 1024);
});

test('reset needs admin UI and confirmation, clears pending features and restores bundled head', async () => {
  let confirmed = false;
  const calls = [];
  const { CaBabyphone, CaCryMonitor, window } = load({ caT: String });
  window.confirm = () => confirmed;
  const card = { _stations: [], _hass: { user: { is_admin: false },
    callService: (...args) => calls.push(args) } };
  const monitor = new CaBabyphone(card);
  monitor.send = async () => ({});
  const reset = { dataset: { reset: 'dog' } };
  monitor.panel = html => {
    assert.equal(html.includes('Gelerntes zum Hund zurücksetzen'), card._hass.user.is_admin);
    return { querySelectorAll: key => key === '[data-reset]' ? [reset] : [], querySelector: () => ({}), close() {} };
  };
  await monitor.menu();
  card._hass.user.is_admin = true;
  await monitor.menu();
  await reset.onclick();
  assert.equal(calls.length, 0);
  confirmed = true;
  await reset.onclick();
  assert.deepEqual(calls.map(call => [call[1], call[2].sound]), [['babyphone_reset', 'dog']]);

  const cry = new CaCryMonitor({}, options);
  cry.connected = true;
  const sent = [];
  cry.worker = { postMessage: m => sent.push(m.weights) };
  cry.buffer.add(new Float32Array(1024), 500);
  cry.buffer.snapshot('alert', 500, 2);
  const training = {};
  monitor.session = { token: 'live', cry, training, rating: { replaceChildren() {} } };
  const event = { action: 'weights', token: 'live' };
  const weights = { bias: 1 };
  await monitor.event({ ...event, weights, result: 'rejected' });
  assert.match(training.textContent, /Bisherige/);
  await monitor.event({ ...event, weights: null, reset: true });
  assert.deepEqual(sent, [weights, null]);
  assert.equal(cry.buffer.frames.length, 0);
  assert.equal(cry.buffer.take('alert', 500).length, 0);
});

test('learned dog evidence moves only the dog profile', () => {
  const { CaSoundProfiles } = load();
  const profiles = new CaSoundProfiles({ ...options, detect: ['baby', 'dog', 'custom'], profiles: { custom: { classes: [70] } } });
  const values = data => profiles.entries.map(entry => Math.round(1000 * profiles.value(entry, data)));
  const heard = { score: 0.4, scores: { 70: 0.2, 75: 0.1 } };
  assert.deepEqual(values(heard), [400, 200, 200]);
  assert.deepEqual(values({ ...heard, dog: Math.log(4) }), [400, 500, 200]);
  assert.deepEqual(values({ ...heard, dog: -Math.log(4) }), [400, 59, 200]);
  assert.deepEqual(values({ score: 0, scores: { 70: 1 }, dog: -2 }), [0, 1000, 1000]);
  assert.deepEqual(values({ score: 0, scores: {}, dog: 0.7 }), [0, 0, 0]);
});

test('features for ratings are kept for crying and dogs only', async () => {
  let worker, time = 1000;
  const { CaCryMonitor } = load({
    performance: { now: () => time },
    Worker: class { constructor() { worker = this; } postMessage() {} terminate() {} },
    AudioWorkletNode: class { constructor() { this.port = { close() {} }; } connect() {} disconnect() {} },
  });
  for (const [detect, kept] of [[['dog'], 1], [['cat'], 0], [undefined, 1]]) {
    const session = { context: { state: 'running', audioWorklet: { addModule() {} } }, input: { connect() {}, disconnect() {} } };
    const monitor = new CaCryMonitor(session, { ...options, detect }, () => {}, () => {});
    await monitor.start();
    worker.onmessage({ data: { ready: true } });
    monitor.window(Float32Array.of(0.1));
    time += 100;
    worker.onmessage({ data: { score: 0, scores: {}, embedding: new Float32Array(1024) } });
    assert.equal(monitor.buffer.frames.length, kept, String(detect));
    monitor.close();
  }
});

test('overlapping feedback cannot submit the same feature twice', () => {
  const { CaCryBuffer } = load();
  const buffer = new CaCryBuffer();
  buffer.add(new Float32Array(1024), 500);
  buffer.snapshot('current', 500, 2);
  assert.equal(buffer.take(null, 600).length, 1);
  assert.equal(buffer.take('current', 700).length, 0);
  assert.equal(buffer.take(null, 800).length, 0);
  buffer.add(new Float32Array(1024), 1000);
  buffer.expire(17000);
  assert.equal(buffer.frames.length, 0);
});

test('parallel profiles share scores, keep thresholds and cooldowns independent', () => {
  const { CaSoundProfiles } = load();
  const profiles = new CaSoundProfiles({
    ...options, detect: ['dog', 'cat', 'mouse', 'alarm', 'custom'],
    profiles: { dog: { min_score: 0.6, duration: 2 }, custom: { classes: [118, 11] } },
  });
  assert.deepEqual([...profiles.classes], [70, 72, 75, 74, 78, 77, 79, 80, 118, 393, 435, 437, 11]);
  const frame = { score: 1, scores: { 70: 0.59, 80: 0.3, 118: 0.7, 393: 0.4 } };
  const names = time => Array.from(profiles.classify(frame, time), hit => hit.profile);
  assert.deepEqual(names(0), ['cat', 'mouse', 'alarm', 'custom']);
  frame.scores[72] = 0.6;
  assert.deepEqual(names(500), []);
  assert.deepEqual(names(1000), []);
  assert.deepEqual(names(1500), ['dog']);
  assert.deepEqual(names(2000), ['cat', 'mouse', 'alarm', 'custom']);
  assert.equal(profiles.entries[0].detector.next, 6500);
  assert.equal(profiles.entries[1].detector.next, 5000);
  profiles.reset();
  assert.deepEqual(names(2500), []);
});

test('optional priority suppresses only conflicting profiles and preserves baby defaults', () => {
  const { CaSoundProfiles } = load();
  const frame = { score: 0.2, scores: { 78: 0.9, 70: 0.8 } };
  for (const priority of [[], ['baby', 'cat'], ['cat', 'baby']]) {
    const profiles = new CaSoundProfiles({ ...options, duration: 2, detect: ['baby', 'cat', 'dog'], priority });
    assert.equal(profiles.classify(frame, 0).length, 0);
    assert.equal(profiles.classify(frame, 500).length, 0);
    assert.deepEqual(Array.from(profiles.classify(frame, 1000), hit => hit.profile ?? 'baby'),
      priority.length ? [priority[0], 'dog'] : ['baby', 'cat', 'dog']);
    assert.equal(profiles.classify(frame, 1500).length, 0);
  }
  const baby = new CaSoundProfiles(options);
  assert.equal(baby.classes.length, 0);
  assert.equal(baby.classify(frame, 0).length, 0);
  assert.equal(baby.classify(frame, 500).length, 0);
  assert.equal(baby.classify(frame, 1000)[0].score, 0.2);
});

test('the start menu defaults to baby with fine-tuning closed and only offers priority for baby and cat', async () => {
  const { CaBabyphone } = load({ caT: String });
  const monitor = new CaBabyphone({ _stations: [], _hass: {} });
  monitor.send = async () => ({});
  const chips = ['baby', 'cat'].map(detect => ({
    dataset: { detect }, setAttribute(key, value) { this[key] = value; },
  }));
  const fields = {
    '[data-options="baby"]': { disabled: false, querySelector: () => null },
    '[data-options="cat"]': { disabled: true, querySelector: () => null },
    '[data-priority]': { hidden: true },
    '[name="priority"]': { disabled: true },
  };
  monitor.panel = (html, onClose, options) => {
    assert.ok(options.menu);
    assert.match(html, /<details class="fine"><summary>Feineinstellungen<\/summary>/);
    assert.equal((html.match(/data-detect="\w+" aria-pressed=/g) ?? []).length, 6);
    assert.deepEqual(html.match(/data-detect="\w+" aria-pressed="true"/g), ['data-detect="baby" aria-pressed="true"']);
    assert.equal((html.match(/data-options="\w+" hidden disabled/g) ?? []).length, 5);
    assert.match(html, /data-options="baby"\s*>\s*<input type="hidden" name="detect" value="baby">/);
    assert.match(html, /<label data-priority hidden>[^<]+<input [^>]+name="priority" disabled>/);
    assert.match(html, /<\/details>\s*<footer>[^]*role="switch" name="dark"[^]*type="submit">Babyphone starten/);
    return {
      querySelector: key => fields[key] ?? {},
      querySelectorAll: key => key === '[data-detect]' ? chips : [],
    };
  };
  await monitor.menu();
  const [baby, cat] = chips;
  for (const [chip, pressed, priority] of [[cat, true, true], [baby, false, false],
    [baby, true, true], [cat, false, false]]) {
    chip.onclick();
    assert.equal(chip['aria-pressed'], String(pressed));
    const settings = fields[`[data-options="${chip.dataset.detect}"]`];
    assert.equal(settings.disabled, !pressed);
    assert.equal(settings.hidden, !pressed);
    assert.equal(fields['[data-priority]'].hidden, !priority);
    assert.equal(fields['[name="priority"]'].disabled, !priority);
  }
});

test('the menu puts saved receivers first, marks offline devices and shows active profile grants', async () => {
  const { CaBabyphone } = load({
    caT: String, caEscape: value => value.replaceAll('<', '&lt;').replaceAll('"', '&quot;'),
  });
  const monitor = new CaBabyphone({ _stationId: 'cam', _stations: [], _hass: {} });
  monitor.send = async (action, data) => {
    assert.equal(action, 'list');
    assert.equal(data.view, 'menu');
    return {
      sources: { other: 'session' }, targets: ['asleep'], profiles: { dog: ['other'], custom: [] },
      detect: ['dog', 'custom'], classes: [70, 78],
      stations: [
        { station_id: 'cam', name: 'Self' },
        { station_id: 'remote', name: 'Remote', is_remote: true },
        { station_id: 'other', name: 'Other', online: true },
        { station_id: 'asleep', name: '<Tablet>', online: false },
        { station_id: 'third', name: 'Third', status: 'offline' },
        { station_id: 'dusty', name: 'Linux-PC', online: false, current: false },
      ],
    };
  };
  const chip = { dataset: { detect: 'dog' }, setAttribute() {} };
  const override = { checked: true }, switches = {};
  const route = { querySelector: key => key === '[data-stations]' ? switches : override };
  const settings = { disabled: false };
  const fields = { '[data-route="dog"]': route, '[data-options="dog"]': settings };
  monitor.panel = html => {
    assert.match(html, /data-watch="other"/);
    assert.doesNotMatch(html, /Self|Remote|<Tablet>/);
    const [common, older] = html.split('data-route=')[0].split('<details>');
    assert.match(older, /Ältere Geräte \(1\)[^]*name="targets" value="dusty">/);
    assert.match(common, /&lt;Tablet><small>Offline<\/small>/);
    assert.equal((common.match(/<small>Offline/g) ?? []).length, 2);
    assert.deepEqual(common.match(/name="targets" value="[^"]+"[^>]*>/g), [
      'name="targets" value="asleep" checked>', 'name="targets" value="other">',
      'name="targets" value="third">',
    ]);
    assert.match(html, /name="override_dog" checked>[^]*name="targets_dog" value="other" checked>/);
    assert.match(html, /name="override_custom" checked>/);
    assert.doesNotMatch(html, /name="targets_custom" value="[^"]+" checked/);
    assert.match(html, /data-detect="dog" aria-pressed="true"/);
    assert.match(html, /data-detect="baby" aria-pressed="false"/);
    assert.match(html, /name="classes"[^>]+value="70, 78"/);
    return {
      querySelector: key => fields[key] ?? {},
      querySelectorAll: key => key === '[data-detect]' ? [chip] : [],
    };
  };
  await monitor.menu();
  chip.onclick();
  assert.ok(settings.disabled && route.disabled && route.hidden);
  chip.onclick();
  assert.ok(!settings.disabled && !route.disabled && !route.hidden);
  override.checked = false;
  override.onchange();
  assert.ok(switches.hidden);
});

test('the start menu submits only the selected profiles and overrides and reveals invalid fields', async () => {
  const saved = new Map();
  const night = { scene: 'moon', delay: 45, brightness: 35, music: true, sound: 'ocean', volume: 18, musicSaver: false, minutes: 60, duck: true };
  const values = {
    ...night, delay: '45', brightness: '35', music: 'baby', volume: '18', minutes: '60', duck: 'on',
    detect: ['dog', 'mouse', 'custom'], classes: '70, 78', min_score_dog: '0.55',
    override_dog: 'on', targets_dog: ['viewer'], duration_mouse: '3', cooldown_custom: '10',
    duration: '2', cooldown: '60', targets: [], auto: 'on', listener_warning: 'on', sensitivity: '60', cry_sensitivity: 'medium',
  };
  const { CaBabyphone } = load({
    caT: String, caEscape: String,
    localStorage: { getItem: key => saved.get(key), setItem: (key, value) => saved.set(key, value) },
    FormData: class {
      getAll(key) { return values[key]; }
      get(key) { return values[key] ?? null; }
      has(key) { return key in values; }
    },
  });
  const monitor = new CaBabyphone({
    _stationId: 'sender', _stations: [{ name: 'Viewer', station_id: 'viewer' }], _hass: {},
  });
  const form = {};
  const fine = {
    open: false,
    addEventListener(event, handler, capture) {
      assert.equal(event, 'invalid');
      assert.equal(capture, true);
      this.invalid = handler;
    },
  };
  const message = { hidden: true };
  let focused = false;
  const fields = { form, '[data-invalid]': message, '[data-detect]': { focus() { focused = true; } } };
  let options;
  monitor.panel = html => {
    assert.equal((html.match(/name="detect"/g) ?? []).length, 6);
    assert.match(html, /class="fine"[^]*Bildschirmschoner[^]*name="delay"[^]*value="30"[^]*Einschlafmusik/);
    assert.match(html, /name="music">\s*<option value="" selected>/);
    return {
      querySelectorAll: key => key === 'details' ? [fine] : [],
      querySelector: key => fields[key] ?? {},
      close() {},
    };
  };
  monitor.send = async () => ({});
  monitor.start = data => { options = data; };
  await monitor.menu();
  const submit = () => form.onsubmit({ preventDefault() {}, target: form });
  submit();
  const defaults = {
    denoise: 'light', source: 'sound', tone: 'box', libraryId: '', libraryTitle: '', folder: false, shuffle: false, repeat: false,
    player: '', mediaId: '', mediaType: '', mediaTitle: '', similar: false, volumeMin: 1, volumeMax: 100, imageId: '', imageTitle: '', imageFolder: false, batterySensor: '',
    light: '', lightLevel: 10, lightFade: true, temperature: '', temperatureMin: null, temperatureMax: null, humidity: '', humidityMin: null,
  };
  assert.deepEqual(structuredClone(new CaBabyphone(monitor.card).night), { ...night, ...defaults });
  saved.set(monitor.nightKey, JSON.stringify(night)); // A device using the older format.
  assert.deepEqual(structuredClone(new CaBabyphone(monitor.card).night), { ...night, ...defaults });
  assert.equal(new CaBabyphone({ _stationId: 'other' }).night.music, false);
  for (const [scene, expected] of [['train', 'train'], ['constructor', 'stars']]) {
    saved.set(monitor.nightKey, JSON.stringify({ scene }));
    assert.equal(new CaBabyphone(monitor.card).night.scene, expected);
  }
  saved.set(monitor.nightKey, JSON.stringify({ scene: '<script>', volume: 120, minutes: -1, music: 'on' }));
  assert.deepEqual(structuredClone(new CaBabyphone(monitor.card).night), {
    ...defaults, scene: 'stars', delay: 30, brightness: 40, music: false, musicSaver: false, sound: 'box', volume: 25, minutes: 30, duck: false,
  });
  assert.deepEqual(JSON.parse(JSON.stringify(options)), {
    detect: ['dog', 'mouse', 'custom'], targets: [], priority: [], dark: false, listener_warning: true,
    sensitivity: 60, cry_sensitivity: 'medium', cry_prefilter: 'auto', duration: 2, cooldown: 60,
    profiles: {
      dog: { min_score: 0.55, targets: ['viewer'] }, mouse: { duration: 3 },
      custom: { cooldown: 10, classes: [70, 78] },
    },
  });
  options = null;
  form.querySelector = key => {
    assert.equal(key, '[name="classes"]');
    return { setCustomValidity() {}, reportValidity() { fine.invalid(); } };
  };
  values.classes = '521';
  submit();
  assert.equal(fine.open, true);
  values.detect = [];
  submit();
  assert.equal(message.hidden, false);
  assert.ok(focused);
  assert.equal(options, null);
});

function sleepContext() {
  const node = () => ({
    outputs: [],
    connect(target) { this.outputs.push(target); return target; },
    disconnect() { this.outputs.length = 0; },
  });
  const automation = () => ({
    events: [],
    setValueAtTime(...args) { this.events.push(['set', ...args]); },
    linearRampToValueAtTime(...args) { this.events.push(['ramp', ...args]); },
    cancelScheduledValues(...args) { this.events.push(['cancel', ...args]); },
    setTargetAtTime(...args) { this.events.push(['target', ...args]); },
  });
  return {
    state: 'running', currentTime: 10, destination: node(), audioWorklet: { addModule() {} },
    createMediaStreamSource(stream) { return { ...node(), stream }; },
    createMediaElementSource(audio) { return { ...node(), audio }; },
    createAnalyser: node,
    createGain() { return { ...node(), gain: automation() }; },
    createBuffer(channels, size, rate) {
      const samples = new Float32Array(size);
      return { getChannelData: () => samples, duration: size / rate };
    },
    createBufferSource() {
      return { ...node(), start(time) { this.startAt = time; }, stop(time) { this.stopAt = time; } };
    },
    close() { this.state = 'closed'; },
  };
}

function confirmationList() {
  const rows = new Set();
  return {
    rows,
    append(row) { rows.add(row); },
    createElement() {
      const buttons = { '[data-allow]': {}, '[data-decline]': {} };
      return { querySelector: key => buttons[key], remove() { rows.delete(this); } };
    },
  };
}

test('sender keeps reporting noise under the screensaver with a receiver request open', async () => {
  const context = sleepContext();
  context.state = 'suspended';
  context.resume = async () => {}; // Automatic resume without a tap can stay blocked.
  const requests = confirmationList();
  const timers = new Map(), commands = [], sent = [], peerTracks = [];
  let worker, time = 0, released = 0, constraints;
  const mic = { kind: 'audio', getSettings: () => ({ echoCancellation: constraints.audio.echoCancellation }), stop() {} };
  const stream = { getTracks: () => [mic], getAudioTracks: () => [mic] };
  const { CaBabyphone } = load({
    caT: String, caEscape: String, console: { info() {} }, performance: { now: () => time },
    // The audio clock watchdog (1500 ms) has its own test.
    setTimeout(fn, ms) { if (ms !== 1500) timers.set(fn, ms); return fn; }, clearTimeout(fn) { timers.delete(fn); },
    document: { createElement: tag => tag === 'fieldset' ? requests.createElement()
      : { style: {}, setAttribute() {}, after() {} } },
    navigator: {
      mediaDevices: { getUserMedia: async request => { constraints = request; return stream; } },
      wakeLock: { request: async () => ({ release() { released++; } }) },
    },
    AudioContext: class { constructor() { return context; } },
    Worker: class {
      constructor() { worker = this; }
      postMessage(data) { sent.push(data); }
      terminate() {}
    },
    AudioWorkletNode: class {
      constructor() { this.port = { close() {} }; }
      connect() {}
      disconnect() {}
    },
    RTCPeerConnection: class {
      iceGatheringState = 'complete';
      addTransceiver(track) { peerTracks.push(track); }
      createOffer() { return { sdp: 'local' }; }
      setLocalDescription(desc) { this.localDescription = desc; }
      close() {}
    },
  });
  const monitor = new CaBabyphone({ _hass: { connection: new EventTarget() } });
  Object.assign(monitor.night, { music: true, duck: true, scene: 'moon' });
  const classes = new Set();
  const fields = {
    '[data-state]': {}, '[data-night-minutes]': {},
    '[data-sky]': { focus() {}, setAttribute() {}, firstElementChild: { style: {} } },
    '[data-controls]': { hidden: true, querySelector: key => fields[key] },
    '[data-confirmations]': requests,
    '[data-saver]': { focus() {} }, '[data-brightness]': {}, '[data-volume]': {}, '[data-sound]': {}, '[data-motif]': {}, '[role=status]': {},
  };
  const panel = {
    querySelector: key => fields[key] ??= {},
    classList: { toggle() {}, add: key => classes.add(key), remove: key => classes.delete(key) },
    close() {},
  };
  monitor.panel = html => {
    assert.match(html, /data-confirmations[^]*data-sky[^]*<svg/);
    return panel;
  };
  monitor.send = async (action, data) => { commands.push([action, data]); return action !== 'weights'; };
  await monitor.start({ ...options, token: 'test' });
  const { saver, cry, input } = monitor.session;
  const states = () => commands.filter(([action]) => action === 'ready').map(([, data]) => data.paused);
  assert.deepEqual(states(), [true]);
  assert.match(fields['[data-state]'].textContent, /Geräuscherkennung pausiert/);
  context.state = 'running';
  context.onstatechange();
  assert.deepEqual(states(), [true], 'nothing was analysed yet');
  assert.equal(fields['[data-pill]'].textContent, 'Startet …');
  assert.equal(fields['[data-engine]'].dataset.engine, 'loading');
  worker.onmessage({ data: { ready: true } });
  assert.match(fields['[data-info]'].innerHTML, /^<span>/);
  assert.match(fields['[data-engine]'].textContent, /läuft/);
  assert.equal(fields['[data-engine]'].dataset.engine, 'on');
  monitor.session.meter(0);
  assert.equal(fields['[data-level]'].value, 0);
  monitor.session.meter(0.1);
  assert.equal(fields['[data-level]'].value, 80);
  const fire = ms => {
    const fn = [...timers.keys()].find(fn => timers.get(fn) === ms);
    assert.ok(fn, 'missing timer ' + ms);
    timers.delete(fn);
    fn();
  };
  const [idle] = timers.keys();
  assert.equal(timers.get(idle), 30000);
  panel.onpointerdown();
  assert.equal(timers.has(idle), false);
  fire(30000);
  assert.ok(classes.has('sleeping'));
  fields['[data-sky]'].onclick();
  assert.equal(fields['[data-controls]'].hidden, false);
  fields['[data-brightness]'].value = '15';
  fields['[data-brightness]'].oninput();
  assert.equal(fields['[data-sky]'].firstElementChild.style.opacity, 0.15);
  fire(6000);
  assert.ok(fields['[data-controls]'].hidden);
  assert.equal(released, 0);

  await monitor.event({ action: 'confirm', token: 'test', peer: 'legacy', ticket: 'once', name: 'Tablet' });
  assert.equal(requests.rows.size, 1);
  assert.ok(classes.has('sleeping'));
  assert.ok(fields['[data-controls]'].hidden);
  await monitor.event({ action: 'watch', token: 'test', peer: 'viewer' });
  assert.deepEqual(peerTracks, [mic]);
  assert.equal(input.stream, stream);
  assert.ok(input.outputs.includes(cry.pcm));
  assert.equal(constraints.audio.echoCancellation, 'all');
  const { music } = saver;
  const [envelope] = music.source.outputs;
  const [ducking] = envelope.outputs;
  const [volume] = ducking.outputs;
  assert.deepEqual(volume.outputs, [context.destination]);
  // Simulate acoustic reflection and browser cancellation at capture.
  // An independent signal must still reach the live PCM worklet during playback.
  const loop = music.source.buffer.getChannelData(0);
  const sample = amplitude => {
    time += 500;
    const pcm = Float32Array.from(loop.subarray(0, 2048), (speaker, i) => {
      const echo = speaker * 0.25;
      return amplitude * Math.sin(i / 5) + echo - (mic.getSettings().echoCancellation ? echo : 0);
    });
    cry.pcm.port.onmessage({ data: pcm });
    if (cry.busy) worker.onmessage({ data: { score: 0.85 } });
  };
  assert.ok(loop.some(x => Math.abs(x) > 0.1));
  for (let i = 0; i < 4; i++) sample(0);
  assert.equal(sent.length, 0);
  assert.deepEqual(states(), [true, false]);
  assert.equal(fields['[data-pill]'].textContent, 'Aktiv');
  for (let i = 0; i < 3; i++) sample(0.1);
  assert.equal(sent.length, 3);
  // The own music pauses first, to be sure that the crying is not a part of it.
  const noises = () => commands.filter(([action]) => action === 'noise').length;
  assert.equal(noises(), 0);
  assert.deepEqual(music.ducking.events.at(-1), ['target', 0, 10, 0.08]);
  for (let i = 0; i < 4 && !noises(); i++) sample(0.1);
  assert.equal(noises(), 1);
  assert.equal(requests.rows.size, 1);
  assert.ok(classes.has('sleeping'));
  fields['[data-volume]'].value = '35';
  fields['[data-volume]'].oninput();
  assert.deepEqual(music.volume.events, [['target', 0.35, 10, 0.03]]);
  assert.deepEqual(music.ducking.events.slice(-2), [['target', 0.2, 10, 0.2], ['target', 1, 20, 1.5]]);
  fields['[data-back]'].onclick();
  assert.equal(classes.has('sleeping'), false);
  fields['[data-saver]'].onclick();
  assert.ok(classes.has('sleeping'));
  context.state = 'suspended';
  context.onstatechange();
  context.state = 'interrupted';
  context.onstatechange();
  assert.deepEqual(states(), [true, false, true]);
  assert.ok(monitor.peers.has('viewer'));
  assert.ok(classes.has('sleeping'), 'a short pause, as when music starts, changes nothing');
  assert.equal(timers.size, 1);
  fire(5000);
  assert.equal(classes.has('sleeping'), false, 'a lasting pause shows the prompt');
  assert.equal(timers.size, 0);
  context.state = 'running';
  context.onstatechange();
  for (let i = 0; i < 3; i++) sample(0);
  assert.deepEqual(states(), [true, false, true, false]);
  fire(30000);
  panel.oncancel({ preventDefault() {} });
  assert.equal(classes.has('sleeping'), false);
  assert.equal(timers.size, 1);
  monitor.close();
  assert.equal(timers.size, 0);
  assert.equal(music.source, null);
  assert.equal(context.state, 'closed');
  assert.equal(released, 1);
});

// A sender with a clock, timers, microphone and model that the test controls.
async function sendingMonitor(settings, { muted = false, worklet = true, capture: open, stuck = false, still = false } = {}) {
  const context = sleepContext();
  if (!worklet) delete context.audioWorklet;
  // Every context the sender creates, its own first. Repairs add more.
  const calls = [], contexts = [], nodes = [], opened = [];
  const prepare = c => Object.assign(c, {
    sampleRate: 48000,
    currentTime: 0,
    suspend: async () => { calls.push('suspend'); c.state = 'suspended'; c.onstatechange?.(); },
    resume: async () => { calls.push('resume'); c.state = 'running'; c.onstatechange?.(); },
    audioWorklet: c.audioWorklet && { addModule: async () => { calls.push('module'); } },
  });
  prepare(context);
  const timers = new Map(), intervals = new Map(), states = [], fields = {}, noises = [];
  let time = 1000, volume = 0.01, due = Infinity, worker, broken = 0;
  context.createAnalyser = () => ({
    fftSize: 4, connect(target) { return target; }, getFloatTimeDomainData(samples) { samples.fill(volume); },
  });
  const mic = { kind: 'audio', muted, getSettings: () => ({}), getConstraints: () => ({}), stop() { this.stopped = true; } };
  const camera = { kind: 'video', muted: false, getSettings: () => ({}), stop() {} };
  const { CaBabyphone } = load({
    caT: (text, ...args) => args.reduce((out, arg, i) => out.replace(`{${i}}`, arg), text),
    caEscape: String, console: { info() {}, warn() {} }, performance: { now: () => time },
    setTimeout(fn, ms) { timers.set(fn, ms); return fn; }, clearTimeout(fn) { timers.delete(fn); },
    setInterval(fn, ms) { intervals.set(fn, ms); return fn; }, clearInterval(fn) { intervals.delete(fn); },
    navigator: {
      mediaDevices: {
        getUserMedia: async constraints => {
          calls.push('microphone');
          if (open) return open(constraints);
          const track = { kind: 'audio', muted: false, getSettings: () => ({}), getConstraints: () => ({}), stop() { this.stopped = true; } };
          opened.push(track);
          return { getTracks: () => [track], getAudioTracks: () => [track] };
        },
      },
    },
    AudioContext: class {
      constructor() {
        if (!contexts.length) return contexts[contexts.length] = context;
        const fresh = prepare(Object.assign(sleepContext(), { createAnalyser: context.createAnalyser }));
        // WebKit can leave a context made outside a tap suspended for good.
        if (stuck) Object.assign(fresh, { state: 'suspended', resume: () => new Promise(() => {}) });
        return contexts[contexts.length] = fresh;
      }
    },
    Worker: class { constructor() { worker = this; } postMessage() {} terminate() {} },
    AudioWorkletNode: class {
      constructor(c) {
        if (broken-- > 0) throw Error('node');
        this.context = c;
        nodes.push(this);
      }
      port = { close() {} }; connect() {} disconnect() {}
    },
  });
  const monitor = new CaBabyphone({ _hass: { connection: new EventTarget() } });
  monitor.panel = () => ({
    querySelector: key => fields[key] ??= { focus() {}, setAttribute() {}, after() {}, querySelector: () => ({}), firstElementChild: { style: {} } },
    classList: { toggle() {}, add() {}, remove() {} }, close() {},
  });
  const tracks = [mic, camera];
  Object.assign(monitor, {
    capture: async () => ({
      getTracks: () => [...tracks], getAudioTracks: () => tracks.filter(track => track.kind === 'audio'),
      getVideoTracks: () => tracks.filter(track => track.kind === 'video'),
      removeTrack: track => tracks.splice(tracks.indexOf(track), 1), addTrack: track => tracks.push(track),
    }),
    preview() {},
    send: async (action, data) => {
      if (action === 'ready') states.push(data.paused);
      if (action === 'noise') noises.push(data);
      return true;
    },
  });
  await monitor.start({ ...options, ...settings, token: 'test' });
  calls.length = 0; // only repairs from here on
  const { session } = monitor;
  return {
    monitor, session, context, timers, states, fields, mic, camera, noises, calls, contexts, nodes, opened, tracks,
    flush: async () => { for (let i = 0; i < 20; i++) await new Promise(setImmediate); },
    pill: () => fields['[data-pill]'].textContent,
    state: () => fields['[data-state]'].textContent,
    waiting: () => [...timers.values()].filter(ms => ms === 5000).length,
    fire(ms) {
      const fn = [...timers.keys()].find(key => timers.get(key) === ms);
      assert.ok(fn, 'missing timer ' + ms);
      timers.delete(fn);
      fn();
    },
    breakNodes(count) { broken = count; },
    set(track, value) { track.muted = value; track[value ? 'onmute' : 'onunmute'](); },
    model() { worker.onmessage({ data: { ready: true } }); },
    // One second of sound from the worklet. A loud one is answered by the model.
    hear(value = 0.001, answer = 100, score = 0) {
      time += 1000;
      session.cry.pcm.port.onmessage({ data: Float32Array.of(value) });
      if (!session.cry.busy) return;
      time += answer;
      worker.onmessage({ data: { score } });
    },
    // Half a second of real time each, the model answers after its own delay.
    listen(seconds, delays, value = 0.5) {
      let sent = 0;
      for (let t = 100; t <= seconds * 1000 && !session.cry.closed; t += 100) {
        time += 100;
        if (time >= due) { due = Infinity; worker.onmessage({ data: { score: 0.99, scores: { 70: 0.99 } } }); }
        if (!(t % 1000)) for (const [fn, every] of [...intervals]) if (every === 1000) fn();
        if (t % 500 || session.cry.closed) continue;
        session.cry.pcm.port.onmessage({ data: Float32Array.of(value) });
        if (due === Infinity && session.cry.busy) due = time + delays[sent++ % delays.length];
      }
    },
    // The browser runs its timers every ms, slower in a background tab.
    pass(seconds, ms = 100, loudness = 0.01) {
      volume = loudness;
      for (const end = time + seconds * 1000; time < end;) {
        time += ms;
        // The audio clock of a running context moves, unless it is stuck.
        if (!still) for (const c of contexts) if (c.state === 'running') c.currentTime += ms / 1000;
        for (const [fn, every] of [...intervals]) if (every <= ms || !(Math.round(time) % every)) fn();
      }
    },
  };
}

test('the sender is active only once a piece of sound was analysed', async () => {
  const one = await sendingMonitor();
  assert.deepEqual(one.states, [true], 'no all-clear for an earlier outage yet');
  assert.equal(one.pill(), 'Startet …');
  assert.match(one.state(), /startet/);
  one.pass(15, 1000);
  one.model();
  assert.deepEqual(one.states, [true]);
  one.hear();
  assert.deepEqual(one.states, [true, false]);
  assert.equal(one.pill(), 'Aktiv');
  one.monitor.close();

  // Muted from the first moment, within the five seconds of grace.
  const muted = await sendingMonitor({}, { muted: true });
  muted.model();
  muted.hear(0);
  assert.deepEqual(muted.states, [true]);
  muted.fire(5000);
  assert.match(muted.state(), /Mikrofon liefert keinen Ton/);
  muted.set(muted.mic, false);
  assert.deepEqual(muted.states, [true]);
  muted.hear();
  assert.deepEqual(muted.states, [true, false]);
  muted.monitor.close();
});

test('a microphone that stays muted pauses the detection until sound is analysed again', async () => {
  const { monitor, session, context, states, fields, mic, camera, waiting, pill, state, fire, set, model, hear } = await sendingMonitor();
  model();
  hear();

  // A short interruption and a covered camera change nothing.
  set(mic, true);
  assert.equal(pill(), 'Aktiv');
  set(mic, false);
  set(camera, true);
  assert.equal(waiting(), 0);
  assert.deepEqual(states, [true, false]);

  set(mic, true);
  set(mic, true);
  assert.equal(waiting(), 1);
  fire(5000);
  assert.deepEqual(states, [true, false, true]);
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /Mikrofon liefert keinen Ton/);
  assert.equal(fields['[data-state]'].dataset.state, 'paused');
  assert.equal(fields['[data-hearing]'].hidden, true);
  assert.equal(fields['[data-resume]'].hidden, true, 'resuming the audio clock does not help');

  // A running audio clock and silent windows are no all-clear.
  context.onstatechange();
  hear(0);
  assert.equal(states.length, 3);
  set(mic, false);
  assert.equal(pill(), 'Startet …');
  assert.equal(states.length, 3);
  // This window began while the microphone was still muted.
  session.cry.pcm.port.onmessage({ data: Float32Array.of(0.001) });
  assert.equal(states.length, 3);
  hear();
  assert.deepEqual(states, [true, false, true, false]);
  assert.equal(pill(), 'Aktiv');

  // Another microphone takes over.
  set(mic, true);
  fire(5000);
  const next = { ...mic, muted: false };
  monitor.replaceLocalTrack(session, mic, next);
  assert.equal(states.at(-1), true);
  hear();
  assert.equal(states.at(-1), false);

  set(next, true);
  monitor.close();
  assert.equal(waiting(), 0);
});

test('an interrupted audio clock never hides a muted microphone', async () => {
  const { monitor, context, states, fields, mic, pill, state, fire, set, model, hear } = await sendingMonitor();
  model();
  hear();
  context.state = 'interrupted';
  context.onstatechange();
  set(mic, true);
  assert.equal(pill(), 'Pausiert');
  assert.doesNotMatch(state(), /Mikrofon aktiv/);
  assert.equal(fields['[data-resume]'].hidden, false);
  // The clock is back before the five seconds are over.
  context.state = 'running';
  context.onstatechange();
  hear(0);
  assert.equal(pill(), 'Startet …');
  fire(5000);
  assert.equal(pill(), 'Pausiert');
  assert.deepEqual(states, [true, false, true]);
  monitor.close();
});

test('a failed model pauses the detection unless the baby volume alarm takes over', async () => {
  const lost = await sendingMonitor({ detect: ['dog', 'mouse'] });
  lost.session.cry.fallback();
  assert.deepEqual(lost.states, [true]);
  assert.equal(lost.pill(), 'Pausiert');
  assert.match(lost.state(), /ausgefallen/);
  assert.equal(lost.fields['[data-resume]'].hidden, true);
  lost.monitor.close();

  const baby = await sendingMonitor({ detect: ['baby', 'dog'] });
  baby.session.cry.fallback();
  assert.equal(baby.pill(), 'Startet …');
  baby.pass(1.2);
  assert.deepEqual(baby.states, [true, false]);
  assert.equal(baby.pill(), 'Aktiv');
  assert.match(baby.fields['[data-info]'].textContent, /Lautstärkealarm/);
  baby.pass(3, 100, 0.5);
  assert.ok(baby.noises.length);
  baby.monitor.close();
});

test('the volume alarm also works with the slow timers of a background tab', async () => {
  const { monitor, session, noises, pill, states, pass } = await sendingMonitor();
  session.cry.fallback();
  pass(3, 1000);
  assert.equal(pill(), 'Aktiv');
  assert.equal(noises.length, 0);
  pass(10, 1000, 0.5);
  assert.ok(noises.length);

  // Once a minute is too rare to hear anything.
  pass(180, 60000);
  assert.notEqual(pill(), 'Aktiv');
  assert.equal(states.at(-1), true);
  pass(2);
  assert.equal(states.at(-1), false);
  monitor.close();
});

test('a busy device only pauses the detection until the model keeps up again', async () => {
  for (const value of [0.5, 0.0001]) {
    const dog = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
    dog.model();
    dog.listen(5, [100], value);
    assert.equal(dog.pill(), 'Aktiv');
    dog.listen(8, [1200], 0.5);
    assert.equal(dog.pill(), 'Pausiert');
    assert.match(dog.state(), /zu langsam/);
    assert.deepEqual(dog.states, [true, false, true]);
    // A quiet room proves it as well.
    dog.listen(15, [100], value);
    assert.equal(dog.pill(), 'Aktiv');
    assert.deepEqual(dog.states, [true, false, true, false]);
    const before = dog.noises.length;
    dog.listen(10, [100], 0.5);
    assert.ok(dog.noises.length > before);
    dog.monitor.close();
  }

  // The quiet pieces of sound are no evidence, whatever the model says.
  const quiet = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
  quiet.model();
  quiet.listen(8, [1200], 0.5);
  quiet.listen(4, [100], 0.0001);
  assert.equal(quiet.noises.length, 0);
  quiet.monitor.close();
});

test('only a lasting overload hands over to the volume alarm, and only for the baby', async () => {
  const baby = await sendingMonitor({ duration: 2, cry_prefilter: 60 });
  baby.model();
  baby.listen(8, [1200]);
  assert.equal(baby.pill(), 'Pausiert');
  assert.equal(baby.session.cry.closed, undefined);
  // An interrupted audio clock says nothing about the model.
  baby.context.state = 'interrupted';
  baby.fire(60000);
  assert.equal(baby.session.cry.closed, undefined);
  baby.context.state = 'running';
  baby.fire(60000);
  assert.equal(baby.session.cry.closed, true);
  baby.pass(8, 100, 0.5);
  assert.ok(baby.noises.length);
  assert.equal(baby.pill(), 'Aktiv');
  baby.monitor.close();

  const dog = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
  dog.model();
  dog.listen(120, [1200]);
  assert.equal(dog.pill(), 'Pausiert');
  assert.ok(![...dog.timers.values()].includes(60000));
  dog.listen(15, [100]);
  assert.equal(dog.pill(), 'Aktiv');
  assert.ok(dog.noises.length);
  dog.monitor.close();

  // Recovered in time, so nothing is handed over later.
  const back = await sendingMonitor({ duration: 2, cry_prefilter: 60 });
  back.model();
  back.listen(8, [1200]);
  back.listen(15, [100]);
  assert.ok(![...back.timers.values()].includes(60000));
  assert.equal(back.pill(), 'Aktiv');
  back.monitor.close();
});

test('a single answer that takes very long only pauses the detection', async () => {
  const dog = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
  dog.model();
  dog.listen(5, [100]);
  dog.listen(1, [9000]);
  dog.fire(5000);
  assert.equal(dog.pill(), 'Pausiert');
  dog.listen(20, [100]);
  assert.equal(dog.session.cry.closed, undefined);
  dog.monitor.close();
});

test('missing sound windows end the active state, talking only rests it', async () => {
  const { monitor, session, states, fields, calls, pill, state, model, hear, pass } = await sendingMonitor();
  model();
  hear();
  pass(9, 1000);
  assert.equal(pill(), 'Aktiv');
  assert.deepEqual(calls, []);
  pass(3, 1000);
  assert.equal(pill(), 'Startet …');
  assert.deepEqual(states, [true, false, true]);
  assert.ok(!fields['[data-saver]'].disabled);
  // Ten seconds without a window start the repair, before any warning.
  assert.deepEqual(calls, ['suspend']);
  pass(31, 1000);
  assert.equal(pill(), 'Pausiert');
  // The warning comes as early as before, but names the real problem.
  assert.match(state(), /kein Ton vom Mikrofon/);
  assert.equal(fields['[data-restart]'].hidden, false);
  assert.equal(fields['[data-saver]'].disabled, true);
  hear();
  assert.equal(pill(), 'Aktiv');
  assert.equal(fields['[data-restart]'].hidden, true);
  assert.equal(fields['[data-saver]'].disabled, false);

  session.talking = Infinity;
  for (let i = 0; i < 15; i++) { hear(); pass(1, 1000); }
  session.updateStatus();
  assert.equal(pill(), 'Pausiert');
  assert.ok(!fields['[data-saver]'].disabled);
  monitor.close();
});

test('the sender shows the rest while a parent talks, without reporting an outage', async () => {
  const { monitor, session, states, fields, timers, pill, state, model, hear, pass } = await sendingMonitor();
  model();
  hear();
  assert.equal(pill(), 'Aktiv');
  const before = [...states];
  fields['[data-voice]'] = { play: async () => {}, pause() {} };
  monitor.peers.set('mum', { voiceTrack: null, close() {} });
  const talk = () => monitor.event({ action: 'talk', token: 'test', peer: 'mum', seconds: 60, quiet: 2 });
  const end = () => monitor.event({ action: 'talk_end', token: 'test', quiet: 2 });

  await talk();
  assert.equal(pill(), 'Pausiert');
  assert.equal(fields['[data-pill]'].dataset.pill, '', 'no warning colour');
  assert.match(state(), /Geräuscherkennung pausiert/);
  await end();
  hear();
  pass(1, 1000);
  assert.equal(pill(), 'Pausiert', 'two more seconds');

  // Talking again during that pause must not end the new rest early.
  const stale = session.talkTimer;
  await talk();
  assert.ok(!timers.has(stale));
  await end();
  pass(2, 1000);
  assert.equal(timers.get(session.talkTimer), 2000);
  session.talkTimer();
  assert.equal(pill(), 'Aktiv');
  assert.match(state(), /Kamera und Mikrofon aktiv$/);
  assert.equal(fields['[data-talking]'].textContent, '');
  assert.deepEqual(states, before, 'nothing is reported, so no push');
  monitor.close();
});

test('a worklet that never delivers after the start is repaired within seconds', async () => {
  const t = await sendingMonitor();
  const { monitor, states, calls, fields, pill, state, model, hear, pass, flush } = t;
  model();
  pass(3, 1000);
  assert.deepEqual(calls, [], 'the first window may take a moment');
  pass(1, 1000);
  assert.deepEqual(calls, ['suspend']);
  await flush();
  assert.deepEqual(calls, ['suspend', 'resume']);
  assert.equal(pill(), 'Startet …', 'a repair is no proof of sound');
  assert.doesNotMatch(state(), /kein Ton|ausgefallen/);
  hear();
  assert.equal(pill(), 'Aktiv');
  assert.deepEqual(states, [true, false]);
  // Technical details without any sound data.
  pass(1, 1000);
  assert.equal(fields['[data-audio]'].textContent, 'Audio: running · Audiouhr läuft · 48000 Hz · letztes Fenster vor 1 s');
  monitor.close();
});

test('each repair stage is stronger and keeps the camera, then the sender pauses before the next round', async () => {
  const t = await sendingMonitor();
  const { monitor, session, context, contexts, nodes, calls, opened, tracks, mic, camera, fields, pill, state, model, hear, pass, flush } = t;
  model();
  pass(4, 1000);
  await flush();
  assert.deepEqual(calls, ['suspend', 'resume']);

  // The same context gets a new microphone source and worklet node.
  const input = session.input;
  pass(4, 1000);
  await flush();
  assert.equal(nodes.length, 2);
  assert.notEqual(session.input, input);
  assert.equal(session.context, context);
  assert.equal(nodes[1].context, context);

  // A new context with the worklet module, the old one is closed.
  pass(4, 1000);
  await flush();
  assert.equal(contexts.length, 2);
  assert.equal(session.context, contexts[1]);
  assert.equal(context.state, 'closed');
  assert.equal(nodes[2].context, contexts[1]);
  assert.deepEqual(calls.slice(2), ['module']);
  assert.equal(context.onstatechange, null);
  assert.equal(typeof contexts[1].onstatechange, 'function');

  // Last, the microphone opens again. Only its track changes.
  pass(4, 1000);
  await flush();
  assert.equal(calls.at(-1), 'microphone');
  assert.equal(mic.stopped, true);
  assert.deepEqual(tracks, [camera, opened[0]]);
  assert.equal(camera.stopped, undefined);
  assert.equal(nodes.length, 4);

  // Then a pause, and the warning stays honest.
  const before = calls.length;
  pass(20, 1000);
  assert.equal(calls.length, before);
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /kein Ton vom Mikrofon/);
  assert.equal(fields['[data-restart]'].hidden, false);
  assert.match(fields['[data-audio]'].textContent, /letztes Fenster noch keins/);
  pass(41, 1000);
  assert.equal(calls.at(-1), 'suspend', 'the next round starts after the pause');
  // Its own suspend neither restarts the 30 s nor hides the warning.
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /kein Ton vom Mikrofon/);
  assert.equal(fields['[data-restart]'].hidden, false);
  assert.equal(fields['[data-resume]'].hidden, true);
  await flush();
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /kein Ton vom Mikrofon/);

  // Restart by hand: new context and microphone at once.
  fields['[data-restart]'].onclick();
  await flush();
  assert.equal(contexts.length, 3);
  assert.equal(session.context, contexts[2]);
  assert.equal(calls.at(-1), 'microphone');
  assert.equal(fields['[data-restart]'].disabled, false);
  hear();
  assert.equal(pill(), 'Aktiv');
  assert.equal(fields['[data-restart]'].hidden, true);
  monitor.close();
  assert.equal(contexts[2].state, 'closed');
});

test('playing sleep music keeps its context during a repair', async () => {
  const { monitor, session, contexts, calls, model, pass, flush } = await sendingMonitor();
  model();
  session.saver.music = { active: true, close() {} };
  for (let i = 0; i < 3; i++) {
    pass(4, 1000);
    await flush();
  }
  // No suspend, no new context: only a new source and a new microphone.
  assert.equal(contexts.length, 1);
  assert.deepEqual(calls, ['microphone']);
  // Music that is starting may swap the microphone itself: wait for it.
  session.saver.music = { pending: true, close() {} };
  pass(70, 1000);
  await flush();
  assert.deepEqual(calls, ['microphone']);
  monitor.close();
});

test('silent windows, a muted microphone and a paused context start no repair', async () => {
  const { monitor, context, mic, calls, model, hear, pass, set } = await sendingMonitor();
  model();
  // Quiet or cancelled sound, for example while the parents speak.
  for (let i = 0; i < 20; i++) {
    hear(0);
    pass(1, 1000);
  }
  assert.deepEqual(calls, []);
  set(mic, true);
  pass(20, 1000);
  assert.deepEqual(calls, []);
  set(mic, false);
  context.state = 'suspended';
  context.onstatechange();
  pass(20, 1000);
  assert.deepEqual(calls, []);
  monitor.close();
});

test('a repair that fails in every stage leaves the old audio and shows the warning', async () => {
  const denied = Object.assign(Error('denied'), { name: 'NotAllowedError' });
  const t = await sendingMonitor({}, { stuck: true, capture: () => Promise.reject(denied) });
  const { monitor, session, context, contexts, mic, calls, fields, pill, state, model, hear, pass, flush, fire } = t;
  context.suspend = async () => { calls.push('suspend'); throw Error('busy'); };
  model();
  for (let i = 0; i < 2; i++) {
    pass(4, 1000);
    await flush();
  }
  pass(4, 1000);
  await flush();
  // The new context never starts: it is closed after a while.
  assert.equal(contexts.length, 2);
  fire(3000);
  await flush();
  assert.equal(contexts[1].state, 'closed');
  assert.equal(session.context, context);
  pass(4, 1000);
  await flush();
  assert.equal(calls.at(-1), 'microphone');
  assert.notEqual(mic.stopped, true);
  pass(20, 1000);
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /kein Ton vom Mikrofon/);
  assert.equal(fields['[data-restart]'].hidden, false);
  hear();
  assert.equal(pill(), 'Aktiv');
  monitor.close();
});

test('the volume alarm counts as active only once its readings can raise an alarm', async () => {
  for (const ticks of [[2], [1, 2]]) {
    const slow = await sendingMonitor({ duration: 2 }, { worklet: false });
    for (let i = 0; i < 60; i++) slow.pass(ticks[i % ticks.length], ticks[i % ticks.length] * 1000, 0.5);
    assert.equal(slow.noises.length, 0);
    assert.deepEqual(slow.states, [true], 'no all-clear, ticks ' + ticks);
    assert.equal(slow.pill(), 'Pausiert');
    slow.pass(3);
    assert.deepEqual(slow.states, [true, false]);
    slow.monitor.close();
  }

  // A long minimum duration must not look like an outage at the start.
  const long = await sendingMonitor({ duration: 30 }, { worklet: false });
  long.pass(4);
  assert.deepEqual(long.states, [true]);
  long.pass(2);
  assert.deepEqual(long.states, [true, false]);
  long.monitor.close();
});

test('changing answer times of the model do not hide a lasting noise', async () => {
  for (const delays of [[100, 1200], [100, 100, 1200]]) {
    const dog = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
    dog.model();
    dog.listen(45, delays);
    assert.equal(dog.noises.length, 0);
    assert.equal(dog.pill(), 'Pausiert', 'silent and active, delays ' + delays);
    assert.deepEqual(dog.states, [true, false, true], 'no flapping');
    dog.monitor.close();
  }
  const fast = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
  fast.model();
  fast.listen(45, [100]);
  assert.ok(fast.noises.length);
  const some = await sendingMonitor({ duration: 2, detect: ['dog'], cry_prefilter: 60 });
  some.model();
  some.listen(45, [100, 100, 100, 1200]);
  assert.ok(some.noises.length);
  some.monitor.close();
  // Three late answers in a row, for example while the device is busy.
  fast.listen(6, [1200, 1200, 1200, 100, 100, 100, 100, 100, 100, 100]);
  assert.equal(fast.pill(), 'Aktiv');
  fast.monitor.close();
});

test('an interrupted audio clock does not count as loud', async () => {
  const { monitor, context, noises, pass } = await sendingMonitor({ duration: 2 }, { worklet: false });
  pass(1.1, 100, 0.5);
  context.state = 'interrupted';
  context.onstatechange();
  pass(1, 100, 0);
  context.state = 'running';
  context.onstatechange();
  pass(1.5, 100, 0.5);
  assert.equal(noises.length, 0);
  pass(1, 100, 0.5);
  assert.equal(noises.length, 1);
  monitor.close();
});

test('talking before the first analysis is no failed model', async () => {
  for (const worklet of [true, false]) {
    const { monitor, session, states, pill, model, listen, pass } = await sendingMonitor({}, { worklet });
    if (worklet) model();
    const sound = seconds => (worklet ? listen(seconds, [100], 0.0001) : pass(seconds));
    session.talking = Infinity;
    sound(40);
    assert.equal(pill(), 'Startet …');
    session.talking = 0;
    sound(3);
    assert.equal(pill(), 'Aktiv');
    assert.deepEqual(states, [true, false]);
    monitor.close();
  }
});

test('complete silence of a possibly filtered microphone warns only on the device itself', async () => {
  const { monitor, states, fields, pill, model, hear } = await sendingMonitor();
  const hint = () => fields['[data-quiet]'];
  model();
  for (let i = 0; i < 100; i++) hear(0.00001);
  assert.ok(!hint().textContent, 'a quiet room is no silence');
  for (let i = 0; i < 25; i++) hear(0);
  assert.ok(!hint().textContent);
  assert.equal(pill(), 'Aktiv');
  for (let i = 0; i < 10; i++) hear(0);
  assert.match(hint().textContent, /völlige Stille/);
  assert.equal(pill(), 'Kein Ton');
  assert.deepEqual(states, [true, false], 'no push');
  hear(0.00001);
  assert.equal(hint().textContent, '');
  assert.equal(pill(), 'Aktiv');
  monitor.close();
});

test('a microphone muted in the system is never called active', async () => {
  const { monitor, mic, states, state, pill, model, hear } = await sendingMonitor();
  mic.getSettings = () => ({ noiseSuppression: false, echoCancellation: true });
  model();
  for (let i = 0; i < 20; i++) hear(0.00001);
  assert.equal(pill(), 'Aktiv');
  for (let i = 0; i < 35; i++) hear(0);
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /stumm geschaltet/);
  assert.deepEqual(states, [true, false, true], 'the parents are told');
  for (let i = 0; i < 20; i++) hear(0.00001);
  assert.equal(pill(), 'Aktiv');
  assert.deepEqual(states, [true, false, true, false]);
  monitor.close();
});

test('the screensaver cannot start over a failure that came before it', async () => {
  const { monitor, fields, timers, pill } = await sendingMonitor({ detect: ['dog'] }, { worklet: false });
  assert.equal(pill(), 'Pausiert');
  assert.equal(fields['[data-saver]'].disabled, true);
  assert.equal([...timers.values()].includes(30000), false);
  monitor.close();
});

// A canvas context that only accepts finite coordinates and balanced save/restore calls.
function sceneContext() {
  const state = { calls: 0, depth: 0, globalAlpha: 1 };
  return new Proxy(state, {
    get(target, key) {
      if (key in target) return target[key];
      return (...args) => {
        target.calls++;
        for (const arg of args) if (typeof arg === 'number') assert.ok(Number.isFinite(arg), `${String(key)}(${args})`);
        if (key === 'save') target.depth++;
        if (key === 'restore') target.depth--;
        if (/Gradient$/.test(String(key))) return { addColorStop() {} };
      };
    },
  });
}

async function nightScenes(t, reduced) {
  const frames = new Map();
  let id = 0, observers = 0, changed;
  const canvas = () => {
    const ctx = sceneContext();
    return { getContext: () => ctx, ctx, clientWidth: 390, clientHeight: 844 };
  };
  const still = {
    matches: reduced,
    addEventListener(type, fn) { changed = fn; },
    removeEventListener(type, fn) { if (changed === fn) changed = null; },
  };
  const globals = {
    document: { createElement: canvas },
    window: { devicePixelRatio: 3, matchMedia: () => still },
    requestAnimationFrame: fn => { frames.set(++id, fn); return id; },
    cancelAnimationFrame: key => frames.delete(key),
    ResizeObserver: class { observe() { observers++; } disconnect() { observers--; } },
  };
  const before = Object.fromEntries(Object.keys(globals).map(key => [key, globalThis[key]]));
  Object.assign(globalThis, globals);
  t.after(() => Object.assign(globalThis, before));
  const module = await import('../custom_components/chatassistant/cards/babyphone/scenes.mjs');
  return { ...module, canvas, frames, still, change: () => changed(), idle: () => !frames.size && !observers && !changed };
}

test('every night scene of the menu draws upright and across, moves and stops', async t => {
  const { scenes, play, canvas, frames, idle } = await nightScenes(t, false);
  const { CA_NIGHT_SCENES } = load({ caT: String });
  assert.deepEqual(Object.keys(scenes).sort(), Object.keys(CA_NIGHT_SCENES).sort());
  for (const [name, scene] of Object.entries(scenes)) {
    for (const [w, h] of [[390, 844], [1024, 768]]) {
      const ctx = sceneContext();
      scene.back(ctx, w, h, Math.min(w, h) / 100);
      for (const time of [0, 3, 24, 61, 40000]) scene.draw(ctx, w, h, Math.min(w, h) / 100, time);
      assert.equal(ctx.depth, 0, name);
      assert.equal(ctx.globalAlpha, 1, name);
    }
    const target = canvas();
    const stop = play(target, name);
    assert.equal(target.hidden, false);
    assert.ok(Math.max(target.width, target.height) <= 1600);
    const tick = now => {
      const [[key, fn]] = frames;
      const { calls } = target.ctx;
      frames.delete(key);
      fn(now);
      return target.ctx.calls > calls;
    };
    assert.ok(tick(1000));
    assert.equal(tick(1010), false, 'limits the frame rate');
    assert.ok(tick(1050));
    const { width } = target;
    for (let now = 1200; now < 5000; now += 150) tick(now);
    assert.ok(target.width < width, 'slow devices get a coarser picture');
    stop();
    assert.ok(idle());
  }
});

test('reduced motion shows a still night scene and follows the system setting', async t => {
  const { play, canvas, frames, still, change, idle } = await nightScenes(t, true);
  const target = canvas();
  const stop = play(target, 'dragon');
  assert.ok(target.ctx.calls > 0);
  assert.equal(frames.size, 0);
  still.matches = false;
  change();
  assert.equal(frames.size, 1);
  still.matches = true;
  change();
  assert.equal(frames.size, 0);
  stop();
  assert.ok(idle());
});

test('a mouse shows the screensaver controls without a click, a finger does not', () => {
  const { CaBabyphone, CaBabyScreensaver } = load({ caT: String });
  const fields = { '[data-sky]': { focus() {}, setAttribute() {} } };
  const controls = fields['[data-controls]'] = { hidden: true, querySelector: () => ({}) };
  const panel = { querySelector: key => fields[key] ??= { focus() {} }, classList: { add() {}, remove() {} } };
  const night = { ...new CaBabyphone({ _stationId: 'sender' }).night, scene: 'stars', delay: 0 };
  const saver = new CaBabyScreensaver({ panel, context: { state: 'running' } }, night, () => {});
  const move = (clientX, pointerType = 'mouse') => panel.onpointermove({ pointerType, clientX, clientY: 5 });
  move(0);
  move(50); // not showing yet
  assert.equal(controls.hidden, true);
  saver.show();
  move(50);
  move(52); // a resting mouse
  move(200, 'touch');
  assert.equal(controls.hidden, true);
  move(70);
  assert.equal(controls.hidden, false);
  fields['[data-sky]'].onclick();
  move(71);
  assert.equal(controls.hidden, true);
  move(90);
  assert.equal(controls.hidden, false);
  saver.close();
  assert.equal(panel.onpointermove, null);
});

test('music set to the screensaver starts with it once and again only by hand', () => {
  const { CaBabyphone, CaBabyScreensaver } = load({ caT: String });
  const run = settings => {
    const fields = { '[data-sky]': { focus() {}, setAttribute() {} } };
    fields['[data-controls]'] = { hidden: true, querySelector: () => ({}) };
    const panel = { querySelector: key => fields[key] ??= { focus() {} }, classList: { add() {}, remove() {} } };
    const night = { ...new CaBabyphone({ _stationId: 'sender' }).night, scene: 'stars', delay: 0, ...settings };
    const saver = new CaBabyScreensaver({ panel, context: { state: 'running' } }, night, () => {});
    let plays = 0;
    saver.music = { play() { plays++; this.active = saver.played = true; }, stop() { this.active = false; }, close() {} };
    return { saver, press: fields['[data-saver]'].onclick, plays: () => plays };
  };
  const off = run({});
  off.saver.show();
  off.press();
  assert.equal(off.plays(), 0);

  const { saver, press, plays } = run({ musicSaver: true });
  assert.equal(plays(), 0, 'not with the baby monitor');
  saver.show();
  assert.equal(plays(), 1);
  saver.hide();
  assert.ok(saver.music.active, 'a tap on the screen keeps the music');
  saver.music.active = false; // the timer ended
  saver.show();
  assert.equal(plays(), 1);
  saver.hide();
  press();
  assert.equal(plays(), 2);
  saver.toggleMusic(false);
  saver.hide();
  saver.show();
  assert.equal(plays(), 2);
  saver.close();
});

test('the screensaver runs its scene only while showing and falls back to the starry sky', async () => {
  const played = [];
  let stops = 0;
  const context = load({ caT: String });
  const { CaBabyphone, CaBabyScreensaver, caNightHtml } = context;
  const run = (scene, scenes) => {
    context.caNightScenes = scenes;
    const fields = { '[data-sky]': { focus() {}, setAttribute() {} } };
    fields['[data-controls]'] = { querySelector: () => ({}) };
    const panel = {
      querySelector: key => fields[key] ??= { focus() {} },
      classList: { add() {}, remove() {} },
    };
    const night = { ...new CaBabyphone({ _stationId: 'sender' }).night, scene, delay: 0 };
    return new CaBabyScreensaver({ panel, context: { state: 'running' } }, night, () => {});
  };
  const module = async () => ({ play: (canvas, scene) => { played.push(scene); return () => { stops++; }; } });
  const settle = () => new Promise(resolve => { setImmediate(resolve); });
  const saver = run('train', module);
  await settle();
  assert.deepEqual(played, []);
  saver.show();
  await settle();
  assert.deepEqual(played, ['train']);
  saver.hide();
  assert.equal(stops, 1);
  saver.show();
  saver.hide(); // closed again before the module answers
  await settle();
  assert.equal(played.length, 1);
  saver.show();
  await settle();
  saver.close();
  assert.equal(played.length, 2);
  assert.equal(stops, 2);

  const offline = run('sheep', async () => { throw Error('offline'); });
  offline.show();
  await settle();
  offline.close();
  const stars = run('stars', () => assert.fail('must not load the module'));
  stars.show();
  await settle();
  stars.close();
  assert.equal(played.length, 2);
  const settings = new CaBabyphone({ _stationId: 'sender' }).night;
  assert.match(caNightHtml({ ...settings, scene: 'sheep' }), /<i style[^]*<canvas data-scene hidden>/);

  // The scene can be changed while the screensaver runs.
  const live = run('stars', module);
  let shapes = 0;
  live.panel.querySelector('.sky svg').toggleAttribute = (name, hidden) => { shapes = hidden ? 0 : 1; };
  live.show();
  await settle();
  assert.equal(played.length, 2);
  await live.selectScene('dragon');
  await settle();
  assert.equal(played.at(-1), 'dragon');
  await live.selectScene('sheep');
  await settle();
  assert.equal(played.at(-1), 'sheep');
  assert.equal(stops, 3, 'the old scene ends first');
  await live.selectScene('moon');
  assert.equal(stops, 4);
  assert.equal(shapes, 1);
  assert.equal(live.panel.querySelector('[data-scene]').hidden, true);
  await live.selectScene('unknown');
  assert.equal(live.settings.scene, 'moon');
  live.hide();
  await live.selectScene('train');
  await settle();
  assert.equal(played.at(-1), 'sheep', 'nothing is drawn behind the dialog');
  live.show();
  await settle();
  assert.equal(played.at(-1), 'train');
  live.close();
  assert.match(caNightHtml({ ...settings, scene: 'moon' }), /viewBox="0 0 200 200" >/);
  assert.match(caNightHtml(settings), /viewBox="0 0 200 200" hidden>/);
});

test('local loops fade on the audio clock, with an independent timer and manual stop', async () => {
  const { CaSleepMusic } = load({ Math });
  const context = sleepContext();
  const mic = { getSettings: () => ({ echoCancellation: true }) };
  const stream = { getAudioTracks: () => [mic] };
  for (const [sound, minutes] of [['box', 0], ['pink', 15], ['ocean', 30], ['box', 60]]) {
    const states = [];
    const music = new CaSleepMusic({ context, stream }, { volume: 20, sound, minutes }, on => states.push(on));
    await music.play();
    const source = music.source;
    assert.equal(source.loop, true);
    assert.equal(source.buffer.duration, 16);
    assert.ok(source.buffer.getChannelData(0).some(x => Math.abs(x) > 0.01));
    assert.equal(music.volume.value, 0.2);
    music.duck();
    assert.deepEqual(music.ducking.events, []);
    if (minutes) {
      const end = source.startAt + minutes * 60;
      assert.equal(source.stopAt, end);
      assert.deepEqual(music.envelope.events.slice(-2), [['set', 1, end - 10], ['ramp', 0, end]]);
    } else {
      assert.equal(source.stopAt, undefined);
      music.stop();
      assert.equal(source.stopAt, context.currentTime + 1);
      assert.deepEqual(music.envelope.events.at(-1), ['ramp', 0, source.stopAt]);
    }
    source.onended();
    assert.deepEqual(states, [true, false]);
    assert.equal(music.source, null);
    assert.equal(source.outputs.length, 0);
  }
});

test('music needs confirmed echo cancellation and a late grant cannot start it after close', async () => {
  const { CaSleepMusic, CaBabyphone } = load({ caT: String });
  const monitor = new CaBabyphone({});
  let resolve, applied, echo = false;
  const mic = {
    getConstraints: () => ({ channelCount: 1 }),
    applyConstraints: value => { applied = value; return new Promise(done => { resolve = done; }); },
    getSettings: () => ({ echoCancellation: echo }),
  };
  const states = [];
  const session = monitor.session = {
    context: sleepContext(), stream: { getAudioTracks: () => [mic] },
    enableEcho: () => monitor.enableEcho(session),
  };
  const music = new CaSleepMusic(session, { sound: 'box', volume: 10 }, (...args) => states.push(args));
  const pending = music.play();
  assert.deepEqual(structuredClone(applied), { channelCount: 1, echoCancellation: { exact: true } });
  resolve();
  await pending;
  assert.equal(states[0][0], false);
  assert.match(states[0][1], /Echounterdrückung/);
  const retry = music.play();
  music.close();
  echo = true;
  resolve();
  await retry;
  assert.equal(states.length, 1);
  assert.equal(music.source, undefined);
});

test('switching to echo cancellation keeps the same device, worklet and peer, discarding late tracks', async () => {
  const old = {
    getSettings: () => ({ deviceId: 'mic', echoCancellation: false }),
    getConstraints: () => ({ channelCount: 1 }),
    async applyConstraints() { throw Object.assign(Error(), { name: 'OverconstrainedError' }); },
    stop() { this.stopped = true; },
  };
  const next = { getSettings: () => ({ echoCancellation: true }), stop() { this.stopped = true; } };
  let stopBeforeGrant = true;
  const { CaBabyphone } = load({
    console: { info() {} },
    navigator: { mediaDevices: { async getUserMedia(request) {
      assert.deepEqual(structuredClone(request), {
        audio: { channelCount: 1, deviceId: { exact: 'mic' }, echoCancellation: { exact: true } },
      });
      assert.ok(!old.stopped);
      if (stopBeforeGrant) monitor.session = null;
      return { getAudioTracks: () => [next] };
    } } },
  });
  const monitor = new CaBabyphone({});
  const sender = { track: old, async replaceTrack(track) { this.track = track; } };
  monitor.peers.set('peer', { getSenders: () => [sender] });
  const tracks = [old], analyser = {}, pcm = {};
  const context = sleepContext();
  const stream = { getAudioTracks: () => tracks, removeTrack: () => tracks.pop(), addTrack: track => tracks.push(track) };
  const input = context.createMediaStreamSource(stream);
  input.connect(analyser);
  input.connect(pcm);
  const session = monitor.session = { stream, input, context, cry: { connected: true, pcm } };
  await assert.rejects(monitor.enableEcho(session, analyser));
  assert.ok(next.stopped);
  assert.deepEqual(tracks, [old]);
  assert.deepEqual(input.outputs, [analyser, pcm]);
  monitor.session = session;
  stopBeforeGrant = false;
  next.stopped = false;
  await monitor.enableEcho(session, analyser);
  assert.ok(old.stopped);
  assert.deepEqual(tracks, [next]);
  assert.equal(sender.track, next);
  assert.deepEqual(input.outputs, []);
  assert.deepEqual(session.input.outputs, [analyser, pcm]);
});

test('simultaneous viewer alerts preserve baby feedback and close with their session', async () => {
  const { CaBabyphone } = load({ caT: String, caEscape: String });
  const monitor = new CaBabyphone({ _stations: [] });
  const dialogs = [];
  monitor.panel = (html, close) => {
    dialogs.push(html);
    return { close, querySelector: () => ({}) };
  };
  const event = { action: 'alert', source: 'cam', token: 'live', trigger: 'yamnet' };
  await monitor.event({ ...event, profile: 'baby', alert_id: 'cry' });
  await monitor.event({ ...event, profile: 'mouse' });
  assert.equal(monitor.alerts.size, 2);
  assert.match(dialogs[0], /Weinen erkannt/);
  assert.match(dialogs[1], /Maus/);
  assert.doesNotMatch(dialogs[1], /Fehlalarm/);
  await monitor.event({ action: 'stop', token: 'live' });
  assert.equal(monitor.alerts.size, 0);
});

function viewerFields() {
  const icon = { setAttribute(key, value) { this[key] = value; } };
  const button = () => ({ setAttribute(key, value) { this[key] = value; }, querySelector: () => icon });
  const fields = {
    '.baby-view': {
      dataset: {}, style: {}, querySelector: key => fields[key] ??= {}, remove() { this.removed = true; },
      toggleAttribute(key) { return this[key] = !this[key]; },
    },
    '[data-rooms]': { dataset: {}, append() {} },
    '[data-row-sound]': button(),
    '[data-row-picture]': button(),
    '[data-push] select': { replaceChildren() {}, add() {} },
    '[data-push-choices]': { replaceChildren() {} },
    '[data-remote]': { querySelector: () => ({}) },
    '.doorbell-media': { dataset: {} },
    '[data-missed]': { hidden: true },
    '[data-sound]': {
      setAttribute(key, value) { this[key] = value; },
      querySelector: () => icon, nextElementSibling: {},
    },
  };
  return fields;
}

test('viewer uses the doorbell panel, escaped title, media overlay and grouped controls', async () => {
  const fields = viewerFields();
  const dialog = {
    querySelector: key => fields[key] ??= {}, showModal() { this.open = true; }, focus() {},
    setAttribute() {}, close() { this.onclose(); },
  };
  const host = { attachShadow: () => ({ appendChild() {} }), remove() { this.removed = true; } };
  const { CaBabyphone } = load({
    caUiStyle() {}, caT: String, caEscape: text => text.replaceAll('<', '&lt;'), setTimeout() {},
    document: { createElement: tag => tag === 'dialog' ? dialog : host, body: { appendChild() {} } },
  });
  const monitor = new CaBabyphone({
    _stations: [{ station_id: 'cam', name: 'Test <cam>' }], _hass: { connection: new EventTarget() },
  });
  monitor.send = async () => true;
  await monitor.watch('cam', 'live');
  assert.ok(dialog.open);
  assert.match(dialog.innerHTML, /data-paused role="alert" hidden>Geräuscherkennung pausiert/);
  assert.match(dialog.className, /doorbell-panel/);
  const html = dialog.innerHTML.split('</style>')[1];
  assert.match(html, /doorbell-head[^]*mdi:baby-face-outline[^]*doorbell-title">Test &lt;cam>[^]*doorbell-clock/);
  assert.match(html, /doorbell-media" hidden>[^]*<video class="doorbell-player" autoplay playsinline>[^]*doorbell-status/);
  assert.doesNotMatch(html, /\bcontrols\b/);
  assert.match(html, /ca-camera-actions[^]*ca-camera-tiles[^]*data-sound aria-pressed="false"[^]*mdi:volume-off/);
  assert.match(html, /data-retry[^]*data-missed hidden aria-label="Weinen wurde übersehen"[^]*doorbell-actions[^]*doorbell-btn close/);
  assert.ok(fields['[data-missed]'].hidden);
  await monitor.event({ action: 'learning', token: 'live' });
  assert.equal(fields['[data-missed]'].hidden, false);
  fields['[data-close]'].onclick();
  assert.ok(host.removed);
  assert.equal(monitor.only, null);
});

test('only the latest detector state is retried after a signaling failure', async () => {
  const timers = new Map(), states = [];
  const { CaBabyphone } = load({
    setTimeout(fn, ms) { timers.set(fn, ms); return fn; },
    clearTimeout(id) { timers.delete(id); },
  });
  const monitor = new CaBabyphone({});
  const s = monitor.session = { token: 'live' };
  monitor.send = async (action, data) => {
    states.push([action, data.paused]);
    if (states.length === 1) throw Error();
    return !data.paused;
  };
  await monitor.reportDetection(s, true);
  assert.equal(timers.get(s.detectionRetry), 1000);
  await s.detectionRetry();
  assert.equal(timers.get(s.detectionRetry), 2000);
  await monitor.reportDetection(s, false);
  assert.equal(timers.size, 0);
  assert.deepEqual(states, [['ready', true], ['ready', true], ['ready', false]]);
});

test('a paused detector is visible on join and changes without reconnecting the viewer', async () => {
  const monitor = viewerFixture().create();
  monitor.send = async () => ({ phones: [], paused: true });
  await monitor.watch('cam', 'live', true);
  const s = monitor.only;
  const stream = s.media.srcObject = {};
  const pc = { iceConnectionState: 'connected', close() {} };
  monitor.peers.set('cam', pc);
  monitor.observePeer(s, 'cam', pc);
  pc.oniceconnectionstatechange();
  assert.equal(s.paused.hidden, false);
  for (const paused of [false, true]) {
    await monitor.event({ action: 'detection', token: 'live', source: 'cam', paused });
    assert.equal(s.paused.hidden, !paused);
    assert.equal(s.media.srcObject, stream);
    assert.equal(monitor.peers.get('cam'), pc);
    assert.ok(s.connected);
  }
  monitor.close();
});

test('viewer starts with audio, recovers blocked playback and checks video only on request', async () => {
  const timers = new Map(), commands = [], logs = [];
  const servers = [{ urls: 'turn:relay.invalid', credential: 'private' }];
  const { CaBabyphone } = load({
    caT: String, caEscape: String,
    console: { info: (...args) => logs.push(args) },
    setTimeout(fn, ms) { timers.set(fn, ms); return fn; },
    clearTimeout(id) { timers.delete(id); },
    RTCPeerConnection: class {
      constructor(config) {
        assert.equal(config.iceServers, servers);
        this.iceGatheringState = 'complete';
      }
      getStats() {
        return new Map([
          ['transport', { type: 'transport', selectedCandidatePairId: 'pair' }],
          ['pair', { localCandidateId: 'candidate' }],
          ['candidate', { candidateType: 'relay', address: 'private' }],
        ]);
      }
      setRemoteDescription() {}
      createAnswer() { return { sdp: 'private' }; }
      setLocalDescription(desc) { this.localDescription = desc; }
      close() { this.closed = true; }
    },
  });
  const run = ms => {
    const id = [...timers.keys()].find(key => timers.get(key) === ms);
    assert.ok(id, 'timer ' + ms);
    timers.delete(id);
    id();
  };
  const monitor = new CaBabyphone({
    _initialIceServers: servers, _hass: { connection: new EventTarget() }, _stations: [],
  });
  const elements = viewerFields();
  monitor.panel = () => ({ querySelector: key => elements[key] ??= {}, close() {} });
  monitor.send = async (action, data) => { commands.push([action, data.video]); return true; };
  await monitor.watch('cam', 'live');
  const { media: audio, status, play, picture, frame, overlay, sound } = monitor.only;
  assert.ok(frame.hidden);
  assert.ok(sound.disabled);
  const calls = [];
  audio.play = async () => {
    calls.push(!!audio.muted);
    if (calls.length === 1) throw Error();
  };
  const offer = { action: 'offer', peer: 'cam', token: 'live', sdp: 'private' };
  await monitor.event(offer);
  assert.equal(status.textContent, 'Verbinde …');
  const first = monitor.peers.get('cam');
  first.ontrack({ streams: [{}], track: { kind: 'audio' } });
  first.iceConnectionState = 'connected';
  first.oniceconnectionstatechange();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(play.hidden, false);
  assert.equal(sound['aria-pressed'], 'false');
  assert.equal(sound.disabled, false);
  await sound.onclick();
  assert.equal(play.hidden, true);
  assert.equal(sound['aria-pressed'], 'true');
  assert.equal(sound.querySelector('ha-icon').icon, 'mdi:volume-high');
  assert.deepEqual(calls, [false, false]);
  assert.equal(timers.size, 0);
  picture.checked = true;
  await picture.onchange();
  assert.equal(frame.hidden, false);
  assert.equal(frame.dataset.phase, 'poster');
  assert.equal(sound['aria-pressed'], 'false');
  assert.ok(first.closed);
  assert.equal(audio.srcObject, null);
  const video = monitor.only.media;
  assert.equal(video, elements.video);
  video.play = async () => {};
  await monitor.event(offer);
  const pc = monitor.peers.get('cam');
  const track = { kind: 'video', readyState: 'live', muted: false };
  const stream = { getVideoTracks: () => [] };
  pc.ontrack({ streams: [stream], track });
  pc.iceConnectionState = 'connected';
  pc.oniceconnectionstatechange();
  run(5000);
  assert.equal(status.textContent, 'Kein Videobild empfangen');
  assert.equal(overlay.textContent, status.textContent);
  stream.getVideoTracks = () => [track];
  video.videoWidth = 640;
  video.onresize();
  assert.equal(status.textContent, 'Verbunden');
  assert.equal(frame.dataset.phase, 'live');
  assert.equal(overlay.textContent, 'Live');
  video.onpause();
  assert.equal(play.hidden, false);
  assert.equal(overlay.hidden, true);
  await play.onclick();
  assert.equal(overlay.hidden, false);
  assert.equal(sound['aria-pressed'], 'true');
  for (const reason of ['muted', 'width']) {
    track.muted = reason === 'muted';
    video.videoWidth = track.muted ? 640 : 0;
    track.onmute();
    assert.equal(status.textContent, 'Verbunden');
    run(5000);
    assert.equal(status.textContent, 'Kein Videobild empfangen');
    track.muted = false;
    video.videoWidth = 640;
    track.onunmute();
    assert.equal(status.textContent, 'Verbunden');
  }
  // A short radio gap keeps the connection and the picture and heals by itself.
  // Home Assistant only hears that the picture is back, nothing is negotiated.
  const before = commands.length;
  for (const heals of [true, false]) {
    pc.iceConnectionState = 'disconnected';
    pc.oniceconnectionstatechange();
    pc.connectionState = 'disconnected';
    pc.onconnectionstatechange();
    assert.ok(!pc.closed);
    assert.equal(status.textContent, 'Verbinde wieder …');
    assert.equal(overlay.textContent, 'Verbinde wieder …');
    assert.equal(frame.dataset.phase, 'live');
    assert.ok([...timers.values()].includes(8000));
    assert.ok([...timers.values()].includes(20000)); // the outage warning still counts
    assert.deepEqual(commands.slice(before), heals ? [] : [['ready', undefined]]);
    if (!heals) break;
    pc.iceConnectionState = pc.connectionState = 'connected';
    pc.oniceconnectionstatechange();
    assert.equal(status.textContent, 'Verbunden');
    assert.equal(overlay.textContent, 'Live');
    assert.equal(timers.size, 0);
  }
  run(8000);
  assert.ok(pc.closed);
  run(1000);
  await monitor.event(offer);
  const again = monitor.peers.get('cam');
  again.iceConnectionState = 'connected';
  again.oniceconnectionstatechange();
  again.connectionState = 'failed';
  again.onconnectionstatechange();
  assert.ok(again.closed);
  assert.equal(frame.dataset.phase, 'poster');
  assert.equal(video.srcObject, null);
  run(1000);
  await monitor.event(offer);
  const next = monitor.peers.get('cam');
  next.iceConnectionState = 'disconnected';
  next.oniceconnectionstatechange();
  run(2000);
  await monitor.event({ action: 'offline', source: 'cam', token: 'live' });
  assert.equal(status.textContent, 'Sender getrennt');
  await monitor.event({ action: 'online', source: 'cam', token: 'live' });
  assert.equal(status.textContent, 'Verbinde wieder …');
  elements['[data-retry]'].onclick();
  monitor.connection.dispatchEvent(new Event('disconnected'));
  assert.deepEqual([...timers.values()], [20000]);
  await monitor.reconnect();
  monitor.close();
  assert.equal(timers.size, 0);
  assert.deepEqual(commands, [
    ['watch', false], ['answer', undefined], ['ready', undefined],
    ['resume', true], ['answer', undefined], ['ready', undefined], ['ready', undefined],
    ['resume', true], ['answer', undefined], ['ready', undefined],
    ['resume', true], ['answer', undefined], ['resume', true], ['resume', true],
    ['resume', true], ['resume', false], ['list', undefined], ['leave', undefined],
  ]);
  assert.match(JSON.stringify(logs), /relay/);
  assert.doesNotMatch(JSON.stringify(logs), /private|cam|live-token/);
});

test('the sender opens the chosen devices, each falls back alone and the defaults come last', async () => {
  const saved = new Map([['ca_dev_cam', 'desk'], ['ca_dev_mic', 'mic']]), calls = [];
  const all = [['videoinput', 'desk'], ['videoinput', 'crib'], ['audioinput', 'mic'], ['audioinput', 'other']]
    .map(([kind, deviceId]) => ({ kind, deviceId, label: 'Name ' + deviceId }));
  let listed = all, busy = [], name = 'NotReadableError', stopped = 0, opened = () => {};
  const { CaBabyphone } = load({
    window: Object.assign(new EventTarget(), { localStorage: { getItem: key => saved.get(key) ?? null } }),
    navigator: { mediaDevices: {
      enumerateDevices: async () => listed,
      getUserMedia: async request => {
        const pair = [request.audio.deviceId?.exact, request.video.deviceId?.exact];
        calls.push(pair);
        if (busy.includes('all') || pair.some(id => busy.includes(id))) throw Object.assign(new Error(), { name });
        opened();
        return { getTracks: () => [{ stop() { stopped++; } }] };
      },
    } },
  });
  const baby = new CaBabyphone({});
  const capture = async (...ids) => {
    calls.length = 0;
    busy = ids;
    await baby.capture(baby.session = {});
    return calls.at(-1);
  };
  const defaults = () => ({ ...baby.session.defaults });
  assert.deepEqual(await capture(), ['mic', 'desk']);
  saved.set('ca_dev_monitor', 'crib');
  saved.set('ca_dev_monitor_label', 'Name crib');
  assert.deepEqual(await capture(), ['mic', 'crib']);
  assert.equal(calls.length, 1);
  assert.deepEqual(defaults(), { camera: false, microphone: false });
  for (name of ['NotReadableError', 'OverconstrainedError']) {
    assert.deepEqual(await capture('crib'), ['mic', undefined]);
    assert.deepEqual(defaults(), { camera: true, microphone: false });
    assert.deepEqual(await capture('mic'), [undefined, 'crib']);
    assert.deepEqual(defaults(), { camera: false, microphone: true });
    assert.deepEqual(await capture('mic', 'crib'), [undefined, undefined]);
  }
  name = 'NotReadableError';
  await assert.rejects(capture('all'), { name });
  assert.deepEqual(calls.at(-1), [undefined, undefined]);
  name = 'NotAllowedError';
  await assert.rejects(capture('all'), { name });
  assert.equal(calls.length, 1);

  // Not plugged in: the camera for calls, then the default.
  listed = all.filter(device => device.deviceId !== 'crib');
  assert.deepEqual(await capture(), ['mic', 'desk']);
  assert.deepEqual(defaults(), { camera: true, microphone: false });

  // Names and ids stay hidden until access is granted, and the id is a new one.
  listed = [];
  name = 'OverconstrainedError';
  opened = () => { listed = [...all, { kind: 'videoinput', deviceId: 'new', label: 'Name crib' }].filter(device => device.deviceId !== 'crib'); };
  stopped = 0;
  assert.deepEqual(await capture('crib'), ['mic', 'new']);
  assert.equal(stopped, 1);
  assert.deepEqual(defaults(), { camera: false, microphone: false });

  calls.length = 0;
  const pending = baby.capture(baby.session = {});
  baby.session = null;
  await assert.rejects(pending, /stopped/);
  assert.equal(calls.length, 0);
});

test('a camera that is gone for good can be given up for the one from the settings', async () => {
  const saved = new Map([['ca_dev_monitor', 'crib'], ['ca_dev_monitor_label', 'Name crib']]);
  let listed = ['desk', 'other'], label = id => 'Name ' + id;
  const { CaBabyphone } = load({
    caT: (text, ...values) => text.replace(/\{(\d)\}/g, (_, i) => values[i]),
    window: Object.assign(new EventTarget(), { localStorage: {
      getItem: key => saved.get(key) ?? null, setItem: (key, value) => saved.set(key, value),
    } }),
    navigator: { mediaDevices: {
      enumerateDevices: async () => listed.map(deviceId => ({ kind: 'videoinput', deviceId, label: label(deviceId) })),
      getUserMedia: async request => {
        const deviceId = request.video.deviceId?.exact ?? 'desk';
        if (!listed.includes(deviceId)) throw Object.assign(new Error(), { name: 'OverconstrainedError' });
        label = id => 'Name ' + id; // Names appear once access is granted.
        const track = { getSettings: () => ({ deviceId }), stop() {} };
        return { getTracks: () => [track], getVideoTracks: () => [track] };
      },
    } },
  });
  const baby = new CaBabyphone({});
  const begin = async () => {
    const elements = {};
    const session = baby.session = { panel: { querySelector: key => elements[key] ??= {} } };
    session.stream = await baby.capture(session);
    baby.showDefaults(session);
    return { note: elements['[data-default]'], back: elements['[data-camera-back]'] };
  };
  for (const hidden of [false, true]) {
    if (hidden) label = () => '';
    saved.set('ca_dev_monitor', 'crib');
    const { note, back } = await begin();
    assert.match(note.textContent, /^Kamera nicht verfügbar/);
    assert.equal(back.hidden, false);
    await back.onclick();
    assert.equal(note.hidden, true);
    assert.equal(back.hidden, true);
    assert.deepEqual([saved.get('ca_dev_monitor'), saved.get('ca_dev_monitor_label')], ['', '']);
    assert.equal((await begin()).note.hidden, true, 'also after the next start');
    saved.set('ca_dev_monitor_label', 'Name crib');
  }

  // The camera from the settings is gone as well: the note stays, the way back is used up.
  saved.set('ca_dev_monitor', 'crib');
  saved.set('ca_dev_cam', 'lost');
  const both = await begin();
  await both.back.onclick();
  assert.equal(both.note.hidden, false);
  assert.equal(both.back.hidden, true);

  // Plugged in: nothing to give up.
  listed = ['desk', 'crib'];
  saved.set('ca_dev_monitor', 'crib');
  const found = await begin();
  assert.equal(found.note.hidden, true);
  assert.equal(found.back.hidden, true);
});

test('preview switches the outgoing track without reopening the microphone', async () => {
  const saved = new Map();
  const old = { getSettings: () => ({ deviceId: 'a' }), stop() { this.stopped = true; } };
  const next = {};
  const { CaBabyphone } = load({
    Option: class {}, caT: String,
    window: Object.assign(new EventTarget(), { localStorage: { getItem: key => saved.get(key) ?? null, setItem: (key, value) => saved.set(key, value) } }),
    navigator: { mediaDevices: {
      enumerateDevices: async () => ['a', 'b'].map(deviceId => ({ kind: 'videoinput', deviceId, label: 'Camera ' + deviceId })),
      getUserMedia: async constraints => {
        assert.equal(constraints.audio, undefined);
        assert.equal(constraints.video.deviceId.exact, 'b');
        return { getVideoTracks: () => [next] };
      },
    } },
  });
  const monitor = new CaBabyphone({});
  const sender = { track: old, async replaceTrack(track) { this.track = track; } };
  monitor.peers.set('peer', { getSenders: () => [sender] });
  const elements = { '[data-camera]': { add() {} } };
  const tracks = [old];
  const session = monitor.session = {
    panel: { querySelector: key => elements[key] ??= {} },
    stream: { getVideoTracks: () => tracks, removeTrack: () => tracks.pop(), addTrack: t => tracks.push(t) },
  };
  await monitor.preview(session);
  const preview = elements['[data-preview]'];
  assert.equal(preview.muted, true);
  elements['[data-toggle]'].onclick();
  assert.equal(preview.hidden, true);
  const select = elements['[data-camera]'];
  assert.equal(select.value, 'a');
  select.value = 'b';
  await select.onchange();
  assert.ok(old.stopped);
  assert.equal(sender.track, next);
  assert.deepEqual(tracks, [next]);
  assert.deepEqual([...saved], [['ca_dev_monitor', 'b'], ['ca_dev_monitor_label', 'Camera b']]);
});

test('only an interrupted sender requests its own token after registration', async () => {
  const values = new Map(), commands = [];
  const { CaBabyphone } = load({
    caT: String,
    sessionStorage: {
      setItem: (key, value) => values.set(key, value),
      getItem: key => values.get(key),
      removeItem: key => values.delete(key),
    },
  });
  const card = { _stationId: 'source', _hass: { connection: new EventTarget() } };
  const sender = new CaBabyphone(card);
  sender.panel = () => ({ close() {}, querySelector: () => ({}) });
  let stopped = 0;
  sender.open({ token: 'live', stream: { getTracks: () => [{ stop() { stopped++; } }] } }, '');
  sender.remember('live');
  card._hass.connection.dispatchEvent(new Event('disconnected'));
  assert.equal(stopped, 1);
  assert.equal(sender.session, null);
  const resumed = new CaBabyphone(card);
  let error;
  resumed.panel = html => { error = html; };
  resumed.send = async (action, data) => { commands.push({ action, ...data }); return false; };
  await resumed.reconnect();
  assert.match(error, /role="alert"/);
  assert.deepEqual(commands, [{ action: 'resume', token: 'live' }, { action: 'list', view: 'late' }]);
  assert.equal(values.size, 0);
  await resumed.reconnect();
  assert.deepEqual(commands[2], { action: 'list', view: 'late' });
  sender.open({ token: 'live' }, '');
  sender.remember('live');
  sender.close(false);
  assert.equal(values.size, 0);
});

function viewerFixture(audioSession, extra = {}) {
  const values = new Map(), commands = [];
  const document = Object.assign(new EventTarget(), { createElement: () => ({}) });
  const window = Object.assign(new EventTarget(), { localStorage: { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) } });
  window.location = new URL('https://example.invalid/card?keep=yes');
  const { CaBabyphone } = load({
    window, document, URL, URLSearchParams, caT: String, caEscape: String,
    navigator: { audioSession, ...extra.navigator }, MediaMetadata: extra.MediaMetadata,
    history: { replaceState(_state, _title, url) { window.location = url; } },
    localStorage: {
      setItem: (key, value) => values.set(key, value),
      getItem: key => values.get(key),
      removeItem: key => values.delete(key),
    },
    Option: class { constructor(text, value) { Object.assign(this, { text, value }); } },
    setTimeout: extra.setTimeout ?? (() => {}),
  });
  const create = (station = 'parent', id = 'owner') => {
    const monitor = new CaBabyphone({
      _stationId: station, _stations: [], _hass: { connection: new EventTarget(), user: { id } },
    });
    monitor.panel = () => {
      const fields = viewerFields();
      return { querySelector: key => fields[key] ??= {}, close() {} };
    };
    monitor.send = async (action, data) => {
      commands.push({ action, ...data });
      if (action === 'list') return {};
      return { phones: [{ service: 'mobile_app_test', name: 'Test' }] };
    };
    return monitor;
  };
  return { values, commands, create, document, window };
}

test('sound toggle preserves mute across media changes and releases only playback sessions', async () => {
  for (const type of ['auto', 'play-and-record']) {
    const audioSession = { type };
    const { create } = viewerFixture(audioSession);
    const monitor = create();
    await monitor.watch('cam', 'live');
    const s = monitor.only;
    const { sound, picture } = s;
    const icon = sound.querySelector('ha-icon');
    const playing = type === 'auto' ? 'playback' : type;
    s.media.srcObject = {};
    s.media.play = async () => {};
    await monitor.play(s);
    assert.equal(audioSession.type, playing);
    assert.equal(sound['aria-pressed'], 'true');
    assert.equal(sound.nextElementSibling.textContent, 'Ton aus');
    await sound.onclick();
    assert.equal(s.media.muted, true);
    assert.equal(audioSession.type, type);
    assert.equal(sound['aria-pressed'], 'false');
    assert.equal(icon.icon, 'mdi:volume-off');
    assert.equal(sound.nextElementSibling.textContent, 'Ton an');
    picture.checked = true;
    await picture.onchange();
    assert.equal(s.media.muted, true);
    s.media.srcObject = {};
    s.media.play = async () => {};
    await monitor.play(s);
    assert.equal(audioSession.type, type);
    await sound.onclick();
    assert.equal(s.media.muted, false);
    assert.equal(icon.icon, 'mdi:volume-high');
    assert.equal(audioSession.type, playing);
    monitor.close();
    assert.equal(audioSession.type, type);
  }
});

test('a late viewer joins with audio first and never reopens a manually closed session', async () => {
  const { create, commands, document } = viewerFixture();
  const monitor = create();
  const send = monitor.send;
  let invited = true;
  monitor.send = async (action, data) => {
    const result = await send(action, data);
    return invited && action === 'list' ? { cam: 'live' } : result;
  };
  document.hidden = true;
  await monitor.reconnect();
  assert.deepEqual(commands, []);
  document.hidden = false;
  document.dispatchEvent(new Event('visibilitychange'));
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(commands, [
    { action: 'list', view: 'late' },
    { action: 'watch', source: 'cam', token: 'live', video: false, probe: true },
  ]);
  await monitor.event({ action: 'invite', source: 'cam', token: 'live' });
  assert.equal(commands.length, 2);
  monitor.close();
  invited = false;
  await monitor.reconnect();
  assert.equal(monitor.only, null);
  assert.deepEqual(commands.at(-1), { action: 'list', view: 'late' });
  await monitor.event({ action: 'invite', source: 'cam', token: 'new' });
  assert.deepEqual(commands.at(-1), { action: 'watch', source: 'cam', token: 'new', video: false, probe: true });
  monitor.destroy();
});

test('an expired viewer token cannot hide a new invitation on registration', async () => {
  const { create, commands } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'old');
  const send = monitor.send;
  monitor.send = async (action, data) => {
    const result = await send(action, data);
    if (action === 'resume') return false;
    return action === 'list' ? { cam: 'new' } : result;
  };
  await monitor.reconnect();
  assert.deepEqual(commands.slice(1), [
    { action: 'resume', source: 'cam', token: 'old', video: false, probe: true },
    { action: 'list', view: 'late' },
    { action: 'watch', source: 'cam', token: 'new', video: false, probe: true },
  ]);
  assert.equal(monitor.only.token, 'new');
  monitor.destroy();
});

test('a viewer joins again when a sender returns after Home Assistant gave up', async () => {
  const { create, commands, values } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'live');
  await monitor.event({ action: 'stop', source: 'cam', token: 'live', failed: true });
  assert.equal(monitor.only.status.textContent, 'Sender getrennt');
  assert.equal(values.size, 0);
  commands.length = 0;
  await monitor.event({ action: 'online', source: 'cam', token: 'other' });
  assert.deepEqual(commands, []);
  await monitor.event({ action: 'online', source: 'cam', token: 'live' });
  assert.deepEqual(commands, [{ action: 'resume', source: 'cam', token: 'live', video: false, probe: true }]);
  assert.equal(values.size, 1);
  assert.ok(!monitor.only.ended);
  monitor.destroy();
});

test('sender handles concurrent receiver requests and only approves a current ticket once', async () => {
  const { create, commands, document } = viewerFixture();
  const monitor = create();
  const requests = confirmationList();
  document.createElement = requests.createElement;
  const panel = { querySelector: key => key === '[data-confirmations]' && requests };
  monitor.session = { token: 'live', panel, confirmations: new Map() };
  const request = { action: 'confirm', peer: 'legacy', token: 'live', ticket: 'once', name: 'Tablet' };
  await monitor.event({ ...request, token: 'old' });
  assert.equal(requests.rows.size, 0);
  await monitor.event(request);
  await monitor.event(request);
  await monitor.event({ ...request, peer: 'other', ticket: 'two', name: 'Phone' });
  assert.equal(requests.rows.size, 2);
  const [tablet, phone] = requests.rows;
  assert.match(tablet.innerHTML, /Tablet[^]*Freigeben[^]*Ablehnen/);
  assert.match(phone.innerHTML, /Phone/);
  phone.querySelector('[data-decline]').onclick();
  assert.deepEqual([...requests.rows], [tablet]);
  await monitor.event({ ...request, action: 'cancel_confirm' });
  assert.equal(requests.rows.size, 0);
  await monitor.event({ ...request, ticket: 'new' });
  await monitor.event({ ...request, action: 'cancel_confirm' });
  await tablet.querySelector('[data-allow]').onclick();
  assert.deepEqual(commands, []);
  assert.equal(requests.rows.size, 1);
  const [current] = requests.rows;
  const allow = current.querySelector('[data-allow]');
  await allow.onclick();
  await allow.onclick();
  assert.equal(requests.rows.size, 0);
  assert.deepEqual(commands, [{ action: 'watch', peer: 'legacy', token: 'live', ticket: 'new' }]);
});

test('standby, page cache, app restart and WS registration resume only the remembered viewer', async () => {
  const { values, commands, create, document, window } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'live');
  const resume = { action: 'resume', source: 'cam', token: 'live', video: false, probe: true };
  assert.deepEqual(JSON.parse([...values.values()][0]), { source: 'cam', token: 'live' });
  assert.equal(commands.length, 1);
  document.hidden = true;
  document.dispatchEvent(new Event('visibilitychange'));
  await monitor.reconnect();
  assert.equal(commands.length, 1);
  document.hidden = false;
  document.dispatchEvent(new Event('visibilitychange'));
  assert.deepEqual(commands[1], resume);
  assert.equal(monitor.only.status.textContent, 'Verbinde wieder …');
  window.dispatchEvent(new Event('pagehide'));
  assert.equal(monitor.only, null);
  assert.equal(values.size, 1);
  window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted: true }));
  assert.deepEqual(commands.at(-1), resume);
  monitor.destroy();
  commands.length = 0;
  for (const other of [create('other'), create('parent', 'other')]) {
    await other.reconnect();
    other.destroy();
  }
  assert.deepEqual(commands, Array(2).fill({ action: 'list', view: 'late' }));
  commands.length = 0;
  const reopened = create();
  await reopened.reconnect();
  reopened.connection.dispatchEvent(new Event('disconnected'));
  reopened.card._hass.connection = new EventTarget();
  await reopened.reconnect();
  assert.equal(reopened.connection, reopened.card._hass.connection);
  const late = { action: 'list', view: 'late' };
  assert.deepEqual(commands, [resume, late, resume, late]);
  document.dispatchEvent(new Event('visibilitychange'));
  assert.deepEqual(commands, [resume, late, resume, late, resume]);
  await reopened.event({ action: 'stop', token: 'live' });
  assert.equal(values.size, 0);
  assert.equal(reopened.only, null);
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(commands.length, 5);
});

test('a stop lost with the connection survives reload and tab handoff and is sent once after registration', async () => {
  const { values, commands, create } = viewerFixture();
  const stops = () => commands.filter(c => c.action === 'stop');
  const sender = create('cam');
  const send = sender.send;
  sender.send = async () => { throw Error('offline'); };
  await sender.stopSender('old', true);
  assert.deepEqual(stops(), []);
  const [key] = [...values.keys()].filter(k => k.includes('_stop_'));
  assert.equal(key, 'chatassistant_babyphone_cam_stop_owner');
  sender.send = send;
  sender.destroy();
  // Another user and another station do not see it.
  for (const other of [create('cam', 'other'), create('room')]) await other.reconnect();
  assert.deepEqual(stops(), []);
  // The reloaded page sends it after the next babyphone_ready, with only that token.
  const reloaded = create('cam');
  await reloaded.reconnect();
  assert.deepEqual(stops(), [{ action: 'stop', token: 'old', failed: true }]);
  assert.equal(values.has(key), false);
  await reloaded.reconnect();
  await create('cam').reconnect();
  assert.equal(stops().length, 1);
});

test('a kept stop is dropped when the server does not know the session or after twelve hours', async () => {
  const { values, commands, create } = viewerFixture();
  const stops = () => commands.filter(c => c.action === 'stop');
  const key = 'chatassistant_babyphone_cam_stop_owner';
  const sender = create('cam');
  sender.send = async (action, data) => { commands.push({ action, ...data }); return false; };
  values.set(key, JSON.stringify({ token: 'old', at: Date.now() }));
  await sender.reconnect();
  // A restarted monitor has a new token: the old stop cannot end it, and is not sent again.
  assert.deepEqual(stops(), [{ action: 'stop', token: 'old' }]);
  assert.equal(values.has(key), false);
  await sender.reconnect();
  assert.equal(stops().length, 1);
  values.set(key, JSON.stringify({ token: 'stale', at: Date.now() - 12 * 3600 * 1000 - 1 }));
  await create('cam').reconnect();
  assert.equal(values.has(key), false);
  for (const bad of ['{', JSON.stringify({ at: Date.now() })]) {
    values.set(key, bad);
    await create('cam').reconnect();
  }
  assert.equal(stops().length, 1);
});

test('two tabs of one station send a kept stop only once', async () => {
  const { values, commands, create } = viewerFixture();
  const key = 'chatassistant_babyphone_cam_stop_owner';
  values.set(key, JSON.stringify({ token: 'old', at: Date.now() }));
  const tabs = [create('cam'), create('cam')];
  let answer;
  const pending = new Promise(resolve => { answer = resolve; });
  for (const tab of tabs) {
    tab.send = async (action, data) => {
      commands.push({ action, ...data });
      return action === 'stop' ? pending : {};
    };
  }
  const first = tabs[0].reconnect();
  await tabs[1].reconnect();
  answer(true);
  await first;
  await tabs[1].reconnect();
  assert.deepEqual(commands.filter(c => c.action === 'stop'), [{ action: 'stop', token: 'old' }]);
  assert.equal(values.has(key), false);
  // A tab that failed to send leaves it to itself only until its claim runs out.
  values.set(key, JSON.stringify({ token: 'next', at: Date.now(), tab: 'gone', until: Date.now() - 1 }));
  await tabs[1].reconnect();
  assert.equal(commands.filter(c => c.action === 'stop').length, 2);
});

test('a page reloaded right after Stop sends it once the claim of the old page ran out', async () => {
  const timers = [];
  const { values, commands, create } = viewerFixture(undefined, { setTimeout: (run, ms) => timers.push({ run, ms }) });
  const stops = () => commands.filter(c => c.action === 'stop');
  const key = 'chatassistant_babyphone_cam_stop_owner';
  const left = create('cam');
  // The page closes before the server or the connection answers.
  left.send = () => new Promise(() => {});
  void left.stopSender('old');
  assert.equal(values.has(key), true);
  const reloaded = create('cam');
  await reloaded.reconnect();
  assert.deepEqual(stops(), []);
  const retry = timers.at(-1);
  assert.ok(retry.ms > 14000 && retry.ms <= 15100);
  values.set(key, JSON.stringify({ ...JSON.parse(values.get(key)), until: Date.now() - 1 }));
  retry.run();
  await new Promise(setImmediate);
  assert.deepEqual(stops(), [{ action: 'stop', token: 'old' }]);
  assert.equal(values.has(key), false);
});

test('a newer stop is kept when an older one is answered', async () => {
  const { values, commands, create } = viewerFixture();
  const sender = create('cam');
  let answer;
  sender.send = (action, data) => {
    commands.push({ action, ...data });
    return new Promise(resolve => { answer = resolve; });
  };
  const older = sender.stopSender('old');
  sender.send = async () => { throw Error('offline'); };
  await sender.stopSender('new');
  answer(true);
  await older;
  assert.equal(JSON.parse(values.get('chatassistant_babyphone_cam_stop_owner')).token, 'new');
});

test('a sleeping sender or network error keeps the token, revocation and manual close clear it', async () => {
  const { create, values, document } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'live');
  monitor.send = async () => 'offline';
  await monitor.reconnect();
  assert.equal(monitor.only.status.textContent, 'Sender getrennt');
  monitor.send = async () => { throw Error(); };
  await monitor.reconnect();
  assert.equal(values.size, 1);
  monitor.send = async () => false;
  await monitor.reconnect();
  assert.equal(values.size, 0);
  assert.equal(monitor.only, null);
  monitor.send = async () => true;
  await monitor.watch('cam', 'live');
  monitor.close();
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(values.size, 0);
  assert.equal(monitor.only, null);
});

test('only a closed view says goodbye, a lost one is reported as lost', async () => {
  const { create, commands, document, window } = viewerFixture();
  const leaves = () => commands.splice(0).filter(c => c.action === 'leave');
  const viewer = { action: 'leave', source: 'cam', token: 'live' };
  const lost = { ...viewer, failed: true };
  const monitor = create();
  await monitor.watch('cam', 'live');
  window.dispatchEvent(new Event('pagehide'));
  assert.deepEqual(leaves(), [lost]);
  window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted: true }));
  await new Promise(resolve => setImmediate(resolve));
  // The connection breaks in the background: Home Assistant still counts it as connected.
  document.hidden = true;
  await monitor.connectViewer(monitor.only);
  assert.deepEqual(leaves(), [lost]);
  document.hidden = false;
  await monitor.connectViewer(monitor.only);
  // Closed by hand while offline: said once more after the reconnect, not after a new visit.
  const send = monitor.send;
  monitor.send = async () => { throw Error('offline'); };
  monitor.close();
  await new Promise(resolve => setImmediate(resolve));
  monitor.send = send;
  await monitor.reconnect();
  await monitor.reconnect();
  assert.deepEqual(leaves(), [viewer]);
  monitor.send = async () => { throw Error('offline'); };
  await monitor.watch('cam', 'live');
  monitor.close();
  await new Promise(resolve => setImmediate(resolve));
  monitor.send = send;
  await monitor.watch('cam', 'live');
  await monitor.reconnect();
  assert.deepEqual(leaves(), []);
  monitor.close();
  assert.deepEqual(leaves(), [viewer]);
});

test('only a connected live view reports that it listens', async () => {
  const { create, commands } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'live');
  const s = monitor.only;
  const pc = { iceConnectionState: 'checking', close() {} };
  monitor.peers.set('cam', pc);
  monitor.observePeer(s, 'cam', pc);
  pc.oniceconnectionstatechange();
  assert.deepEqual(commands.map(c => c.action), ['watch']);
  assert.equal(commands[0].probe, true);
  pc.iceConnectionState = 'connected';
  pc.oniceconnectionstatechange();
  pc.oniceconnectionstatechange();
  assert.deepEqual(commands.slice(1), [{ action: 'ready', source: 'cam', token: 'live' }]);
  monitor.close();
});

test('an older Home Assistant part still starts the monitor', async () => {
  const { create } = viewerFixture();
  const monitor = create();
  let sent = [], code = 'invalid_format';
  monitor.send = async (action, data) => {
    sent.push({ action, ...data });
    if (code !== 'invalid_format' || 'listener_warning' in data) throw Object.assign(Error(), { code });
    return true;
  };
  const options = { token: 'live', detect: ['baby'], listener_warning: true };
  assert.equal(await monitor.begin(options), true);
  assert.deepEqual(sent, [
    { action: 'start', ...options }, { action: 'start', token: 'live', detect: ['baby'] },
  ]);
  sent = [];
  code = 'unauthorized';
  await assert.rejects(monitor.begin(options));
  assert.equal(sent.length, 1);
});

test('a phone without a choice is told what it misses and can choose with one tap', async () => {
  const { create, commands } = viewerFixture();
  const monitor = create();
  const open = async answer => {
    const send = monitor.send;
    if (answer) monitor.send = async () => answer;
    await monitor.watch('cam', 'live');
    monitor.send = send;
    return monitor.only.pushHint;
  };
  let buttons;
  const panel = monitor.panel;
  monitor.panel = (...args) => {
    const d = panel(...args);
    d.querySelector('[data-push-choices]').replaceChildren = (...items) => { buttons = items; };
    return d;
  };
  const phones = [{ service: 'mobile_app_test', name: 'Test' }];
  for (const answer of [{ phones: [] }, { phones: [{ ...phones[0], selected: true }] }]) {
    assert.equal((await open(answer)).hidden, true);
    monitor.close();
  }
  let hint = await open();
  assert.equal(hint.hidden, false);
  await buttons[0].onclick();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(commands.at(-1), { action: 'watch', source: 'cam', token: 'live', phone: 'mobile_app_test' });
  assert.equal(hint.hidden, true);
  monitor.close();
  hint = await open();
  assert.equal(hint.hidden, false);
  buttons.at(-1).onclick();
  assert.equal(hint.hidden, true);
  monitor.close();
  assert.equal((await open()).hidden, true);
});

test('push is opt-in and its link opens the authorized monitor after explicit close', async () => {
  const { create, commands, window } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'live');
  const select = monitor.only.panel.querySelector('[data-push] select');
  assert.equal(select.value, '');
  select.value = 'mobile_app_test';
  await select.onchange();
  assert.deepEqual(commands.at(-1), { action: 'watch', source: 'cam', token: 'live', phone: 'mobile_app_test' });
  monitor.close();
  const link = 'a'.repeat(32);
  window.location.searchParams.set('ca_babyphone', link);
  const send = monitor.send;
  monitor.send = async (action, data) => {
    if (action !== 'list') return send(action, data);
    assert.deepEqual({ ...data }, { link });
    return { cam: 'live' };
  };
  window.dispatchEvent(new Event('location-changed'));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(window.location.search, '?keep=yes');
  assert.deepEqual(commands.at(-1), { action: 'resume', source: 'cam', token: 'live', video: false, probe: true });
  monitor.close();
  window.location.searchParams.set('ca_babyphone', link);
  monitor.send = async () => ({});
  await monitor.reconnect();
  assert.equal(monitor.only, null);
});

const deviceRows = {
  createElement: () => ({ button: {}, querySelector() { return this.button; } }),
};

test('the sender can revoke a sleeping viewer without interrupting another viewer', async () => {
  const { CaBabyphone } = load({
    document: deviceRows, caT: String, caEscape: String,
  });
  const monitor = new CaBabyphone({ _stations: [{ station_id: 'a', name: 'A' }] });
  const rows = [];
  const list = { append: row => rows.push(row) };
  monitor.session = { token: 'live', panel: { querySelector: () => list } };
  const commands = [];
  monitor.send = async (action, data) => commands.push({ action, ...data });
  monitor.peers.set('b', {});
  await monitor.event({
    action: 'viewers', token: 'live',
    viewers: [{ station: 'a', sleeping: true }, { station: 'b', sleeping: false }],
  });
  assert.match(list.innerHTML, /Gemerkte Geräte/);
  assert.match(rows[0].innerHTML, /A<small>Schläft</);
  assert.match(rows[1].innerHTML, /b<small>Verbunden</);
  await rows[0].button.onclick();
  assert.deepEqual(commands, [{ action: 'leave', peer: 'a', token: 'live' }]);
  assert.ok(monitor.peers.has('b'));
});

const folder = { title: 'Night', media_content_id: 'media-source://media_source/local/Night', can_expand: true };
const tracks = ['one', 'two'].map(title => ({
  title, media_content_id: folder.media_content_id + '/' + title + '.mp3',
  media_content_type: 'audio/mpeg', can_play: true,
}));
const contents = [
  tracks[0], { ...tracks[0], title: 'Video', media_content_type: 'video/mp4' },
  { ...tracks[0], can_play: false }, folder, tracks[1],
];
const speakerId = 'media_player.test_speaker';

test('sleep browser selects audio folders or player media and saves only device preferences', async () => {
  const saved = new Map(), requests = [], buttons = [];
  const fields = {
    '[name="source"]': { value: 'sound' },
    '[data-browse]': { focus() {} },
    '[data-media-list]': { set textContent(value) { buttons.length = 0; }, appendChild(b) { buttons.push(b); } },
  };
  const sections = ['sound', 'library', 'speaker'].map(source => ({ dataset: { source } }));
  const { CaBabyphone } = load({
    caT: String, caEscape: String,
    document: { createElement: () => ({ setAttribute(key, value) { this[key] = value; } }) },
    localStorage: { getItem: key => saved.get(key), setItem: (key, value) => saved.set(key, value) },
    FormData: class {
      getAll(key) { return key === 'detect' ? ['baby'] : []; }
      get(key) { return fields['[name="' + key + '"]']?.value; }
      has(key) { return ['music', 'shuffle', 'repeat'].includes(key); }
    },
  });
  const playlist = { title: 'List', media_content_id: 'spotify:playlist:test', media_content_type: 'playlist',
    can_play: true, can_expand: true };
  const card = { _stationId: 'test', _stations: [], _hass: {
    states: { [speakerId]: { attributes: { friendly_name: 'Speaker' } }, 'sensor.test': {} },
    async callWS(request) {
      if (request.type === 'chatassistant/dream_post') throw Error('older Home Assistant part');
      requests.push(structuredClone(request));
      if (request.entity_id) return { children: [playlist] };
      return { children: request.media_content_id ? contents : [folder] };
    },
  } };
  const monitor = new CaBabyphone(card);
  monitor.send = async () => ({});
  monitor.start = data => assert.doesNotMatch(JSON.stringify(data), /Night|spotify|media_player/);
  monitor.panel = html => {
    assert.match(html, /name="source"[^]*Klang[^]*Eigene Musik[^]*Lautsprecher/);
    assert.match(html, /value="media_player.test_speaker">Speaker/);
    assert.doesNotMatch(html, /sensor.test/);
    return {
      querySelector: key => fields[key] ??= {},
      querySelectorAll: key => key === '[data-source]' ? sections : [],
      close() {},
    };
  };
  await monitor.menu();
  const browse = fields['[data-browse]'], source = fields['[name="source"]'];
  assert.equal(browse.hidden, true);
  source.value = 'library';
  source.onchange();
  assert.deepEqual(sections.map(s => s.hidden), [true, false, true]);
  await new Promise(resolve => { setImmediate(resolve); });
  assert.equal(requests.splice(0)[0].media_content_id, 'media-source://media_source', 'looks for an own folder');
  fields['[data-selection]'].textContent = '';
  await browse.onclick();
  await buttons[0].onclick();
  assert.deepEqual(requests[1], { type: 'media_source/browse_media', media_content_id: folder.media_content_id });
  assert.deepEqual(buttons.map(b => b.textContent), ['Zurück', 'Diesen Ordner wählen', '♪ one', '› Night', '♪ two']);
  buttons[1].onclick();
  const submit = () => fields.form.onsubmit({ preventDefault() {}, target: fields.form });
  submit();
  const settings = new CaBabyphone(card).night;
  assert.equal(settings.source, 'library');
  assert.equal(settings.libraryId, folder.media_content_id);
  assert.ok(settings.folder && settings.shuffle && settings.repeat);
  assert.doesNotMatch(saved.get(monitor.nightKey), /one\.mp3/);
  assert.equal(new CaBabyphone({ ...card, _stationId: 'other' }).night.source, 'sound');

  source.value = 'speaker';
  source.onchange();
  await browse.onclick();
  assert.match(fields['[data-media-status]'].textContent, /Lautsprecher/);
  fields['[name="player"]'].value = speakerId;
  await browse.onclick();
  await buttons[0].onclick();
  assert.deepEqual(requests.at(-1), {
    type: 'media_player/browse_media', entity_id: speakerId, media_content_type: 'playlist',
    media_content_id: playlist.media_content_id,
  });
  buttons.at(-1).onclick();
  submit();
  const next = new CaBabyphone(card).night;
  assert.equal(next.source, 'speaker');
  assert.equal(next.player, speakerId);
  assert.equal(next.mediaId, playlist.media_content_id);
  assert.equal(next.mediaType, 'playlist');
  card._hass.callWS = async () => { throw Error('private'); };
  await browse.onclick();
  assert.match(fields['[data-media-status]'].textContent, /^Medien nicht verfügbar/);
});

function sleepPlayback(settings, globals = {}) {
  const timers = new Map(), calls = [], states = [], played = [], watch = [];
  const { CaSleepMusic, CaSleepSpeaker } = load({
    caT: String,
    // The audio clock watchdog runs beside the playback timers.
    setTimeout(fn, ms) { if (ms === 1500) watch.push(fn); else timers.set(fn, ms); return fn; },
    clearTimeout(fn) { timers.delete(fn); const i = watch.indexOf(fn); if (i >= 0) watch.splice(i, 1); },
    Audio: class {
      async play() { played.push(this.src); }
      pause() { this.paused = true; }
      removeAttribute(name) { delete this[name]; }
      load() {}
    },
    ...globals,
  });
  const hass = {
    states: { [speakerId]: { state: 'idle' } },
    hassUrl: url => 'https://test.invalid' + url,
    async callService(domain, service, data) { calls.push([domain, service, structuredClone(data)]); },
    async callWS(request) {
      calls.push(structuredClone(request));
      if (request.type === 'chatassistant/babyphone_music') return true;
      if (request.type === 'media_source/browse_media') return { children: contents };
      return { url: '/media/test?signature=' + calls.length, mime_type: 'audio/mpeg' };
    },
  };
  const session = {
    context: sleepContext(), token: 'live', card: { _hass: hass, _stationId: 'cam' },
    stream: { getAudioTracks: () => [{ getSettings: () => ({ echoCancellation: true }) }] },
  };
  const Music = settings.source === 'speaker' ? CaSleepSpeaker : CaSleepMusic;
  const music = new Music(session, settings, (...args) => states.push(args));
  const fire = ms => {
    const fn = [...timers.keys()].find(fn => timers.get(fn) === ms);
    assert.ok(fn, 'missing timer ' + ms);
    timers.delete(fn);
    return fn();
  };
  return { music, session, hass, calls, played, states, timers, fire, watch };
}

test('library playlist resolves each track again on repeat, fades and stops only the output', async () => {
  const settings = { source: 'library', libraryId: folder.media_content_id, folder: true,
    volume: 25, minutes: 15, duck: true, repeat: true };
  const { music, session, played, calls, fire, states, timers } = sleepPlayback(settings);
  await music.play();
  const { source } = music;
  const { audio } = source;
  const [envelope] = source.outputs;
  const [ducking] = envelope.outputs;
  const [volume] = ducking.outputs;
  assert.deepEqual(volume.outputs, [session.context.destination]);
  assert.equal(volume.gain.value, 0.25);
  assert.deepEqual(envelope.gain.events.slice(-2), [['set', 1, 900], ['ramp', 0, 910]]);
  music.duck();
  assert.deepEqual(ducking.gain.events.slice(-2), [['target', 0.2, 10, 0.2], ['target', 1, 20, 1.5]]);
  assert.equal(calls.length, 2);
  await audio.onended();
  await audio.onended();
  assert.deepEqual(calls, [
    { type: 'media_source/browse_media', media_content_id: folder.media_content_id },
    ...[tracks[0], tracks[1], tracks[0]].map(t => ({
      type: 'media_source/resolve_media', media_content_id: t.media_content_id,
    })),
  ]);
  assert.deepEqual(played, [2, 3, 4].map(n => 'https://test.invalid/media/test?signature=' + n));
  assert.equal(timers.size, 1);
  fire(900000);
  assert.ok(audio.paused);
  assert.equal(audio.src, undefined);
  assert.equal(source.outputs.length, 0);
  assert.deepEqual(states.map(s => s[0]), [true, false]);
});

test('own music and videos drop their signed address as soon as the connection is lost', async () => {
  // After a restart, HA would count another request with the old one as a failed login.
  const { music, played } = sleepPlayback({ source: 'library', libraryId: tracks[0].media_content_id, volume: 20, repeat: true });
  await music.play();
  const { audio } = music.source;
  assert.match(audio.src, /signature=/);

  const made = [];
  const stage = { children: [], append(e) { this.children.push(e); } };
  const { CaBabyphone, CaBabyScreensaver, caPlayPictures } = load({
    document: { createElement: () => {
      const e = {
        tagName: 'VIDEO', load() {}, removeAttribute(name) { delete this[name]; },
        remove() { stage.children = stage.children.filter(c => c !== e); },
        set src(url) { Object.defineProperty(e, 'src', { value: url, configurable: true }); setImmediate(() => e.onloadeddata()); },
      };
      made.push(e);
      return e;
    } },
  });
  const card = { _stationId: 'source', _hass: {
    connection: new EventTarget(), callWS: async () => ({ url: '/media/long.mp4?signature=1', mime_type: 'video/mp4' }),
  } };
  const saver = Object.assign(Object.create(CaBabyScreensaver.prototype), {
    panel: {}, music, endScene: caPlayPictures(card, { imageId: 'long.mp4', imageFolder: false }, stage),
  });
  for (let i = 0; i < 3; i++) await new Promise(resolve => { setImmediate(resolve); });
  assert.match(stage.children[0].src, /signature=/);

  const monitor = new CaBabyphone(card);
  monitor.panel = () => ({ close() {}, querySelector: () => ({}) });
  monitor.open({ token: 'live', saver }, '');
  card._hass.connection.dispatchEvent(new Event('disconnected'));
  assert.deepEqual([audio.paused, audio.src, music.active], [true, undefined, false]);
  assert.deepEqual([stage.children.length, made[0].src], [0, undefined]);
  assert.equal(played.length, 1);
});

test('shuffle plays each audio file once and late signed URLs cannot restart a closed sender', async () => {
  const settings = { source: 'library', libraryId: folder.media_content_id, folder: true, volume: 20, shuffle: true };
  const { music, calls } = sleepPlayback(settings, { Math: { floor: Math.floor, random: () => 0 } });
  await music.play();
  const { audio } = music.source;
  await audio.onended();
  await audio.onended();
  assert.equal(music.active, false);
  assert.deepEqual(calls.slice(1).map(r => r.media_content_id), [tracks[1].media_content_id, tracks[0].media_content_id]);
  const single = sleepPlayback({ ...settings, folder: false, libraryId: tracks[0].media_content_id });
  let resolve;
  single.hass.callWS = () => new Promise(done => { resolve = done; });
  const pending = single.music.play();
  single.music.close();
  resolve({ url: '/media/test' });
  await pending;
  assert.deepEqual(single.played, []);
  assert.equal(single.music.active, false);
});

test('library audio requires confirmed echo cancellation and reports inaccessible media', async () => {
  const { music, calls, states, session, hass, played } = sleepPlayback({
    source: 'library', libraryId: tracks[0].media_content_id, volume: 20,
  });
  let echo = false;
  session.stream.getAudioTracks = () => [{ getSettings: () => ({ echoCancellation: echo }) }];
  session.enableEcho = async () => {};
  await music.play();
  assert.match(states.at(-1)[1], /Echounterdrückung/);
  assert.equal(calls.length, 0);
  echo = true;
  hass.callWS = async () => ({ url: '/movie', mime_type: 'video/mp4' });
  await music.play();
  assert.match(states.at(-1)[1], /Medien nicht verfügbar/);
  assert.deepEqual(played, []);
  assert.equal(music.active, false);
});

test('speaker delegates playback, timer, cries and slider changes to the sender WS', async () => {
  const settings = { source: 'speaker', player: speakerId, mediaId: 'spotify:playlist:test',
    volume: 25, minutes: 30, duck: true };
  const { music, calls, states, session, timers } = sleepPlayback(settings);
  const base = { type: 'chatassistant/babyphone_music', station_id: 'cam', token: 'live', entity_id: speakerId };
  await music.play();
  music.duck();
  music.duck();
  settings.volume = 50;
  await music.setVolume();
  assert.deepEqual(calls, [
    { ...base, action: 'start', media_content_id: settings.mediaId, media_content_type: 'playlist',
      minutes: 30, volume: 0.25 },
    { ...base, action: 'duck' }, { ...base, action: 'duck' },
    { ...base, action: 'volume', volume: 0.5 },
  ]);
  assert.equal(timers.size, 0);
  const { CaBabyphone } = load();
  const monitor = new CaBabyphone(session.card);
  monitor.session = { ...session, saver: { music } };
  await monitor.event({ action: 'music_stopped', token: 'stale', success: true });
  assert.equal(music.active, true);
  await monitor.event({ action: 'music_stopped', token: 'live', success: true });
  music.duck();
  assert.equal(calls.length, 4);
  assert.deepEqual(states, [[true], [false]]);
  await music.play();
  await music.stop();
  assert.deepEqual(calls.at(-1), { ...base, action: 'stop' });
});

test('speaker survives sender disconnect and reconnect without restarting playback', async () => {
  const settings = { source: 'speaker', player: speakerId, mediaId: 'radio', volume: 25, minutes: 15 };
  const { music, calls, session } = sleepPlayback(settings);
  await music.play();
  music.close(true);
  const { CaSleepSpeaker } = load();
  const resumed = new CaSleepSpeaker({ ...session, speaker: speakerId }, settings, () => {});
  assert.equal(resumed.active, true);
  await resumed.play();
  assert.equal(calls.length, 1);
  await resumed.stop();
  assert.equal(calls[1].action, 'stop');
});

test('speaker refuses missing, off and unauthorized players without leaking errors', async () => {
  const settings = { source: 'speaker', player: 'media_player.missing', mediaId: 'radio', volume: 10 };
  const { music, calls, hass, states } = sleepPlayback(settings);
  await music.play();
  settings.player = speakerId;
  hass.states[speakerId].state = 'off';
  await music.play();
  assert.equal(calls.length, 0);
  hass.states[speakerId].state = 'idle';
  hass.callWS = async () => { throw Error('private'); };
  await music.play();
  assert.equal(states.length, 3);
  for (const [active, message] of states) {
    assert.equal(active, false);
    assert.match(message, /Lautsprecher nicht verfügbar/);
    assert.doesNotMatch(message, /private/);
  }
});

test('a rejected speaker command does not claim playback has stopped', async () => {
  const { music, hass, states } = sleepPlayback({
    source: 'speaker', player: speakerId, mediaId: 'radio', volume: 25, minutes: 0,
  });
  await music.play();
  hass.callWS = async () => false;
  await music.setVolume();
  await music.stop();
  assert.equal(music.active, true);
  assert.equal(states.length, 3);
  for (const [active, message] of states.slice(1)) {
    assert.equal(active, true);
    assert.match(message, /Lautsprecher nicht verfügbar/);
  }
});

test('manual stop fades the tablet and ignores a pending track change even after restart', async () => {
  const { music, hass, played, timers, fire } = sleepPlayback({
    source: 'library', libraryId: tracks[0].media_content_id, volume: 20, minutes: 30, repeat: true,
  });
  await music.play();
  const first = music.source.audio;
  let resolve;
  const callWS = hass.callWS;
  hass.callWS = () => new Promise(done => { resolve = done; });
  const pending = first.onended();
  music.stop();
  assert.deepEqual(music.envelope.events.at(-1), ['ramp', 0, 11]);
  assert.equal(timers.size, 1);
  fire(1000);
  assert.ok(first.paused);
  hass.callWS = callWS;
  await music.play();
  resolve({ url: '/media/stale' });
  await pending;
  assert.equal(played.length, 2);
  assert.equal(music.active, true);
  music.close();
  assert.equal(timers.size, 0);
});

test('closing the sender stops a late speaker start and leaves no running timer', async () => {
  const { music, hass, calls, states, timers } = sleepPlayback({
    source: 'speaker', player: speakerId, mediaId: 'radio', mediaType: 'channel', volume: 15, minutes: 15,
  });
  const started = Promise.withResolvers(), response = Promise.withResolvers();
  const call = hass.callWS;
  hass.callWS = async request => {
    const ok = await call(request);
    if (request.action === 'start') {
      started.resolve();
      await response.promise;
    }
    return ok;
  };
  const pending = music.play();
  await started.promise;
  assert.equal(calls.at(-1).media_content_type, 'channel');
  music.close();
  response.resolve();
  await pending;
  assert.equal(calls.at(-1).action, 'stop');
  assert.equal(timers.size, 0);
  assert.deepEqual(states, []);
});

test('a stalled audio clock stops the music with a message, a running one keeps it', async () => {
  const running = sleepPlayback({ source: 'sound', sound: 'box', volume: 20, minutes: 0 });
  await running.music.play();
  assert.equal(running.watch.length, 1);
  running.session.context.currentTime += 1.5;
  await running.watch.shift()();
  assert.equal(running.music.active, true);

  const stalled = sleepPlayback({ source: 'sound', sound: 'box', volume: 20, minutes: 0 });
  let resumed = 0;
  Object.assign(stalled.session.context, { async suspend() {}, async resume() { resumed++; } });
  await stalled.music.play();
  await stalled.watch.shift()();
  assert.equal(resumed, 1);
  assert.equal(stalled.music.active, true);
  await stalled.watch.shift()();
  assert.equal(stalled.music.active, false);
  assert.match(stalled.states.at(-1)[1], /keinen Ton/);
});

test('manual stop of a loop also ends by wall clock when the audio clock stands', async () => {
  const { music, fire, states } = sleepPlayback({ source: 'sound', sound: 'ocean', volume: 20, minutes: 0 });
  await music.play();
  const { source } = music;
  music.stop();
  assert.equal(source.stopAt, 11);
  fire(1000);
  assert.equal(music.active, false);
  assert.deepEqual(states.map(s => s[0]), [true, false]);
});

test('outage warning waits 20 s across retries, repeats until acknowledged and rearms on recovery', async () => {
  const timers = new Map(), rings = [];
  const { CaBabyphone } = load({
    caT: String, caEscape: String,
    setTimeout(fn, ms) { timers.set(fn, ms); return fn; },
    clearTimeout(id) { timers.delete(id); },
  });
  const monitor = new CaBabyphone({
    _hass: { connection: new EventTarget() }, _stations: [],
    _audioSynth: { playRingChime: (...args) => rings.push(args) },
  });
  const fields = viewerFields();
  monitor.panel = html => {
    assert.match(html, /data-outage hidden[^]*role="alert"[^]*data-ack/);
    return { querySelector: key => fields[key] ??= {}, close() {} };
  };
  monitor.send = async () => 'offline';
  await monitor.watch('cam', 'test');
  const s = monitor.only;
  const first = s.warningTimer;
  assert.equal(timers.get(first), 20000);
  monitor.retry(s);
  assert.equal(first, s.warningTimer);
  const connect = () => {
    const pc = { iceConnectionState: 'connected', close() {} };
    monitor.peers.set('cam', pc);
    monitor.observePeer(s, 'cam', pc);
    pc.oniceconnectionstatechange();
  };
  connect();
  assert.ok(!timers.has(first));
  assert.equal(rings.length, 0);
  monitor.disconnect();
  const fire = ms => {
    const timer = s.warningTimer;
    assert.equal(timers.get(timer), ms);
    timers.delete(timer);
    timer();
  };
  fire(20000);
  assert.equal(s.warning.hidden, false);
  assert.deepEqual(rings, [['classic', true]]);
  fire(10000);
  s.ack.onclick();
  monitor.retry(s);
  assert.equal(rings.length, 2);
  assert.ok(!timers.has(s.warningTimer));
  connect();
  assert.equal(s.warning.hidden, true);
  await monitor.event({ action: 'stop', token: 'test', failed: true });
  fire(20000);
  assert.equal(rings.length, 3);
  s.ack.onclick();
  assert.equal(monitor.only, null);
  assert.equal(timers.size, 0);
});

test('noise reports retry with backoff and only a rejected session probe ends capture', async () => {
  const timers = new Map(), commands = [];
  const { CaBabyphone } = load({
    caT: String, setTimeout(fn, ms) { timers.set(fn, ms); return fn; },
    clearTimeout(fn) { timers.delete(fn); },
  });
  const monitor = new CaBabyphone({ _hass: { connection: new EventTarget() } });
  monitor.panel = () => ({ close() {} });
  const s = { token: 'live' };
  monitor.open(s, '');
  monitor.remember(s.token);
  const responses = [Error(), false, true, true, false, false];
  monitor.send = async (action, data) => {
    commands.push({ action, ...data });
    const result = responses.shift();
    if (result instanceof Error) throw result;
    return result;
  };
  const retry = async ms => {
    const [[fn, wait]] = timers;
    assert.equal(wait, ms);
    timers.delete(fn);
    await fn();
    assert.equal(monitor.session, s);
  };
  const hit = { trigger: 'level' };
  await monitor.report(s, hit);
  await retry(1000);
  await retry(2000);
  assert.equal(timers.size, 0);
  assert.deepEqual(commands.map(c => c.action), ['noise', 'noise', 'resume', 'noise']);
  assert.ok(commands[2].probe);
  await monitor.report(s, hit);
  assert.equal(monitor.session, null);
  assert.deepEqual(commands.at(-1), { action: 'stop', token: 'live', failed: true });
});

test('visibility renews a released wake lock only for the active sender', async () => {
  const document = new EventTarget(), locks = [];
  const { CaBabyphone } = load({
    document, navigator: { wakeLock: { request: async type => {
      assert.equal(type, 'screen');
      const lock = { released: false, release() { this.released = true; } };
      locks.push(lock);
      return lock;
    } } },
  });
  const monitor = new CaBabyphone({ _hass: { connection: new EventTarget() } });
  monitor.panel = () => ({ close() {} });
  monitor.open({ token: 'test' }, '');
  const show = async hidden => {
    document.hidden = hidden;
    document.dispatchEvent(new Event('visibilitychange'));
    document.dispatchEvent(new Event('visibilitychange'));
    await new Promise(resolve => setImmediate(resolve));
  };
  await show(false);
  await show(false);
  assert.equal(locks.length, 1);
  locks[0].release();
  await show(true);
  assert.equal(locks.length, 1);
  await show(false);
  assert.equal(locks.length, 2);
  monitor.close(false);
  await show(false);
  assert.ok(locks[1].released);
  assert.equal(locks.length, 2);
});

test('the parent device stays awake, remembers the choice and releases the lock on close', async () => {
  const locks = [];
  const { create, document, values } = viewerFixture(undefined, { navigator: { wakeLock: { request: async () => {
    const lock = { released: false, release() { this.released = true; } };
    locks.push(lock);
    return lock;
  } } } });
  const settle = () => new Promise(resolve => setImmediate(resolve));
  const monitor = create();
  await monitor.watch('cam', 'live');
  await settle();
  assert.equal(locks.length, 1);
  // The system drops the lock with the screen; coming back takes a new one.
  locks[0].released = true;
  document.dispatchEvent(new Event('visibilitychange'));
  await settle();
  assert.equal(locks.length, 2);
  const box = monitor.only.panel.querySelector('[data-awake]');
  assert.equal(box.checked, true);
  box.checked = false;
  box.onchange();
  assert.ok(locks[1].released);
  document.dispatchEvent(new Event('visibilitychange'));
  await settle();
  assert.equal(locks.length, 2);
  monitor.close();
  assert.ok([...values.keys()].some(key => key.endsWith('_awake')));
  const next = create();
  await next.watch('cam', 'live');
  await settle();
  assert.equal(next.only.panel.querySelector('[data-awake]').checked, false);
  assert.equal(locks.length, 2);
  // Switched off while the browser is still answering: nothing stays on.
  const again = next.only.panel.querySelector('[data-awake]');
  again.checked = true;
  again.onchange();
  again.checked = false;
  again.onchange();
  await settle();
  assert.ok(locks[2].released);
  next.close();
});

test('the lock screen shows the monitor and a headset key cannot silence it', async () => {
  const handlers = {};
  const mediaSession = { metadata: null, setActionHandler: (key, run) => { handlers[key] = run; } };
  const { create } = viewerFixture(undefined, {
    navigator: { mediaSession }, MediaMetadata: class { constructor(data) { Object.assign(this, data); } },
  });
  const monitor = create();
  monitor.card._stations = [{ station_id: 'cam', name: 'Kinderzimmer' }];
  await monitor.watch('cam', 'live');
  assert.equal(mediaSession.metadata, null);
  const s = monitor.only;
  let plays = 0;
  s.media.srcObject = {};
  s.media.play = async () => { plays++; };
  await monitor.play(s);
  assert.equal(mediaSession.metadata.title, 'Kinderzimmer');
  handlers.pause();
  assert.equal(plays, 2);
  await s.sound.onclick();
  handlers.play();
  assert.equal(plays, 2, 'muted by hand stays muted');
  const call = mediaSession.metadata = { title: 'Anruf' };
  monitor.close();
  assert.equal(mediaSession.metadata, call, 'a call keeps its display');
  assert.equal(handlers.pause, null);
});

test('entry reload pauses the sender and requests capture again unless Stop was pressed', async () => {
  const { CaBabyphone } = load({ caT: String });
  const commands = [];
  const monitor = new CaBabyphone({ _stationId: 'cam', _hass: { connection: new EventTarget() } });
  let dismiss, offline = false;
  monitor.panel = (_html, onClose) => {
    dismiss = onClose;
    return { close() { onClose(); } };
  };
  monitor.send = async (action, data) => {
    commands.push({ action, ...data });
    if (offline) throw Error();
    return action === 'list' ? {} : true;
  };
  const pause = async () => {
    monitor.open({ token: 'live' }, '');
    monitor.remember('live');
    await monitor.event({ action: 'suspend', token: 'live' });
    assert.equal(monitor.only, null);
  };
  await pause();
  await monitor.event({ action: 'restore' });
  assert.deepEqual(commands, [{ action: 'resume', token: 'live' }]);
  await pause();
  offline = true;
  dismiss();
  offline = false;
  await monitor.event({ action: 'restore' });
  assert.deepEqual(commands.slice(1).map(c => c.action), ['stop', 'stop', 'list']);
  assert.ok(!commands[2].failed);
  assert.equal(monitor.resumeToken, null);
});

test('the admin chooses where running monitors show up', async () => {
  const { CaBabyphone } = load({ caT: String });
  const open = async (admin, menu, answer = true) => {
    const monitor = new CaBabyphone({ _stations: [], _hass: { user: { is_admin: admin } } });
    const seen = { commands: [], errors: 0, toggle: {} };
    monitor.error = () => { seen.errors += 1; };
    monitor.send = async (action, data) => {
      seen.commands.push({ action, ...data });
      return data.view === 'settings' ? answer : menu;
    };
    monitor.panel = html => {
      seen.html = html;
      return { querySelectorAll: () => [], querySelector: key => key === '[data-own-devices]' ? seen.toggle : {} };
    };
    await monitor.menu();
    return seen;
  };
  assert.doesNotMatch((await open(false, { own_devices: true })).html, /data-own-devices/);
  // An older Home Assistant part does not know the setting.
  assert.doesNotMatch((await open(true, {})).html, /data-own-devices/);
  const seen = await open(true, { own_devices: true });
  assert.match(seen.html, /data-own-devices checked/);
  seen.toggle.checked = false;
  await seen.toggle.onchange();
  assert.deepEqual(seen.commands.at(-1), { action: 'list', view: 'settings', own_devices: false });
  const failed = await open(true, { own_devices: true }, false);
  failed.toggle.checked = false;
  await failed.toggle.onchange();
  assert.equal(failed.toggle.checked, true);
  assert.equal(failed.errors, 1);
});

test('the admin can disable urgent push without starting capture', async () => {
  const { CaBabyphone } = load({ caT: String });
  const monitor = new CaBabyphone({ _stations: [], _hass: { user: { is_admin: true } } });
  const commands = [];
  monitor.send = async (action, data) => {
    commands.push({ action, ...data });
    return { urgent: true };
  };
  const toggle = {};
  monitor.panel = html => {
    assert.match(html, /data-urgent checked/);
    return { querySelectorAll: () => [], querySelector: key => key === '[data-urgent]' ? toggle : {} };
  };
  await monitor.menu();
  toggle.checked = false;
  await toggle.onchange();
  assert.deepEqual(commands.at(-1), { action: 'list', view: 'settings', urgent: false });
});

const ownRoot = 'media-source://media_source/local';

function ownMedia(existing = [], admin = true) {
  const uploads = [], picked = [], fields = {};
  const dialog = { querySelector: key => fields[key] ??= {} };
  const context = load({
    caT: (text, ...values) => text.replace(/\{(\d)\}/g, (_, i) => values[i]),
    FormData: class { append(key, value, name) { this[key] = name ?? value; } },
  });
  const card = { _hass: {
    user: { is_admin: admin },
    async callWS({ media_content_id: id }) {
      if (id === 'media-source://media_source') return { media_content_id: ownRoot + '/.', children: [] };
      if (!existing.length && !uploads.length) throw Error('missing');
      return { children: existing };
    },
    async fetchWithAuth(url, { body }) {
      uploads.push([url, body.media_content_id, body.file]);
      return { ok: body.file !== 'refused.mp3' };
    },
  } };
  const status = {};
  let chosen = '';
  const use = kind => context.caOwnMedia(dialog, card, kind, {
    status, reset() {}, chosen: () => chosen, choose: (item, folder) => { chosen = item.media_content_id; picked.push([item.media_content_id, folder]); },
  });
  return { ...context, card, fields, uploads, picked, status, use };
}

test('uploads go to one folder, keep files of the same name and name what failed', async () => {
  const m = ownMedia([{ title: 'image.jpg' }]);
  m.use('pictures');
  const input = m.fields['[data-files="pictures"]'];
  input.files = [
    { name: 'image.jpg', size: 1, type: 'image/jpeg' }, { name: 'image.jpg', size: 1, type: 'image/jpeg' },
    { name: '../a~b.png', size: 1, type: 'image/png' }, { name: 'photo.heic', size: 1, type: 'image/heic' },
    { name: 'long.mp4', size: 21 * 1024 * 1024, type: 'video/mp4' },
  ];
  await input.onchange();
  const target = ownRoot + '/babyphone/pictures';
  assert.deepEqual(m.uploads.map(u => u[2]), ['image-2.jpg', 'image-3.jpg', '__a_b.png']);
  assert.ok(m.uploads.every(u => u[0] === '/api/media_source/local_source/upload' && u[1] === target));
  assert.deepEqual(m.picked, [[target, true]]);
  assert.match(m.status.textContent, /babyphone\/pictures: 3 · Nicht hochgeladen: photo\.heic \(Format nicht unterstützt\), long\.mp4 \(21 MB, höchstens 20 MB\)$/);

  const music = ownMedia();
  music.use('music');
  const files = music.fields['[data-files="music"]'];
  files.files = [{ name: 'refused.mp3', size: 1, type: 'audio/mpeg' }];
  await files.onchange();
  assert.deepEqual(music.picked, [], 'nothing arrived, so nothing is selected');
  assert.match(music.status.textContent, /refused\.mp3 \(Übertragung fehlgeschlagen\)$/);
  assert.equal(music.fields['[data-upload="music"]'].disabled, false);

  assert.match(music.caUploadHtml(music.card, 'music'), /data-upload="music"/);
  const guest = music.caUploadHtml(ownMedia([], false).card, 'pictures');
  assert.match(guest, /JPEG, PNG, WebP oder GIF[^]*20 MB[^]*HEIC/, 'everyone sees the requirements');
  assert.doesNotMatch(guest, /<button|<input/);
});

test('files put into the folder by hand are found, but never replace a choice', async () => {
  const song = { title: 'a.mp3', media_content_id: 'x', can_play: true, media_content_type: 'audio/mpeg' };
  const found = ownMedia([song]);
  await found.use('music')();
  assert.deepEqual(found.picked, [[ownRoot + '/babyphone/music', true]]);
  await found.use('music')();
  assert.equal(found.picked.length, 1);
  const wrong = ownMedia([song]);
  await wrong.use('pictures')();
  assert.deepEqual(wrong.picked, []);
});

test('own pictures change, skip broken files, pick up new ones and leave nothing behind', async () => {
  const timers = new Map(), elements = [];
  const settle = async () => { for (let i = 0; i < 8; i++) await new Promise(resolve => { setImmediate(resolve); }); };
  const element = tag => {
    const e = {
      tagName: tag.toUpperCase(), load() {}, removeAttribute(key) { delete this[key]; },
      remove() { stage.children = stage.children.filter(c => c !== e); },
      set src(url) {
        this.url = url;
        setImmediate(() => url.includes('broken') ? e.onerror(Error()) : (e.onload ?? e.onloadeddata)());
      },
    };
    elements.push(e);
    return e;
  };
  const stage = { children: [], append(e) { this.children.push(e); } };
  const { caPlayPictures, caPictureItem } = load({
    document: { createElement: element },
    setTimeout(fn, ms) { const id = {}; timers.set(id, [fn, ms]); return id; },
    clearTimeout(id) { timers.delete(id); },
  });
  const run = async ms => {
    const [id, [fn]] = [...timers].find(([, t]) => t[1] === ms);
    timers.delete(id);
    fn();
    await settle();
  };
  const file = (name, type) => ({ title: name, media_content_id: name, media_content_type: type, can_play: true });
  assert.ok(!caPictureItem(file('x.svg', 'image/svg+xml')));
  let children = [file('a.jpg', 'image/jpeg'), file('broken.png', 'image/png'), file('b.mp4', 'video/mp4'), file('c.mp3', 'audio/mpeg')];
  const card = { _hass: { async callWS(request) {
    if (request.type === 'media_source/browse_media') return { children };
    return { url: '/media/' + request.media_content_id, mime_type: request.media_content_id.endsWith('mp4') ? 'video/mp4' : 'image/jpeg' };
  } } };
  const end = caPlayPictures(card, { imageId: 'folder', imageFolder: true }, stage);
  await settle();
  assert.deepEqual(stage.children.map(e => [e.url, e.className]), [['/media/a.jpg', 'shown']]);
  await run(30000);
  await run(0); // the broken one is skipped at once
  const video = stage.children.at(-1);
  assert.equal(video.url, '/media/b.mp4');
  assert.ok(video.muted && video.playsInline && !video.loop);
  await run(2500);
  assert.equal(stage.children.length, 1, 'the old picture is gone after the fade');
  children = [file('new.jpg', 'image/jpeg')];
  video.onended();
  await settle();
  assert.equal(stage.children.at(-1).url, '/media/new.jpg');
  const count = elements.length;
  await run(30000);
  assert.equal(elements.length, count, 'the only picture is not loaded again');
  end();
  assert.equal(stage.children.length, 0);

  const early = caPlayPictures(card, { imageId: 'one.jpg', imageFolder: false }, stage);
  early();
  await settle();
  assert.equal(stage.children.length, 0, 'closed before the address arrived');
});

test('the battery comes from the browser or the sensor picked in the iOS app, otherwise it stays unknown', async () => {
  const plain = value => JSON.parse(JSON.stringify(value));
  const hass = {
    entities: Object.fromEntries(['sensor.pad_battery_level', 'sensor.pad_battery_state', 'sensor.pad_battery_level_2']
      .map(id => [id, { platform: 'mobile_app' }])),
    states: {
      'sensor.pad_battery_level': { state: '64', attributes: { device_class: 'battery' } },
      'sensor.pad_battery_state': { state: 'Not Charging', attributes: {} },
      'sensor.pad_battery_level_2': { state: 'unavailable', attributes: { device_class: 'battery' } },
      'sensor.door_battery': { state: '5', attributes: { device_class: 'battery' } },
    },
  };
  const level = 'sensor.pad_battery_level';
  const browser = load({ navigator: { getBattery: async () => ({ level: 0.29, charging: false }) } });
  assert.deepEqual(plain(await browser.caBattery(hass, level)), { level: 29, charging: false });
  assert.equal(browser.caAppBatteries(hass).length, 0);
  const blocked = load({ navigator: { getBattery: async () => { throw Error(); } } });
  assert.equal(await blocked.caBattery(hass, level), null);
  // Safari: sensors may be hours old there, even with one selected.
  const safari = load({ navigator: {} });
  assert.equal(await safari.caBattery(hass, level), null);

  const window = Object.assign(new EventTarget(), { webkit: { messageHandlers: { externalBus: {} } } });
  const app = load({ navigator: {}, window });
  assert.deepEqual(plain(app.caAppBatteries(hass)), [level, level + '_2']);
  assert.equal(await app.caBattery(hass, ''), null);
  assert.equal(await app.caBattery(hass, 'sensor.door_battery'), null);
  assert.equal(await app.caBattery(hass, level + '_2'), null);
  for (const [state, charging] of [['Not Charging', false], ['Charging', true], ['Full', true], ['unknown', null]]) {
    hass.states['sensor.pad_battery_state'].state = state;
    assert.deepEqual(plain(await app.caBattery(hass, level)), { level: 64, charging });
  }
});

test('the sender reports only battery changes and repeats a failed report', async () => {
  const battery = { level: 0.5, charging: false }, sent = [];
  let answer = false;
  const { CaBabyphone } = load({ navigator: { getBattery: async () => battery } });
  const monitor = new CaBabyphone({});
  const s = monitor.session = { token: 'live' };
  monitor.send = async (action, data) => {
    sent.push([action, data.battery.level, data.battery.charging]);
    if (answer === null) throw Error();
    return answer;
  };
  for (answer of [false, null, true, true]) await monitor.reportBattery(s);
  assert.equal(sent.length, 3);
  battery.charging = true;
  await monitor.reportBattery(s);
  assert.deepEqual(sent.at(-1), ['battery', 50, true]);
  monitor.session = null;
  battery.level = 0.1;
  await monitor.reportBattery(s);
  assert.equal(sent.length, 4);
});

test('the viewer shows the battery notice on join, updates it quietly and clears it when offline', async () => {
  const monitor = viewerFixture().create();
  const changes = [], level = {};
  const alert = { get textContent() { return changes.at(-1); }, set textContent(text) { changes.push(text); } };
  const power = { hidden: true, querySelector: key => key === 'small' ? level : alert };
  const panel = monitor.panel;
  monitor.panel = (...args) => {
    const d = panel(...args), view = d.querySelector('.baby-view'), find = view.querySelector;
    view.querySelector = key => key === '[data-power]' ? power : find(key);
    return d;
  };
  monitor.send = async () => ({ phones: [], battery: { level: 64, low: false } });
  await monitor.watch('cam', 'live', true);
  assert.equal(power.hidden, false);
  assert.match(level.textContent, /64 %/);
  const event = battery => monitor.event({ action: 'battery', token: 'live', source: 'cam', battery });
  await event({ level: 63, low: false });
  assert.match(level.textContent, /63 %/);
  assert.equal(changes.length, 1);
  await event({ level: 19, low: true });
  assert.equal(changes.length, 2);
  assert.match(changes[1], /fast leer/);
  await event(null);
  assert.ok(power.hidden);
  await event({ level: 18, low: true });
  monitor.retry(monitor.only);
  assert.ok(power.hidden);
  monitor.close();
});

const lastStart = {
  detect: ['baby', 'dog'], targets: ['a', 'b'], priority: [], dark: true, sensitivity: 45, cry_sensitivity: 'high',
  cry_prefilter: 33, duration: 4, cooldown: 90, profiles: { dog: { targets: ['b', 'c'], min_score: 0.4 } },
};

function quickFixture(globals = {}) {
  const values = new Map(), contexts = [], starts = [], panels = [];
  const ctx = load({
    caT: (text, ...args) => text.replace(/\{(\d)\}/g, (_, i) => args[i]), caEscape: String,
    localStorage: { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) },
    navigator: {
      mediaDevices: { getUserMedia() {} },
      permissions: { query: async () => ({ state: 'granted' }) },
    },
    AudioContext: class {
      constructor() { contexts.push(this); }
      async resume() { this.resumed = true; }
      async close() { this.closed = true; }
    },
    ...globals,
  });
  const card = { _stationId: 'cam', _stations: [], _hass: { user: { id: 'owner' }, connection: new EventTarget() } };
  const monitor = new ctx.CaBabyphone(card);
  monitor.menuData = { targets: ['a', 'b'], profiles: { dog: ['b', 'c'] } };
  monitor.send = async () => monitor.menuData;
  monitor.panel = html => { panels.push(html); return { querySelector: () => ({}), querySelectorAll: () => [] }; };
  const { start } = monitor;
  monitor.start = async (options, context) => { starts.push({ options, context }); };
  const save = data => values.set('chatassistant_babyphone_cam_start_owner', JSON.stringify(data));
  save(lastStart);
  return { ...ctx, card, monitor, start, values, contexts, starts, panels, save };
}

test('one tap starts with the last settings and creates the audio context within the tap', async () => {
  const { monitor, contexts, starts, panels } = quickFixture();
  const pending = monitor.quickStart();
  assert.equal(contexts.length, 1);
  assert.ok(contexts[0].resumed);
  await Promise.all([pending, monitor.quickStart()]); // An impatient second tap.
  assert.equal(starts.length, 1);
  assert.deepEqual(JSON.parse(JSON.stringify(starts[0].options)), lastStart);
  assert.equal(starts[0].context, contexts[0]);
  assert.ok(!contexts[0].closed);
  assert.equal(panels.length, 0);
});

test('quick start opens the dialog with a reason instead of starting without a receiver or camera', async () => {
  const denied = {
    mediaDevices: { getUserMedia() {} },
    permissions: { query: async ({ name }) => ({ state: name === 'camera' ? 'denied' : 'granted' }) },
  };
  for (const [change, note, globals] of [
    [m => { m.menuData.targets = ['a']; }, /passen nicht mehr/],
    [m => { m.menuData.profiles = { dog: ['b'] }; }, /passen nicht mehr/],
    [() => {}, /ist gesperrt/, { navigator: denied }],
    [() => {}, /ist gesperrt/, { navigator: {} }],
  ]) {
    const { monitor, contexts, starts, panels } = quickFixture(globals);
    change(monitor);
    await monitor.quickStart();
    assert.equal(starts.length, 0);
    assert.equal(panels.length, 1);
    assert.match(panels[0], note);
    assert.match(panels[0], /<form>/);
    assert.ok(contexts[0].closed);
    assert.equal(monitor.starting, false);
  }
  // Safari and Firefox may not answer the permission question at all.
  const { monitor, starts } = quickFixture({ navigator: { mediaDevices: { getUserMedia() {} } } });
  await monitor.quickStart();
  assert.equal(starts.length, 1);
  // No connection: report it, do not start.
  const offline = quickFixture();
  offline.monitor.send = async () => { throw Error(); };
  await offline.monitor.quickStart();
  assert.equal(offline.starts.length, 0);
  assert.match(offline.panels[0], /nicht verfügbar/);
});

test('the dialog shows the settings of the last start again', async () => {
  const { monitor, panels, save, card, caBabyStart } = quickFixture();
  await monitor.menu();
  const [html] = panels;
  assert.doesNotMatch(html, /<form>\s*<p role="alert">/);
  for (const part of [
    /data-detect="dog" aria-pressed="true"/, /name="min_score_dog"[^>]* value="0.4"/, /value="high" selected/,
    /name="auto">/, /name="cry_prefilter"[^>]* value="33">/, /name="sensitivity"[^>]* value="45"/,
    /name="duration"[^>]* value="4"/, /name="cooldown"[^>]* value="90"/, /name="dark" checked/,
  ]) assert.match(html, part);
  // Damaged data falls back to the defaults and hides the tile.
  for (const broken of [
    null, {}, { ...lastStart, detect: ['constructor'] }, { ...lastStart, targets: 'a' }, { ...lastStart, sensitivity: 0 },
    { ...lastStart, detect: ['custom'], profiles: {} }, { ...lastStart, cry_prefilter: 'x' }, { ...lastStart, profiles: { dog: null } },
  ]) {
    save(broken);
    assert.equal(caBabyStart(card), null);
  }
  await monitor.menu();
  assert.match(panels[1], /name="auto" checked>[^]*name="cry_prefilter"[^>]* value="80" disabled>/);
  assert.match(panels[1], /name="duration"[^>]* value="2"/);
});

test('only a successful start from this device is remembered, separately for each account', async () => {
  for (const [token, ready, remembered] of [[undefined, true, true], [undefined, false, false], ['service', true, false]]) {
    const { monitor, start, values, card, caBabyStart, caBabyReceivers } = quickFixture({
      document: { createElement: () => ({ style: {}, setAttribute() {}, after() {} }) }, console: { info() {} },
    });
    values.clear();
    const track = { getSettings: () => ({}), stop() {} };
    const stream = { getTracks: () => [track], getAudioTracks: () => [track] };
    Object.assign(monitor, { capture: async () => stream, preview() {}, send: async action => action !== 'ready' || ready });
    monitor.panel = () => ({ querySelector: () => ({ after() {} }), classList: { toggle() {} }, close() {} });
    const updates = [];
    card._rt = { broadcastUi: method => updates.push(method) };
    const context = { ...sleepContext(), close() {} };
    await start.call(monitor, { ...lastStart, token }, context);
    assert.equal(Boolean(caBabyStart(card)), remembered);
    assert.deepEqual(updates, remembered ? ['_updateView'] : []);
    if (!remembered) continue;
    assert.equal(caBabyReceivers(caBabyStart(card)).size, 3);
    assert.equal(caBabyStart({ ...card, _hass: { user: { id: 'guest' } } }), null);
  }
});

test('removing a receiver while running also removes it from the quick start', async () => {
  const { monitor, card, caBabyStart } = quickFixture({ document: deviceRows });
  const rows = [];
  const list = { append: row => rows.push(row) };
  monitor.session = { token: 'live', panel: { querySelector: () => list } };
  monitor.send = async () => true;
  await monitor.event({ action: 'viewers', token: 'live', viewers: [{ station: 'b', sleeping: true }] });
  await rows[0].button.onclick();
  const saved = caBabyStart(card);
  assert.deepEqual([saved.targets, saved.profiles.dog.targets].map(ids => ids.join()), ['a', 'c']);
});

test('the start tile appears only with a remembered start and counts each receiver once', () => {
  const start = source.indexOf('  _babyStartTileHtml() {');
  const method = source.slice(start, source.indexOf('  _startTabHtml(localStations) {', start));
  const { caBabyStart, caBabyReceivers, card, save } = quickFixture();
  const tile = vm.runInNewContext(`({${method}})`, {
    caBabyStart, caBabyReceivers, caT: (text, ...args) => text.replace('{0}', args[0]),
  });
  Object.assign(tile, card);
  assert.match(tile._babyStartTileHtml(), /id="btnBabyphoneStart"[^]*Babyphone starten[^]*Wie zuletzt · 3 Empfänger/);
  save({ ...lastStart, detect: ['baby'], targets: ['a'] });
  assert.match(tile._babyStartTileHtml(), /· 1 Empfänger/);
  save({ ...lastStart, detect: ['baby'], targets: [] });
  assert.match(tile._babyStartTileHtml(), /ohne Empfänger/);
  save(null);
  assert.equal(tile._babyStartTileHtml(), '');
});

test('the start page follows running baby monitors and opens them with one tap', async () => {
  const { CaBabyphone } = load();
  let renders = 0;
  const monitor = new CaBabyphone({ _stationId: 'mum', _stations: [], _rt: { broadcastUi: () => { renders++; } } });
  const answers = [];
  monitor.send = () => new Promise(resolve => answers.push(resolve));
  const shown = () => [...monitor.live].map(([id, { token, offline }]) => `${id}:${token}${offline ? ':offline' : ''}`).join();
  const first = monitor.refreshLive();
  // A monitor starts while the older list is still on its way.
  await monitor.event({ action: 'online', source: 'dog', token: 'two' });
  answers[0]({ baby: 'one' });
  await new Promise(setImmediate);
  answers[1]({ baby: 'one', dog: 'two' });
  await first;
  assert.equal(shown(), 'baby:one,dog:two');
  await monitor.event({ action: 'offline', source: 'dog', token: 'two' });
  assert.equal(shown(), 'baby:one,dog:two:offline');
  const before = renders;
  await monitor.event({ action: 'online', source: 'baby', token: 'one' });
  await monitor.event({ action: 'stop', source: 'baby', token: 'old' });
  await monitor.event({ action: 'online', source: 'mum', token: 'own' });
  assert.equal(shown(), 'baby:one,dog:two:offline');
  assert.equal(renders, before);
  await monitor.event({ action: 'online', source: 'dog', token: 'two' });
  await monitor.event({ action: 'stop', source: 'baby', token: 'one' });
  assert.equal(shown(), 'dog:two');
  const opened = [];
  monitor.watch = (...args) => opened.push(args.join());
  await monitor.watchLive('dog');
  await monitor.watchLive('gone');
  assert.deepEqual(opened, ['dog:two'.replace(':', ',')]);
});

function talkSetup({ capture, replies = {}, localStorage } = {}) {
  const log = [];
  const button = { dataset: {}, querySelector: () => (button.label ??= {}), setPointerCapture() {} };
  const { CaBabyphone } = load({
    caT: (text, ...args) => args.reduce((out, arg, i) => out.replace(`{${i}}`, arg), text), caEscape: String,
    console: { info() {} }, setTimeout: () => 1, ...(localStorage && { localStorage }),
    navigator: { mediaDevices: { getUserMedia: capture ?? (async () => ({ getAudioTracks: () => [{ stop() { log.push('mic off'); } }] })) } },
    RTCPeerConnection: class {
      constructor() {
        this.iceGatheringState = 'complete';
        this.audio = { direction: 'recvonly', receiver: { track: { kind: 'audio' } },
          sender: { replaceTrack: async track => { log.push(track ? 'send' : 'silent'); } } };
      }
      getTransceivers() { return [this.audio]; }
      async getStats() { return new Map(); }
      setRemoteDescription() {}
      createAnswer() { return { sdp: 'answer' }; }
      setLocalDescription(desc) { this.localDescription = desc; }
      close() {}
    },
  });
  const monitor = new CaBabyphone({ _initialIceServers: [], _hass: { connection: new EventTarget() }, _stations: [] });
  const elements = Object.assign(viewerFields(), { '[data-talk]': button });
  for (const key of ['[data-talk-box]', '[data-talk-status]']) elements[key] = {};
  elements['[data-hearing]'] = { querySelector: () => ({ setAttribute() {} }) };
  monitor.panel = () => ({ querySelector: key => elements[key] ??= {}, close() {} });
  monitor.send = async (action, data) => {
    log.push(action);
    const reply = replies[action];
    return typeof reply === 'function' ? reply(data) : reply ?? true;
  };
  const connect = async (extra = {}) => {
    await monitor.watch('cam', 'live');
    Object.assign(monitor.only.media, { srcObject: {}, play: async () => { log.push('play'); } });
    await monitor.event({ action: 'offer', peer: 'cam', token: 'live', sdp: 'offer', ...extra });
    const pc = monitor.peers.get('cam');
    pc.iceConnectionState = 'connected';
    pc.oniceconnectionstatechange();
    log.length = 0;
    return pc;
  };
  const settle = () => new Promise(resolve => setImmediate(resolve));
  const press = async () => { button.onpointerdown({ button: 0, preventDefault() {} }); await settle(); };
  return { monitor, elements, button, log, connect, press, settle };
}

test('talking needs a sender that offers it, an older one keeps the plain connection', async () => {
  const { monitor, elements, connect, press, log } = talkSetup();
  const pc = await connect();
  assert.equal(pc.audio.direction, 'recvonly');
  assert.equal(elements['[data-talk-box]'].hidden, true);
  await press();
  assert.deepEqual(log, []);
  monitor.close();
  const newer = talkSetup();
  const both = await newer.connect({ talk: true });
  assert.equal(both.audio.direction, 'sendrecv');
  assert.equal(newer.elements['[data-talk-box]'].hidden, false);
});

test('an older Home Assistant part without the field still gets a viewer', async () => {
  const requests = [];
  const { monitor } = talkSetup({ replies: { watch: data => {
    requests.push('talk' in data);
    if (data.talk) throw Object.assign(Error(), { code: 'invalid_format' });
    return {};
  } } });
  await monitor.watch('cam', 'live');
  await monitor.connectViewer(monitor.only);
  assert.deepEqual(requests, [true, false]);
  assert.equal(monitor.only.remembered, true);
});

test('the sender offers a way back only to a viewer that asks for it', async () => {
  const seen = [];
  const { CaBabyphone } = load({ RTCPeerConnection: class {
    constructor() { this.iceGatheringState = 'complete'; }
    addTransceiver(track, init) { seen.push(track.kind + ' ' + init.direction); }
    createOffer() { return { sdp: 'offer' }; }
    setLocalDescription(desc) { this.localDescription = desc; }
    close() {}
  } });
  const monitor = new CaBabyphone({ _initialIceServers: [] });
  monitor.session = { token: 'live', stream: { getTracks: () => [{ kind: 'audio' }, { kind: 'video' }] } };
  monitor.send = async (action, data) => { seen.push(JSON.stringify(data)); return true; };
  await monitor.event({ action: 'watch', token: 'live', peer: 'old' });
  await monitor.event({ action: 'watch', token: 'live', peer: 'new', talk: true });
  assert.deepEqual(seen, [
    'audio sendonly', 'video sendonly', '{"peer":"old","token":"live","sdp":"offer"}',
    'audio sendrecv', 'video sendonly', '{"peer":"new","token":"live","sdp":"offer","talk":true}',
  ]);
});

test('hold to talk mutes the nursery, opens the microphone after the turn and frees it on release', async () => {
  const { monitor, button, connect, press, settle, log } = talkSetup();
  await connect({ talk: true });
  const { media } = monitor.only;
  await press();
  assert.deepEqual(log, ['talk', 'send']);
  assert.equal(media.muted, true);
  assert.equal(button.dataset.state, 'on');
  await monitor.only.sound.onclick(); // cannot undo the mute while talking
  assert.equal(media.muted, true);
  monitor.only.muted = false;
  log.length = 0;
  button.onpointerup();
  button.onlostpointercapture();
  await settle();
  assert.deepEqual(log, ['mic off', 'silent', 'talk_end', 'play']);
  assert.equal(media.muted, false);
});

test('the parent device remembers per room how loud its voice is there', async () => {
  const saved = new Map(), sent = [];
  const localStorage = { getItem: key => saved.get(key) ?? null, setItem: (key, value) => saved.set(key, String(value)) };
  const setup = () => talkSetup({ localStorage, replies: { talk: ({ volume }) => sent.push(volume) > 0 } });
  let t = setup();
  await t.connect({ talk: true });
  const slider = t.elements['[data-voice-level]'];
  await t.press();
  t.button.onpointerup();
  slider.value = '40';
  slider.oninput();
  assert.equal(t.elements['[data-voice-level] + output'].textContent, '40 %');
  await t.press();
  t = setup();
  await t.connect({ talk: true });
  assert.equal(t.elements['[data-voice-level]'].value, 40);
  saved.set([...saved.keys()].find(key => key.endsWith('voice_cam')), '3');
  t = setup();
  await t.connect({ talk: true });
  await t.press();
  assert.deepEqual(sent, [70, 40, 70]);
});

test('the room plays the voice at the chosen level, on iPhone and iPad through the audio context', async () => {
  const { CaBabyphone } = load({ caT: String, MediaStream: class {}, setTimeout: () => 1, clearTimeout() {} });
  const monitor = new CaBabyphone({ _stations: [] });
  const nodes = [];
  const node = () => { const n = { gain: {}, connect: to => { n.to = to; return to; }, disconnect() { n.off = true; } }; nodes.push(n); return n; };
  const hear = async ({ fixed = false, state = 'running', volume, broken = false }) => {
    nodes.length = 0;
    const audio = { play: async () => {}, pause() {}, muted: false };
    if (fixed) Object.defineProperty(audio, 'volume', { get: () => 1, set() {} });
    const context = { state, destination: 'speaker', createGain: node,
      createMediaStreamSource: () => { if (broken) throw Error(); return node(); } };
    monitor.session = { token: 'live', context, panel: { querySelector: key => key === '[data-voice]' ? audio : {} } };
    monitor.peers.set('mum', { voiceTrack: {} });
    await monitor.event({ action: 'talk', token: 'live', peer: 'mum', seconds: 60, quiet: 2, volume });
    const result = [audio.volume, audio.muted, nodes[1]?.gain.value];
    await monitor.event({ action: 'talk_end', token: 'live', quiet: 2 });
    assert.ok(nodes.every(n => n.off));
    return result;
  };
  assert.deepEqual(await hear({ volume: 40 }), [0.4, false, undefined]);
  assert.deepEqual(await hear({}), [0.7, false, undefined], 'an older card on the parent device');
  assert.deepEqual(await hear({ volume: 1 }), [0.1, false, undefined], 'never silent');
  assert.deepEqual(await hear({ fixed: true, volume: 40 }), [1, true, 0.4]);
  // Better too loud than not at all.
  assert.deepEqual(await hear({ fixed: true, volume: 40, state: 'suspended' }), [1, false, undefined]);
  assert.deepEqual(await hear({ fixed: true, volume: 40, broken: true }), [1, false, undefined]);
});

test('every way out frees the microphone, even while the browser is still asking', async () => {
  for (const way of ['release', 'close', 'lost', 'expired', 'busy', 'denied']) {
    let grant;
    const late = new Promise(resolve => { grant = resolve; });
    let open = 0;
    const track = { stop() { open--; } };
    const { monitor, button, connect, press, settle, log } = talkSetup({
      capture: way === 'denied' ? async () => { throw Error(); } : () => late,
      replies: { talk: way === 'busy' ? 'busy' : true },
    });
    await connect({ talk: true });
    const s = monitor.only;
    await press();
    if (way === 'release') button.onpointerup();
    if (way === 'close') monitor.close();
    if (way === 'lost') monitor.retry(s);
    if (way === 'expired') await monitor.event({ action: 'talk_end', source: 'cam', token: 'live', reason: 'expired' });
    open++;
    grant({ getAudioTracks: () => [track] });
    await settle();
    assert.equal(open, way === 'busy' || way === 'denied' ? 1 : 0, way);
    assert.equal(s.voice, null, way);
    assert.equal(s.media.muted, false, way);
    assert.ok(!log.includes('send'), way);
    if (way === 'expired') {
      assert.match(s.talkStatus.textContent, /neu drücken/);
      assert.ok(!log.includes('talk_end'));
    }
  }
});

test('detection rests only during a turn, forgets that sound and then hears crying again', async () => {
  let now = 1000;
  const timers = [];
  const { CaBabyphone, CaCryMonitor } = load({
    caT: String, performance: { now: () => now }, MediaStream: class {},
    setTimeout(fn, ms) { timers.push([fn, ms]); return timers.length; }, clearTimeout() {},
  });
  const monitor = new CaBabyphone({ _stations: [] });
  const ducks = [];
  const audio = { play: async () => {}, pause() {} }, text = {};
  const s = monitor.session = { token: 'live', saver: { music: { talk: on => ducks.push(on) } },
    panel: { querySelector: key => key === '[data-voice]' ? audio : text } };
  monitor.peers.set('mum', { voiceTrack: {} });
  const posted = [];
  const cry = new CaCryMonitor(s, { detect: ['baby'], sensitivity: 60, duration: 2, cooldown: 5, cry_sensitivity: 'medium', cry_prefilter: 60 }, () => {}, () => {});
  cry.worker = { postMessage: () => posted.push(now) };
  const loud = () => { cry.busy = false; cry.window(new Float32Array([0.5, -0.5])); };
  loud();
  assert.equal(posted.length, 1);
  await monitor.event({ action: 'talk', token: 'live', peer: 'mum', seconds: 60, quiet: 2 });
  assert.deepEqual([...ducks], [true]);
  for (now = 1500; now < 5000; now += 500) loud();
  assert.equal(posted.length, 1);
  await monitor.event({ action: 'talk_end', token: 'live', quiet: 2 });
  assert.deepEqual([...ducks], [true, false]);
  now = 6900; loud();
  assert.equal(posted.length, 1, 'two more seconds');
  assert.match(text.textContent, /kurz pausiert/);
  assert.equal(timers.at(-1)[1], 2000);
  timers.at(-1)[0]();
  assert.equal(text.textContent, '');
  now = 7100; loud();
  assert.equal(posted.length, 2);
  // Without any word from Home Assistant it still ends by itself.
  await monitor.event({ action: 'talk', token: 'live', peer: 'mum', seconds: 60, quiet: 2 });
  assert.equal(timers.at(-1)[1], 62000);
  now += 62001;
  timers.at(-1)[0]();
  loud();
  assert.equal(posted.length, 3);
  assert.equal(s.voiceOut, null);
});

test('a Music Assistant speaker is searched by name and keeps title, order and similar music', async () => {
  const saved = new Map(), requests = [], buttons = [], on = new Set(['shuffle', 'similar']);
  const fields = {
    '[name="source"]': { value: 'speaker' }, '[name="player"]': { value: 'media_player.nursery' },
    '[data-browse]': { focus() {} },
    '[data-media-list]': { set textContent(value) { buttons.length = 0; }, appendChild(b) { buttons.push(b); } },
  };
  const { CaBabyphone, CaSleepSpeaker } = load({
    caT: (text, ...args) => args.reduce((out, arg, i) => out.replace(`{${i}}`, arg), text), caEscape: String,
    document: { createElement: () => ({ setAttribute(key, value) { this[key] = value; } }) },
    localStorage: { getItem: key => saved.get(key), setItem: (key, value) => saved.set(key, value) },
    FormData: class {
      getAll(key) { return key === 'detect' ? ['baby'] : []; }
      get(key) { return fields['[name="' + key + '"]']?.value; }
      has(key) { return on.has(key); }
    },
  });
  let answer = [
    { uri: 'library://playlist/3', name: 'Lullabies', type: 'playlist' },
    { uri: 'library://radio/1', name: 'Sleep', type: 'radio' },
    { uri: 'spotify://track/1', name: 'Moon', type: 'track', artist: 'Band' },
  ];
  const card = { _stationId: 'test', _stations: [], _hass: {
    states: { 'media_player.nursery': { state: 'idle', attributes: {} }, 'media_player.tv': { attributes: {} } },
    entities: { 'media_player.nursery': { platform: 'music_assistant' }, 'media_player.tv': { platform: 'cast' } },
    async callWS(request) {
      if (request.type === 'chatassistant/dream_post') throw Error('older Home Assistant part');
      requests.push(structuredClone(request));
      return request.type.endsWith('search') ? answer : true;
    },
  } };
  const monitor = new CaBabyphone(card);
  monitor.send = async () => ({});
  monitor.start = () => {};
  monitor.panel = () => ({ querySelector: key => fields[key] ??= {}, querySelectorAll: () => [], close() {} });
  await monitor.menu();
  const hidden = key => fields[key].hidden;
  assert.deepEqual([hidden('[data-assistant]'), hidden('[data-manual]'), hidden('[data-shuffle]')], [false, true, false]);
  const query = fields['[data-query]'];
  query.value = ' sleep ';
  let prevented = false;
  query.onkeydown({ key: 'Enter', preventDefault() { prevented = true; } });
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(prevented, 'enter must not start the baby monitor');
  assert.deepEqual(requests, [{ type: 'chatassistant/babyphone_search', station_id: 'test', entity_id: 'media_player.nursery', query: 'sleep' }]);
  assert.deepEqual(buttons.map(b => b.textContent), ['Lullabies · Playlist', 'Sleep · Radio', 'Moon · Band · Titel']);
  buttons[1].onclick();
  assert.equal(hidden('[data-similar]'), true, 'a station is endless already');
  await fields['[data-search]'].onclick();
  buttons[0].onclick();
  assert.equal(hidden('[data-similar]'), false);
  assert.equal(fields['[data-chosen]'].textContent, 'Lullabies');
  fields.form.onsubmit({ preventDefault() {}, target: fields.form });
  const { night } = new CaBabyphone(card);
  assert.deepEqual([night.mediaId, night.mediaType, night.mediaTitle, night.similar], ['library://playlist/3', 'playlist', 'Lullabies', true]);

  const speaker = new CaSleepSpeaker({ card, token: 'live' }, night, () => {});
  await speaker.play();
  assert.deepEqual([requests.at(-1).shuffle, requests.at(-1).similar], [true, true]);
  answer = null; // no permission or not available
  await fields['[data-search]'].onclick();
  assert.match(fields['[data-media-status]'].textContent, /^Medien nicht verfügbar/);
  // Its media mean nothing to another kind of speaker.
  fields['[name="player"]'].value = 'media_player.tv';
  fields['[name="player"]'].onchange();
  assert.equal(fields['[name="mediaId"]'].value, '');
  assert.deepEqual([hidden('[data-assistant]'), hidden('[data-manual]'), hidden('[data-shuffle]')], [true, false, true]);
});

test('the sender shares only a valid choice of night light and sensors', () => {
  const { caNightSettings, caBabyRoom, caClimate } = load({ caT: String, caIsGerman: () => true });
  const plain = value => JSON.parse(JSON.stringify(value));
  assert.deepEqual(plain(caBabyRoom(caNightSettings({}))), {});
  assert.deepEqual(plain(caBabyRoom(caNightSettings({
    light: 'light.night', lightLevel: 500, temperature: 'sensor.t', temperatureMin: 16.5, temperatureMax: 999, humidity: 'sensor.h', humidityMin: 40,
  }))), {
    light: 'light.night', brightness: 10, fade: true, temperature: 'sensor.t', temperature_min: 16.5, humidity: 'sensor.h', humidity_min: 40,
  });
  // Limits without their sensor mean nothing.
  assert.deepEqual(plain(caBabyRoom(caNightSettings({ temperatureMin: 0, humidityMin: 40 }))), {});
  assert.deepEqual(plain(caClimate({ temperature: 0, unit: '°C', humidity: null, issues: ['cold', 'constructor'] })),
    { temperature: '0,0 °C', humidity: '– %', issue: 'Im Raum ist es zu kalt.' });
  assert.deepEqual(plain(caClimate(null)), { temperature: '', humidity: '', issue: '' });
});

test('the sender repeats a failed share, but reports a refused one', async () => {
  const timers = [], sent = [], note = {};
  const { CaBabyphone } = load({ caT: String, setTimeout: (run, delay) => timers.push([run, delay]), localStorage: { getItem: () => null } });
  const monitor = new CaBabyphone({ _stationId: 'cam' });
  const s = monitor.session = { token: 'live', panel: { querySelector: () => note } };
  let answer;
  monitor.send = async (action, data) => {
    sent.push([action, data.token]);
    if (answer instanceof Error) throw answer;
    return answer;
  };
  await monitor.shareRoom(s);
  assert.equal(sent.length, 0, 'nothing chosen');
  monitor.night.light = 'light.night';
  answer = Error();
  await monitor.shareRoom(s);
  assert.equal(note.textContent, undefined);
  assert.equal(timers.at(-1)[1], 2000);
  answer = true;
  await timers.at(-1)[0]();
  assert.deepEqual(sent, [['room', 'live'], ['room', 'live']]);
  assert.equal(note.textContent, undefined);
  answer = false;
  await monitor.shareRoom(s);
  assert.match(note.textContent, /nicht verfügbar/);
  note.textContent = '';
  answer = Object.assign(Error(), { code: 'invalid_format' });
  await monitor.shareRoom(s);
  assert.match(note.textContent, /nicht verfügbar/, 'older Home Assistant part');
  monitor.session = null;
  await monitor.shareRoom(s);
  assert.equal(sent.length, 4);
});

test('a resume that never settles after the own suspend goes on to a new context', async () => {
  const { monitor, session, context, contexts, calls, fields, pill, state, model, hear, pass, flush, fire } = await sendingMonitor();
  model();
  context.resume = () => { calls.push('resume'); return new Promise(() => {}); };
  pass(4, 1000);
  await flush();
  assert.deepEqual(calls, ['suspend', 'resume']);
  assert.equal(context.state, 'suspended');
  // Our own pause is no outside pause: no "paused" text, no resume button.
  assert.doesNotMatch(state(), /pausiert/i);
  assert.equal(fields['[data-resume]'].hidden, true);
  fire(3000);
  await flush();
  // The audio clock of the paused context stands: straight to a new context.
  pass(4, 1000);
  await flush();
  assert.deepEqual(calls, ['suspend', 'resume', 'module']);
  assert.equal(session.context, contexts[1]);
  assert.equal(context.state, 'closed');
  hear();
  assert.equal(pill(), 'Aktiv');
  monitor.close();
});

test('the warning comes 30 s after the last proof although the repair suspends the context', async () => {
  const { monitor, context, fields, pill, state, model, hear, pass, flush } = await sendingMonitor();
  model();
  hear();
  let resumed;
  context.resume = () => new Promise(done => { resumed = done; });
  // Windows stop. The proof ends after 10 s and the repair suspends at once.
  pass(11, 1000);
  await flush();
  assert.equal(context.state, 'suspended');
  assert.equal(pill(), 'Startet …');
  // The resume takes a few seconds. That must not restart the 30 s.
  pass(5, 1000);
  context.state = 'running';
  context.onstatechange();
  resumed();
  await flush();
  pass(26, 1000);
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /kein Ton vom Mikrofon/);
  assert.equal(fields['[data-restart]'].hidden, false);
  monitor.close();
});

test('a standing audio clock skips the suspend and starts with a new context', async () => {
  const { monitor, session, contexts, calls, model, pass, flush } = await sendingMonitor({}, { still: true });
  model();
  pass(4, 1000);
  await flush();
  assert.deepEqual(calls, ['module']);
  assert.equal(session.context, contexts[1]);
  monitor.close();
});

test('a repair that fails after the old worklet was removed goes on to the next stage', async () => {
  const { monitor, session, calls, fields, pill, state, model, pass, flush, breakNodes } = await sendingMonitor();
  model();
  breakNodes(Infinity);
  for (let i = 0; i < 4; i++) {
    pass(4, 1000);
    await flush();
  }
  assert.equal(session.cry.connected, false);
  // Rebuild, new context and new microphone were all tried.
  assert.deepEqual(calls, ['suspend', 'resume', 'module', 'microphone']);
  pass(20, 1000);
  assert.equal(pill(), 'Pausiert');
  assert.match(state(), /kein Ton vom Mikrofon/);
  assert.equal(fields['[data-restart]'].hidden, false);
  monitor.close();
});

test('music that starts while a new context gets ready keeps its context', async () => {
  const { monitor, session, context, contexts, calls, model, pass, flush } = await sendingMonitor();
  model();
  for (let i = 0; i < 2; i++) {
    pass(4, 1000);
    await flush();
  }
  // The new context waits for its worklet module, and music starts meanwhile.
  const next = contexts.length;
  session.saver.music = { active: false, close() {} };
  pass(4, 1000);
  assert.equal(contexts.length, next + 1);
  session.saver.music.active = true;
  await flush();
  assert.equal(session.context, context);
  assert.equal(contexts[next].state, 'closed');
  assert.equal(calls.includes('module'), true);
  monitor.close();
});

test('a remembered device keeps its name while it sleeps', () => {
  const { CaBabyphone } = load({
    caT: String, caEscape: String, document: { createElement: () => ({ querySelector: () => ({}) }) },
  });
  const card = { _stations: [{ station_id: 'phone', name: 'Handy' }] };
  const monitor = new CaBabyphone(card);
  assert.equal(monitor.name('phone'), 'Handy');
  card._stations = [];
  assert.equal(monitor.name('phone'), 'Handy');
  const rows = [];
  const list = { append: row => rows.push(row) };
  monitor.session = { token: 'live', panel: { querySelector: () => list } };
  void monitor.event({ action: 'viewers', token: 'live', viewers: [{ station: 'tablet', sleeping: true, name: 'Tablet' }] });
  assert.equal(monitor.name('tablet'), 'Tablet');
});

// Several rooms at once. Every room has its own fields, timers run by hand.
function roomsFixture({ sources = { a: 'ta', b: 'tb', c: 'tc', d: 'td', e: 'te' }, storage = new Map() } = {}) {
  const timers = new Map(), rings = [], commands = [], panels = [], handlers = {};
  const audioSession = { type: 'auto' }, mediaSession = { metadata: null, setActionHandler: (key, run) => { handlers[key] = run; } };
  let now = 100000;
  const document = new EventTarget(), window = new EventTarget();
  window.location = new URL('https://example.invalid/card');
  const mics = [];
  const ctx = load({
    window, document, URL, URLSearchParams, caEscape: String, caRingtonePref: String, console: { info() {} }, performance: { now: () => now },
    caT: (text, ...args) => args.reduce((out, arg, i) => out.replace(`{${i}}`, arg), text),
    history: { replaceState(_state, _title, url) { window.location = url; } },
    localStorage: { setItem: (k, v) => storage.set(k, v), getItem: k => storage.get(k) ?? null, removeItem: k => storage.delete(k) },
    setTimeout(fn, ms) { const id = {}; timers.set(id, { fn, ms }); return id; }, clearTimeout: id => { timers.delete(id); },
    MediaMetadata: class { constructor(data) { Object.assign(this, data); } },
    navigator: { audioSession, mediaSession, mediaDevices: { getUserMedia: async () => ({ getAudioTracks: () => [{ stop() { mics.push('off'); } }] }) } },
    RTCPeerConnection: class {
      constructor() {
        this.iceGatheringState = 'complete';
        this.audio = { receiver: { track: { kind: 'audio' } }, sender: { replaceTrack: async () => {} } };
      }
      getTransceivers() { return [this.audio]; }
      async getStats() { return new Map(); }
      setRemoteDescription() {}
      createAnswer() { return { sdp: 'answer' }; }
      setLocalDescription(desc) { this.localDescription = desc; }
      close() { this.closed = true; }
    },
  });
  document.createElement = () => viewerFields()['.baby-view'];
  const create = () => {
    const monitor = new ctx.CaBabyphone({
      _stationId: 'parent', _initialIceServers: [], _hass: { connection: new EventTarget(), user: { id: 'u' } },
      _stations: Object.keys(sources).map(id => ({ station_id: id, name: 'Room ' + id })),
      _audioSynth: { playRingChime: (...args) => rings.push(args[0]) },
    });
    monitor.panel = (html, onClose, options = {}) => {
      const fields = viewerFields();
      fields['.baby-view'].querySelector('[data-hearing]').querySelector = () => ({ setAttribute() {} });
      const d = { html, options, open: true, querySelector: key => fields[key] ??= {}, querySelectorAll: () => [], close() { if (this.open) { this.open = false; onClose(); } } };
      panels.push(d);
      return d;
    };
    monitor.send = async (action, data) => {
      commands.push([action, data?.source ?? data?.view ?? data?.link]);
      if (action === 'list') return data?.view === 'late' ? {} : { ...sources };
      if (action === 'talk') return true;
      return sources[data.source] === data.token ? { phones: [] } : false;
    };
    return monitor;
  };
  const settle = () => new Promise(resolve => setImmediate(resolve));
  const connect = async (monitor, source) => {
    const s = monitor.views.get(source);
    s.hearing ??= {};
    s.hearing.querySelector = () => ({ setAttribute() {} });
    s.talkButton.querySelector = () => ({});
    s.talkButton.dataset ??= {};
    s.plays = 0;
    Object.assign(s.media, { srcObject: {}, play: async () => { s.plays++; } });
    await monitor.event({ action: 'offer', peer: source, token: s.token, sdp: 'offer', talk: true });
    const pc = monitor.peers.get(source);
    pc.iceConnectionState = 'connected';
    pc.oniceconnectionstatechange();
    await monitor.play(s);
    return s;
  };
  const fire = (s, ms) => {
    const timer = timers.get(s.warningTimer);
    assert.equal(timer?.ms, ms);
    timers.delete(s.warningTimer);
    timer.fn();
  };
  const head = monitor => ['.doorbell-title', '.doorbell-clock', '[data-close-text]']
    .map(key => monitor.shared.panel.querySelector(key).textContent);
  return { create, connect, fire, head, settle, timers, rings, commands, panels, storage, sources, audioSession, mediaSession, handlers, document, window, mics, pass: ms => { now += ms; } };
}

test('two rooms share one window, count their connections and look like one again afterwards', async () => {
  const { create, connect, head, panels, commands } = roomsFixture();
  const monitor = create();
  await monitor.watch('a', 'ta');
  await connect(monitor, 'a');
  assert.deepEqual(head(monitor), ['Room a', 'Verbunden', 'Schließen']);
  const rooms = monitor.shared.panel.querySelector('[data-rooms]');
  assert.ok(!('multi' in rooms.dataset));
  await monitor.watch('b', 'tb');
  assert.equal(panels.length, 1);
  assert.ok('multi' in rooms.dataset);
  assert.deepEqual(head(monitor), ['Babyphones', '1 von 2 verbunden', 'Alle beenden']);
  const b = await connect(monitor, 'b');
  assert.equal(head(monitor)[1], '2 von 2 verbunden');
  b.panel.querySelector('[data-leave]').onclick();
  assert.ok(b.panel.removed);
  assert.deepEqual(commands.filter(([action]) => action === 'leave'), [['leave', 'b']]);
  assert.deepEqual(head(monitor), ['Room a', 'Verbunden', 'Schließen']);
  assert.ok(!('multi' in rooms.dataset));
  assert.ok(monitor.views.get('a').connected && !monitor.peers.get('a').closed);
  monitor.shared.panel.close();
  assert.equal(monitor.busy, false);
  assert.deepEqual(commands.at(-1), ['leave', 'a']);
});

test('an outage warns for its room alone, whatever happens to the others', async () => {
  const { create, connect, fire, head, rings } = roomsFixture();
  for (const other of ['mute', 'mute itself', 'close', 'stop', 'talk', 'recover', 'acknowledge']) {
    rings.length = 0;
    const monitor = create();
    for (const [source, token] of [['a', 'ta'], ['b', 'tb'], ['c', 'tc']]) {
      await monitor.watch(source, token);
      await connect(monitor, source);
    }
    const [a, b, c] = ['a', 'b', 'c'].map(key => monitor.views.get(key));
    if (other === 'mute itself') a.sound.onclick();
    await monitor.event({ action: 'offline', source: 'a', token: 'ta' });
    if (other === 'acknowledge' || other === 'recover') await monitor.event({ action: 'offline', source: 'b', token: 'tb' });
    const deadline = a.warningTimer;
    if (other === 'mute') { b.sound.onclick(); c.sound.onclick(); }
    if (other === 'close') { monitor.closeView(b); monitor.closeView(c); }
    if (other === 'stop') for (const token of ['tb', 'tc']) await monitor.event({ action: 'stop', token });
    if (other === 'talk') { await monitor.startTalk(b); monitor.stopTalk(b); }
    if (other === 'recover') { b.connected = true; monitor.clearWarning(b); }
    if (other === 'acknowledge') { fire(b, 20000); b.ack.onclick(); rings.length = 0; monitor.rung = null; }
    assert.equal(a.warningTimer, deadline, other);
    fire(a, 20000);
    assert.equal(a.warning.hidden, false, other);
    assert.deepEqual(rings, ['classic'], other);
    fire(a, 10000);
    assert.equal(rings.length, 2, other);
    if (monitor.views.has('c')) assert.ok(c.connected && c.warning.hidden !== false, other);
    assert.match(head(monitor)[1], monitor.views.size > 1 ? /^[0-2] von 3 verbunden$/ : /Sender getrennt|Verbinde/, other);
    a.ack.onclick();
    assert.ok(a.ack.hidden, other);
    monitor.close();
  }
});

test('two outages keep both warnings but do not sound on top of each other', async () => {
  const { create, connect, fire, rings, pass } = roomsFixture();
  const monitor = create();
  for (const source of ['a', 'b']) {
    await monitor.watch(source, 't' + source);
    await connect(monitor, source);
  }
  const [a, b] = monitor.views.values();
  monitor.disconnect();
  fire(a, 20000);
  pass(100);
  fire(b, 20000);
  assert.ok(!a.warning.hidden && !b.warning.hidden);
  assert.equal(rings.length, 1);
  a.ack.onclick();
  pass(9900);
  fire(b, 10000);
  assert.equal(rings.length, 2); // b goes on alone
  assert.equal(b.warning.hidden, false);
  // A room whose sender gave up stays until its warning is acknowledged.
  await monitor.event({ action: 'stop', source: 'b', token: 'tb', failed: true });
  await monitor.event({ action: 'stop', source: 'a', token: 'ta' });
  assert.deepEqual([...monitor.views.keys()], ['b']);
  assert.equal(monitor.shared.panel.querySelector('[data-note]').textContent, 'Room a wurde beendet.');
  pass(10000);
  fire(b, 10000);
  assert.equal(rings.length, 3);
  b.ack.onclick();
  assert.equal(monitor.busy, false);
});

test('an alarm from another room offers to join and never disconnects', async () => {
  const { create, connect, panels } = roomsFixture();
  const monitor = create();
  for (const source of ['a', 'b']) {
    await monitor.watch(source, 't' + source);
    await connect(monitor, source);
  }
  const peers = [...monitor.peers.values()];
  const alarm = source => monitor.event({ action: 'alert', source, token: 't' + source, trigger: 'yamnet', live: true });
  await alarm('b');
  assert.doesNotMatch(panels.at(-1).html, /data-watch/);
  const b = monitor.views.get('b');
  assert.ok('alarm' in b.panel.dataset && b.panel.style.order < 0);
  assert.match(b.alarm.textContent, /^Weinen erkannt \(YAMNet\) · /);
  await alarm('c');
  assert.match(panels.at(-1).html, /data-watch[^]*Dazunehmen/);
  panels.at(-1).querySelector('[data-watch]').onclick();
  assert.deepEqual([...monitor.views.keys()], ['a', 'b', 'c']);
  assert.deepEqual([...monitor.peers.values()].slice(0, 2), peers);
  assert.ok(peers.every(pc => !pc.closed));
  assert.equal(monitor.alerts.size, 1); // the alarm of b is still there to read
  await monitor.watch('d', 'td');
  await alarm('e');
  assert.doesNotMatch(panels.at(-1).html, /data-watch/);
  assert.match(panels.at(-1).html, /Mehr als vier Räume/);
  await monitor.watch('e', 'te');
  assert.equal(monitor.views.size, 4);
  assert.match(panels.at(-1).html, /Mehr als vier Räume/);
  b.panel.querySelector('[data-row-open]').onclick({ currentTarget: { setAttribute() {} } });
  assert.ok(!('alarm' in b.panel.dataset));
  monitor.destroy();
});

test('talking silences every room and brings back what each one had before', async () => {
  const { create, connect, audioSession, mics } = roomsFixture();
  const monitor = create();
  for (const source of ['a', 'b', 'c']) {
    await monitor.watch(source, 't' + source);
    await connect(monitor, source);
  }
  const [a, b, c] = monitor.views.values();
  const muted = () => [a, b, c].map(s => !!s.media.muted);
  b.sound.onclick();
  assert.deepEqual(muted(), [false, true, false]);
  assert.equal(audioSession.type, 'playback'); // others are still heard
  await monitor.startTalk(a);
  assert.deepEqual(muted(), [true, true, true]);
  assert.equal(audioSession.type, 'auto');
  await monitor.startTalk(c); // one at a time
  assert.equal(c.voice, undefined);
  await monitor.play(c); // a room that reconnects does not take the microphone away
  assert.equal(audioSession.type, 'auto');
  const plays = c.plays;
  monitor.stopTalk(a);
  assert.deepEqual(muted(), [false, true, false]);
  assert.ok(c.plays > plays);
  assert.equal(audioSession.type, 'playback');
  assert.deepEqual(mics, ['off']);
  // The room being talked to goes away: the others are heard again.
  await monitor.startTalk(a);
  assert.deepEqual(muted(), [true, true, true]);
  monitor.closeView(a);
  assert.deepEqual([b, c].map(s => s.media.muted), [true, false]);
  assert.deepEqual(mics, ['off', 'off']);
  c.sound.onclick();
  assert.equal(audioSession.type, 'auto');
  monitor.close();
});

test('the lock screen names the rooms that can be heard and its key starts them all', async () => {
  const { create, connect, mediaSession, handlers, settle } = roomsFixture();
  const monitor = create();
  for (const source of ['a', 'b']) {
    await monitor.watch(source, 't' + source);
    await connect(monitor, source);
  }
  const [a, b] = monitor.views.values();
  assert.equal(mediaSession.metadata.title, 'Room a, Room b');
  a.plays = b.plays = 0;
  handlers.pause();
  await settle();
  assert.deepEqual([a.plays, b.plays], [1, 1]);
  a.sound.onclick();
  assert.equal(mediaSession.metadata.title, 'Room b');
  handlers.play();
  await settle();
  assert.deepEqual([a.plays, b.plays], [1, 2]);
  monitor.closeView(b);
  assert.equal(mediaSession.metadata.title, 'Room a');
  monitor.close();
  assert.equal(mediaSession.metadata, null);
  assert.equal(handlers.pause, null);
});

test('all rooms come back after a reload, a missing one does not hold up the rest', async () => {
  const fixture = roomsFixture();
  const { create, storage, commands, sources, window } = fixture;
  const [key] = [create().viewerKey];
  const first = create();
  await first.watch('a', 'ta');
  assert.deepEqual(JSON.parse(storage.get(key)), { source: 'a', token: 'ta' }); // still readable by older versions
  await first.watch('b', 'tb');
  await first.watch('c', 'tc');
  const saved = ['a', 'b', 'c'].map(source => ({ source, token: 't' + source }));
  assert.deepEqual(JSON.parse(storage.get(key)), { ...saved[0], others: saved.slice(1) });
  window.dispatchEvent(new Event('pagehide'));
  assert.equal(first.busy, false);
  assert.deepEqual(JSON.parse(storage.get(key)), { ...saved[0], others: saved.slice(1) });
  first.destroy();
  delete sources.b;
  commands.length = 0;
  const next = create();
  await next.reconnect();
  assert.deepEqual(commands.filter(([action]) => action === 'resume').map(([, source]) => source), ['a', 'b', 'c']);
  assert.deepEqual([...next.views.keys()], ['a', 'c']);
  assert.deepEqual(JSON.parse(storage.get(key)), { ...saved[0], others: [saved[2]] });
  next.close();
  assert.equal(storage.has(key), false);
  next.destroy();
  // Old format, broken entries and more rooms than allowed
  for (const [value, expected] of [
    [saved[0], ['a']], [saved, ['a', 'b', 'c']], [{ ...saved[0], others: 1 }, ['a']],
    [[saved[0], null, { source: 'parent', token: 'x' }, { source: 'b' }, saved[0], saved[2]], ['a', 'c']],
    ['abcde'.split('').map(source => ({ source, token: 't' })), ['a', 'b', 'c', 'd']], [null, []], [7, []],
  ]) {
    storage.set(key, JSON.stringify(value));
    const monitor = create();
    assert.deepEqual([...monitor.viewers.map(v => v.source)], expected);
    monitor.destroy();
  }
});

test('a push link and a late invitation add a room, a repeated one changes nothing', async () => {
  const { create, connect, window, settle, commands, document } = roomsFixture();
  const monitor = create();
  await monitor.watch('a', 'ta');
  const a = await connect(monitor, 'a');
  const send = monitor.send;
  monitor.send = async (action, data) => data?.link ? { b: 'tb' } : data?.view === 'late' ? { d: 'td' } : send(action, data);
  window.location.searchParams.set('ca_babyphone', 'a'.repeat(32));
  window.dispatchEvent(new Event('location-changed'));
  await settle();
  assert.deepEqual([...monitor.views.keys()], ['a', 'b']);
  assert.equal(monitor.views.get('a'), a);
  await monitor.event({ action: 'invite', source: 'c', token: 'tc' });
  await monitor.event({ action: 'invite', source: 'c', token: 'tc' });
  assert.deepEqual([...monitor.views.keys()], ['a', 'b', 'c']);
  assert.equal(commands.filter(([action, source]) => action === 'watch' && source === 'c').length, 1);
  // Invited while the screen was off: joins as soon as it is back.
  document.hidden = true;
  await monitor.event({ action: 'invite', source: 'd', token: 'td' });
  assert.equal(monitor.views.size, 3);
  document.hidden = false;
  document.dispatchEvent(new Event('visibilitychange'));
  await settle();
  await settle();
  assert.deepEqual([...monitor.views.keys()], ['a', 'b', 'c', 'd']);
  monitor.destroy();
});

test('a room can be added while another one is watched', async () => {
  const { create, sources, panels, connect } = roomsFixture({ sources: { a: 'ta' } });
  const monitor = create();
  await monitor.watch('a', 'ta');
  await connect(monitor, 'a');
  const add = monitor.shared.panel.querySelector('[data-add]');
  const tell = (action, source) => monitor.event({ action, source, token: 't' + source });
  await monitor.refreshLive();
  assert.ok(add.hidden);
  Object.assign(sources, { b: 'tb', c: 'tc', d: 'td' });
  await tell('online', 'b');
  assert.equal(add.hidden, false);
  await tell('offline', 'b');
  assert.ok(add.hidden);
  await tell('online', 'b');
  await add.onclick();
  assert.deepEqual([...monitor.views.keys()], ['a', 'b']);
  assert.ok(add.hidden);
  await tell('online', 'c');
  await tell('online', 'd');
  await add.onclick();
  assert.equal(monitor.views.size, 2);
  assert.match(panels.at(-1).html, /data-pick="0">c<[^]*data-pick="1">d</);
  await monitor.watch('c', 'tc');
  await monitor.watchLive('d'); // the tile on the start page
  assert.equal(monitor.views.size, 4);
  assert.ok(add.hidden);
  // While watching, this device starts neither its own monitor nor the menu.
  const count = panels.length;
  await monitor.menu();
  await monitor.start({});
  assert.equal(panels.length, count);
  assert.equal(monitor.session, null);
  monitor.destroy();
});

test('a short gap never makes the sender hang up on its listener', () => {
  const { CaBabyphone } = load({ console: { info() {} } });
  const monitor = new CaBabyphone({ _hass: {}, _stations: [] });
  let closed = 0;
  const pc = { iceConnectionState: 'disconnected', connectionState: 'disconnected', close() { closed++; } };
  monitor.peers.set('phone', pc);
  monitor.observePeer({ token: 'live' }, 'phone', pc);
  pc.oniceconnectionstatechange();
  pc.onconnectionstatechange();
  assert.equal(closed, 0);
  assert.equal(monitor.peers.get('phone'), pc);
  pc.connectionState = 'failed';
  pc.onconnectionstatechange();
  assert.equal(closed, 1);
  assert.equal(monitor.peers.size, 0);
});

test('coming back to the app keeps a running connection and only renews a lost one', async () => {
  const { commands, create, document } = viewerFixture();
  const monitor = create();
  await monitor.watch('cam', 'live');
  const s = monitor.only;
  let played = 0;
  monitor.play = async () => { played++; };
  const back = () => {
    document.hidden = true;
    document.dispatchEvent(new Event('visibilitychange'));
    document.hidden = false;
    document.dispatchEvent(new Event('visibilitychange'));
  };
  const pc = { connectionState: 'connected', close() {} };
  monitor.peers.set('cam', pc);
  s.connected = true;
  s.media.paused = false;
  commands.length = 0;
  back();
  assert.deepEqual(commands, []);
  assert.equal(monitor.peers.get('cam'), pc);
  assert.equal(played, 0);
  s.media.paused = true; // the phone stopped the sound in the background
  back();
  assert.deepEqual(commands, []);
  assert.equal(played, 1);
  pc.connectionState = 'disconnected';
  back();
  assert.deepEqual(commands.map(c => c.action), ['resume']);
  monitor.destroy();
});

test('closing rooms offline retries each leave once, except for a room reopened meanwhile', async () => {
  const { create, commands, settle } = roomsFixture();
  const monitor = create();
  for (const id of ['a', 'b', 'c']) await monitor.watch(id, 't' + id);
  const send = monitor.send;
  monitor.send = async () => { throw Error('offline'); };
  monitor.close();
  await settle();
  monitor.send = send;
  await monitor.watch('b', 'tb');
  await monitor.reconnect();
  await monitor.reconnect();
  assert.deepEqual(commands.filter(([action]) => action === 'leave'), [['leave', 'a'], ['leave', 'c']]);
  assert.deepEqual([...monitor.views.keys()], ['b']);
  monitor.destroy();
});

test('expired and fifth-room push links preserve every room across a cold start', async () => {
  for (const linked of [{}, { e: 'te' }]) {
    const { create, commands, window, storage, panels } = roomsFixture();
    const first = create();
    const ids = ['a', 'b', 'c', 'd'];
    for (const id of ids) await first.watch(id, 't' + id);
    first.destroy();
    window.location.searchParams.set('ca_babyphone', 'b'.repeat(32));
    const monitor = create();
    const send = monitor.send;
    monitor.send = (action, data) => data?.link ? linked : send(action, data);
    await monitor.reconnect();
    assert.equal(window.location.search, '');
    assert.deepEqual([...monitor.views.keys()], ids);
    const saved = JSON.parse(storage.get(monitor.viewerKey));
    assert.deepEqual([saved, ...saved.others].map(v => v.source), ids);
    assert.deepEqual(commands.filter(([op]) => op === 'resume').map(([, id]) => id), ids);
    if (linked.e) assert.match(panels.at(-1).html, /Mehr als vier Räume/);
    monitor.destroy();
  }
});

test('registration adds only late grants and keeps live video and a healing peer intact', async () => {
  const { create, connect, commands } = roomsFixture();
  const monitor = create();
  for (const id of ['a', 'b']) {
    await monitor.watch(id, 't' + id);
    await connect(monitor, id);
  }
  const a = monitor.views.get('a'), b = monitor.views.get('b');
  const first = monitor.peers.get('a'), second = monitor.peers.get('b');
  a.picture.checked = true;
  first.connectionState = 'connected';
  second.connectionState = 'disconnected';
  second.onconnectionstatechange();
  const deadline = b.warningTimer;
  const send = monitor.send;
  monitor.send = (action, data) => data?.view === 'late' ? { c: 'tc' } : send(action, data);
  commands.length = 0;
  await monitor.reconnect();
  assert.deepEqual(commands, [['watch', 'c']]);
  assert.equal(monitor.peers.get('a'), first);
  assert.equal(a.picture.checked, true);
  assert.equal(monitor.peers.get('b'), second);
  assert.equal(b.warningTimer, deadline);
  second.connectionState = 'connected';
  second.onconnectionstatechange();
  assert.ok(b.connected && !b.warnPending);
  monitor.destroy();
});

test('ending all rooms cancels an outstanding push link even across registration', async () => {
  const { create, connect, window, storage, commands } = roomsFixture();
  const monitor = create();
  for (const id of ['a', 'b']) {
    await monitor.watch(id, 't' + id);
    await connect(monitor, id);
    monitor.peers.get(id).connectionState = 'connected';
  }
  window.location.searchParams.set('ca_babyphone', 'a'.repeat(32));
  const send = monitor.send;
  let reply;
  monitor.send = (action, data) => data?.link ? new Promise(resolve => { reply = resolve; }) : send(action, data);
  const pending = monitor.resumeViewer();
  commands.length = 0;
  monitor.shared.panel.close();
  reply({ b: 'tb' });
  await pending;
  monitor.send = send;
  await monitor.reconnect();
  assert.equal(window.location.search, '');
  assert.equal(monitor.views.size, 0);
  assert.equal(storage.has(monitor.viewerKey), false);
  assert.deepEqual(commands, [['leave', 'a'], ['leave', 'b'], ['list', 'late']]);
  monitor.destroy();
});

test('a failed push lookup leaves saved rooms running with their own deadlines and retries the link', async () => {
  const { create, window, storage, commands, timers } = roomsFixture();
  const monitor = create();
  const saved = ['a', 'b'].map(source => ({ source, token: 't' + source }));
  storage.set(monitor.viewerKey, JSON.stringify(saved));
  monitor.destroy();
  window.location.searchParams.set('ca_babyphone', 'b'.repeat(32));
  const next = create();
  const send = next.send;
  next.send = async (action, data) => {
    if (data?.link) throw Error('offline');
    return send(action, data);
  };
  await next.reconnect();
  assert.deepEqual(commands, [['resume', 'a'], ['resume', 'b']]);
  for (const s of next.views.values()) assert.equal(timers.get(s.warningTimer)?.ms, 20000);
  assert.ok(next.link());
  next.send = (action, data) => data?.link ? { c: 'tc' } : send(action, data);
  await next.reconnect();
  assert.deepEqual([...next.views.keys()], ['a', 'b', 'c']);
  assert.equal(next.link(), null);
  next.destroy();
});

for (const during of [false, true]) {
  test(`a push link opened ${during ? 'during' : 'before'} recovery takes an expired room’s place`, async () => {
    const { create, window, storage, commands, panels, settle } = roomsFixture();
    const first = create();
    for (const id of ['a', 'b', 'c', 'd']) await first.watch(id, 't' + id);
    first.destroy();
    panels.length = 0;
    const link = () => window.location.searchParams.set('ca_babyphone', 'c'.repeat(32));
    if (!during) link();
    const monitor = create();
    const send = monitor.send;
    let expire;
    monitor.send = (action, data) => {
      if (data?.link) return { e: 'te' };
      if (action === 'resume' && data.source === 'b') return new Promise(resolve => { expire = resolve; });
      return send(action, data);
    };
    const pending = monitor.reconnect();
    await settle();
    assert.deepEqual([...monitor.views.keys()], ['a', 'b', 'c', 'd']);
    if (during) link();
    const opening = during ? monitor.resumeViewer() : pending;
    await settle();
    expire(false);
    await Promise.all([pending, opening]);
    assert.equal(window.location.search, '');
    assert.deepEqual([...monitor.views.keys()], ['a', 'c', 'd', 'e']);
    const saved = JSON.parse(storage.get(monitor.viewerKey));
    assert.deepEqual([saved, ...saved.others].map(v => v.source), ['a', 'c', 'd', 'e']);
    assert.equal(commands.filter(([op, id]) => op === 'resume' && id === 'e').length, 1);
    assert.equal(panels.length, 1);
    monitor.destroy();
  });
}

test('healthy rooms follow a replacement HA connection without restarting their peers', async () => {
  const { create, connect, timers, commands } = roomsFixture();
  const monitor = create();
  for (const id of ['a', 'b']) {
    await monitor.watch(id, 't' + id);
    await connect(monitor, id);
    monitor.peers.get(id).connectionState = 'connected';
  }
  const old = monitor.card._hass.connection;
  const current = monitor.card._hass.connection = new EventTarget();
  commands.length = 0;
  await monitor.reconnect();
  assert.deepEqual(commands, [['list', 'late']]);
  old.dispatchEvent(new Event('disconnected'));
  assert.ok([...monitor.views.values()].every(s => s.connected));
  current.dispatchEvent(new Event('disconnected'));
  assert.equal(monitor.views.size, 2);
  for (const s of monitor.views.values()) {
    assert.equal(s.connected, false);
    assert.equal(timers.get(s.warningTimer)?.ms, 20000);
  }
  monitor.destroy();
});

test('only a current sender token can replace a connected room', async () => {
  const { create, connect, sources, commands } = roomsFixture();
  const monitor = create();
  await monitor.watch('b', 'tb');
  const b = await connect(monitor, 'b');
  const peer = monitor.peers.get('b');
  commands.length = 0;
  await monitor.watch('b', 'old');
  assert.equal(monitor.views.get('b'), b);
  assert.ok(b.connected && !peer.closed);
  assert.ok(!commands.some(([op]) => op === 'watch'));
  sources.b = 'new';
  await monitor.watch('b', 'new');
  assert.equal(monitor.views.get('b').token, 'new');
  assert.ok(peer.closed);
  monitor.destroy();
});

test('closing one room during a push lookup cancels only a link for that room', async () => {
  for (const id of ['b', 'c']) {
    const { create, window, commands } = roomsFixture();
    const monitor = create();
    await monitor.watch('a', 'ta');
    await monitor.watch('b', 'tb');
    window.location.searchParams.set('ca_babyphone', 'a'.repeat(32));
    const send = monitor.send;
    let reply;
    monitor.send = (action, data) => data?.link ? new Promise(resolve => { reply = resolve; }) : send(action, data);
    const pending = monitor.resumeViewer();
    monitor.closeView(monitor.views.get('b'));
    reply({ [id]: 't' + id });
    await pending;
    assert.equal(window.location.search, '');
    assert.deepEqual([...monitor.views.keys()], id === 'b' ? ['a'] : ['a', 'c']);
    assert.ok(!commands.some(([op, source]) => op === 'resume' && source === 'b'));
    monitor.destroy();
  }
});
