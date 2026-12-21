'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const code = source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));

function load(globals = {}) {
  const ctx = { clearInterval, clearTimeout, setTimeout, CA_VERSION: "test", window: new EventTarget(), crypto: globalThis.crypto, ...globals };
  vm.runInNewContext(code + '\nObject.assign(this, { CaNoiseDetector, CaBabyphone, CaCryDetector, CaCryMonitor });', ctx);
  return ctx;
}

const options = { sensitivity: 60, duration: 1, cooldown: 5 };

test('noise requires continuous RMS above threshold and observes the cooldown', () => {
  const { CaNoiseDetector } = load();
  const noise = new CaNoiseDetector(options);
  const loud = [0.02, -0.02];
  for (const t of [0, 500, 1400, 1900]) assert.equal(noise.sample(loud, t), false);
  assert.equal(noise.sample([0, 0], 2000), false);
  for (let t = 2100; t <= 8100; t += 100) {
    assert.equal(noise.sample(loud, t), t === 3100 || t === 8100);
  }
  const low = new CaNoiseDetector({ ...options, sensitivity: 10 });
  for (const t of [0, 500, 1000]) assert.equal(low.sample(loud, t), false);
});

test('a late permission grant after stop releases camera and mic without going live', async () => {
  let resolveMedia;
  const media = new Promise(resolve => { resolveMedia = resolve; });
  let stopped = 0;
  let closed = 0;
  const { CaBabyphone } = load({
    navigator: { mediaDevices: { getUserMedia: () => media } },
    AudioContext: class { close() { closed++; } },
    caT: String,
  });
  const commands = [];
  const monitor = new CaBabyphone({ _hass: { connection: new EventTarget() } });
  monitor.panel = () => ({ querySelector: () => ({}), classList: { toggle() {} }, close() {} });
  monitor.send = async action => { commands.push(action); return true; };
  const pending = monitor.start({ ...options, token: 'test' });
  monitor.close();
  resolveMedia({ getTracks: () => ['audio', 'video'].map(() => ({ stop() { stopped++; } })) });
  await pending;
  assert.equal(stopped, 2);
  assert.equal(closed, 1);
  assert.deepEqual(commands, ['stop']);
});

test('two viewers get separate local send-only connections and leaving closes only one', async () => {
  const closed = [];
  const directions = [];
  const { CaBabyphone } = load({
    RTCPeerConnection: class {
      constructor(config) {
        assert.equal(config.iceServers.length, 0);
        this.iceGatheringState = 'complete';
      }
      addTransceiver(track, init) { directions.push([track, init.direction]); }
      createOffer() { return { sdp: 'local' }; }
      setLocalDescription(desc) { this.localDescription = desc; }
      close() { closed.push(this); }
    },
  });
  const monitor = new CaBabyphone({});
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
});

test('YAMNet requires consecutive scores, resets after pauses and limits repeat alerts', () => {
  const { CaCryDetector } = load();
  const cry = new CaCryDetector(options);
  assert.equal(cry.classify(0.9, 0), null);
  assert.equal(cry.classify(0.29, 1000), null);
  assert.equal(cry.classify(0.85, 2000), null);
  assert.equal(cry.classify(0.3, 5000), null);
  const event = cry.classify(0.5, 6000);
  assert.equal(event.trigger, 'yamnet');
  assert.equal(event.score, 0.3);
  assert.equal(event.seconds, 2);
  for (let t = 7000; t < 11000; t += 1000) assert.equal(cry.classify(0.9, t), null);
  assert.equal(cry.classify(0.9, 11000).trigger, 'yamnet');
  const longer = new CaCryDetector({ ...options, duration: 3 });
  assert.equal(longer.classify(1, 0), null);
  assert.equal(longer.classify(1, 1000), null);
  assert.equal(longer.classify(1, 2000).seconds, 3);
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
  for (const sample of [0.1, 0, 0.1, 0.1]) {
    time += 1000;
    monitor.pcm.port.onmessage({ data: Float32Array.of(sample) });
    if (sample) worker.onmessage({ data: { score: 0.8 } });
  }
  assert.equal(sent.length, 3);
  assert.equal(events.length, 1);
  assert.deepEqual(Object.keys(events[0]), ['trigger', 'score', 'seconds']);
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

test('the classifier uses only the bundled, versioned cry model and its two classes', async () => {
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
        assert.deepEqual([...opts.categoryAllowlist], ['Baby cry, infant cry', 'Crying, sobbing']);
        return { classify(samples, rate) {
          assert.equal(samples.length, 46800);
          assert.equal(rate, 48000);
          return [{ classifications: [{ categories: [{ score: 0.3 }, { score: 0.7 }] }] }];
        } };
      } } };
    },
  };
  await vm.runInNewContext(script.replace('await import(', 'await loadModule('), ctx);
  assert.equal(messages[0].ready, true);
  ctx.self.onmessage({ data: new Float32Array(48000) });
  assert.equal(messages[1].score, 0.7);
});

test('the PCM worklet preserves partial audio blocks across one-second boundaries', () => {
  const script = fs.readFileSync(path.join(__dirname,
    '../custom_components/chatassistant/cards/babyphone/pcm.js'), 'utf8');
  const chunks = [];
  let processor;
  vm.runInNewContext(script, {
    sampleRate: 5,
    AudioWorkletProcessor: class {
      constructor() { this.port = { postMessage: buffer => chunks.push([...buffer]) }; }
    },
    registerProcessor(name, Processor) { processor = new Processor(); },
  });
  for (let i = 0; i < 12; i += 3) {
    processor.process([[Float32Array.of(i, i + 1, i + 2)]]);
  }
  assert.deepEqual(chunks, [[0, 1, 2, 3, 4], [5, 6, 7, 8, 9]]);
});
