// Speech recognition in the browser: finding sentences and sending them to Home Assistant.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const load = name => import(pathToFileURL(path.join(__dirname, '..', 'frontend', 'src', 'transcription', `${name}.js`)).href);
const frame = level => new Float32Array(320).fill(level);
const LOUD = 0.2, QUIET = 0.001;

test('resampler: 48 kHz becomes 16 kHz, no matter how the audio is cut', async () => {
  const { CaResampler } = await load('vad');
  const input = Float32Array.from({ length: 4800 }, (_, i) => Math.sin(i / 50));
  const whole = [...new CaResampler(48000).process(input)];
  assert.equal(whole.length, 1600);
  const cut = new CaResampler(48000);
  const pieces = [];
  for (let i = 0; i < input.length; i += 128) pieces.push(...cut.process(input.subarray(i, i + 128)));
  assert.deepEqual(pieces, whole);
  assert.deepEqual([...new CaResampler(16000).process(input)], [...input], 'already the right rate');
});

test('voice detection: a sentence starts with its first sound and ends after a pause', async () => {
  const { CaVad } = await load('vad');
  const vad = new CaVad();
  const feed = (level, times) => Array.from({ length: times }, () => vad.feed(frame(level))).flat();
  assert.deepEqual(feed(QUIET, 50), []);
  const [start, ...rest] = feed(LOUD, 20);
  assert.equal(start.type, 'start');
  assert.equal(start.frames.length, 19, '300 ms before the four loud frames');
  assert.ok(rest.every(event => event.type === 'frame'));
  assert.equal(feed(QUIET, 39).filter(event => event.type === 'end').length, 0);
  assert.deepEqual(feed(QUIET, 1).at(-1), { type: 'end', reason: 'silence' });
  assert.deepEqual(feed(QUIET, 50), []);
});

test('voice detection: a click is no speech, a long talk is cut and goes on', async () => {
  const { CaVad } = await load('vad');
  const vad = new CaVad({ maxFrames: 40 });
  const feed = (level, times) => Array.from({ length: times }, () => vad.feed(frame(level))).flat();
  feed(QUIET, 20);
  assert.deepEqual(feed(LOUD, 3), []);
  assert.deepEqual(feed(QUIET, 20), []);
  const kinds = feed(LOUD, 40).map(({ type, reason }) => reason || type).filter(kind => kind !== 'frame');
  assert.deepEqual(kinds, ['start', 'max', 'start']);
});

test('samples become 16 bit and are limited', async () => {
  const { caFloatToPcm16 } = await load('vad');
  assert.deepEqual([...caFloatToPcm16([Float32Array.of(0, 1, 5), Float32Array.of(-1, -5)])], [0, 32767, 32767, -32768, -32768]);
});

function segmentSetup() {
  const sent = [], results = [], failed = [], requests = [];
  let event, stopped = 0;
  const engine = {
    _socket: () => ({ readyState: 1, send: data => sent.push([...data]) }),
    _segmentResult: (_segment, text) => results.push(text),
    _segmentFailed: (_segment, code) => failed.push(code),
  };
  const hass = { connection: { async subscribeMessage(callback, message) {
    event = callback;
    requests.push(message);
    return () => { stopped += 1; };
  } } };
  return { engine, hass, sent, results, failed, requests, event: value => event(value), stopped: () => stopped };
}

test('a sentence waits for Home Assistant, then goes out in order with its end', async () => {
  const { CaSttSegment } = await load('engine');
  const s = segmentSetup();
  const segment = new CaSttSegment(s.engine, 1);
  await segment.open(s.hass, 'de-DE');
  assert.deepEqual(s.requests, [{ type: 'chatassistant/stt/stream', language: 'de-DE' }]);
  segment.push(Int16Array.from({ length: 1600 }, () => 1));
  segment.push(Int16Array.of(2, 3));
  segment.end();
  segment.push(Int16Array.of(9));
  assert.deepEqual(s.sent, []);
  s.event({ type: 'ready', handler_id: 7 });
  assert.deepEqual(s.sent.map(data => data.length), [3201, 5, 1]);
  assert.deepEqual(s.sent[1], [7, 2, 0, 3, 0]);
  assert.deepEqual(s.sent[2], [7], 'only the handler id marks the end');
  s.event({ type: 'result', text: 'Hallo' });
  await new Promise(setImmediate);
  assert.deepEqual([s.results, s.failed, s.stopped()], [['Hallo'], [], 1]);
});

test('errors of a sentence reach the engine with their code', async () => {
  const { CaSttSegment } = await load('engine');
  const s = segmentSetup();
  await new CaSttSegment(s.engine, 1).open({ connection: { subscribeMessage: async () => { throw { code: 'no_engine' }; } } });
  const second = new CaSttSegment(s.engine, 2);
  await second.open(s.hass);
  assert.deepEqual(s.requests, [{ type: 'chatassistant/stt/stream' }]);
  s.event({ type: 'error' });
  assert.deepEqual(s.failed, ['no_engine', 'error']);
  assert.equal(second.done, true);
});

test('phone: only final lines of a running call are kept, in the order they were said', async () => {
  const { CaPhoneTranscriber } = await load('phone');
  const phone = new CaPhoneTranscriber();
  phone._record('Ich', 'zu früh', true);
  phone._active = true;
  phone._call = { number: '**1' };
  phone._record('Ich', ' Hallo ', true);
  phone._record('Ich', 'noch nicht fertig', false);
  phone._record('Ich', '  ', true);
  phone._record('Gegenstelle', 'Guten Tag', true);
  phone._entries[0].time += 60;
  assert.equal(phone.lines, 2);
  const { call, entries } = phone.finish();
  assert.deepEqual(call, { number: '**1' });
  assert.deepEqual(entries.map(({ sender, text }) => [sender, text]), [['Gegenstelle', 'Guten Tag'], ['Ich', 'Hallo']]);
  assert.equal(phone.active, false);
});
