// System check: missing values stay neutral, one bad call says nothing, and measuring never disturbs a call.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test, { mock } from 'node:test';
import vm from 'node:vm';

const url = new URL('../custom_components/chatassistant/cards/system-check.mjs', import.meta.url);
const source = readFileSync(url, 'utf8');
const card = readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');

const storage = new Map();
globalThis.localStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => { storage.set(key, value); },
};
const page = Object.assign(new EventTarget(), { visibilityState: 'visible' });
globalThis.document = page;
globalThis.window = new EventTarget();
const browser = (extra) => Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { userAgent: 'Chrome/140', ...extra } });
browser();

const check = await import(url);
const { TEXTS, STORE_KEY, readStore, snapshot, emptyTotals, addStep, summarize, measureCall, evaluateCalls, evaluateDevice, needsAttention, readDevice } = check;

const DAY = 86400000;
const call = (extra = {}) => ({
  at: Date.now(), seconds: 120, saver: false, relay: false, cpu: 0, bandwidth: 0, dropped: 0, loss: 0, rtt: 20, width: 1280, height: 720, fps: 30, ...extra,
});
const byId = (checks) => Object.fromEntries(checks.map((item) => [item.id, item]));

/** What a browser reports after n steps of five seconds. */
function report(n, { reason = 'none', dropped = 0, lost = 0, durations = true, relay = false } = {}) {
  const none = reason === 'none' ? 5 * n : 0;
  return new Map([
    { id: 'T', type: 'transport', selectedCandidatePairId: 'P' },
    { id: 'P', type: 'candidate-pair', currentRoundTripTime: 0.04, localCandidateId: 'L', remoteCandidateId: 'R' },
    { id: 'L', type: 'local-candidate', candidateType: relay ? 'relay' : 'host' },
    { id: 'R', type: 'remote-candidate', candidateType: 'host' },
    {
      id: 'O', type: 'outbound-rtp', kind: 'video', framesEncoded: 100 * n, qualityLimitationReason: reason,
      ...(durations ? { qualityLimitationDurations: { none, cpu: 0, bandwidth: 0, other: 0, ...(reason === 'none' ? {} : { [reason]: 5 * n }) } } : {}),
    },
    { id: 'I', type: 'inbound-rtp', kind: 'video', framesReceived: 100 * n, framesDropped: dropped * n, packetsReceived: 200 * n, packetsLost: lost * n },
    { id: 'A', type: 'inbound-rtp', kind: 'audio', packetsReceived: 100 * n, packetsLost: 0 },
  ].map((item) => [item.id, item]));
}

const flush = async () => { for (let i = 0; i < 20; i += 1) await Promise.resolve(); };

async function run(steps, { stats = (n) => report(n), saver = false, connections, camera, during } = {}) {
  storage.clear();
  mock.timers.enable({ apis: ['setInterval'] });
  let now = 0;
  const clock = mock.method(performance, 'now', () => now);
  let n = 0;
  const pc = { getStats: async () => { n += 1; return stats(n); } };
  const track = { getSettings: () => ({ width: 1280, height: 720, frameRate: 29.97 }) };
  const meter = measureCall({ connections: connections || (() => [pc]), camera: camera || (() => track), saver });
  await flush();
  for (let i = 1; i <= steps; i += 1) {
    now += 5000;
    during?.(i);
    mock.timers.tick(5000);
    await flush();
  }
  meter.stop();
  meter.stop();
  clock.mock.restore();
  mock.timers.reset();
  return readStore();
}

test('texts exist in both languages', () => {
  const shape = (value) => Object.keys(value).sort();
  assert.deepEqual(shape(TEXTS.de), shape(TEXTS.en));
  assert.deepEqual(shape(TEXTS.de.names), shape(TEXTS.en.names));
  for (const key of source.matchAll(/\bt\.([a-zA-Z0-9]+)/g)) assert.ok(TEXTS.de[key[1]], key[1]);
  for (const key of Object.keys(TEXTS.de.names).filter((id) => id !== 'wifi')) {
    assert.ok(TEXTS.de[key] && TEXTS.de[`${key}Text`], key);
  }
  assert.doesNotMatch(Object.values(TEXTS.de).join(' '), /\b(Sie|Ihre?)\b/);
  assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|outerHTML|document\.write/);
});

test('nothing leaves the browser', () => {
  assert.doesNotMatch(source, /fetch\(|callWS|callService|XMLHttpRequest|sendBeacon|WebSocket/);
});

test('a video call becomes one summary without names or addresses', async () => {
  const { calls, open } = await run(14, { stats: (n) => report(n, { reason: 'cpu', dropped: 10, lost: 5 }) });
  assert.equal(calls.length, 1);
  const [{ at, ...rest }] = calls;
  assert.ok(Date.now() - at < 5000);
  assert.deepEqual(rest, { seconds: 70, saver: false, relay: false, cpu: 100, bandwidth: 0, dropped: 10, loss: 1.6, rtt: 40, width: 1280, height: 720, fps: 30 });
  assert.equal(open.calls, false, 'one call is not enough for a hint');
});

test('short calls, hidden pages and missing statistics leave no trace', async () => {
  assert.equal((await run(11)).calls.length, 0);
  page.visibilityState = 'hidden';
  assert.equal((await run(20)).calls.length, 0);
  page.visibilityState = 'visible';
  // Hidden half way: the time in between is not measured.
  const paused = await run(24, { during: (i) => { page.visibilityState = i > 6 && i < 12 ? 'hidden' : 'visible'; } });
  assert.equal(paused.calls[0].seconds, 90);
  assert.equal((await run(20, { stats: () => new Map() })).calls.length, 0);
});

test('failing or hanging statistics never reach the call', async () => {
  const broken = { getStats: async () => { throw new Error('closed'); } };
  assert.equal((await run(20, { connections: () => [broken] })).calls.length, 0);
  let asked = 0;
  const hanging = { getStats: () => { asked += 1; return new Promise(() => {}); } };
  assert.equal((await run(20, { connections: () => [hanging] })).calls.length, 0);
  assert.equal(asked, 1, 'no second request while the first one hangs');
  assert.equal((await run(20, { connections: () => { throw new Error('gone'); } })).calls.length, 0);
});

test('a conference counts its seconds once', async () => {
  let n = 0;
  const peer = () => { let own = 0; return { getStats: async () => { own += 1; n += 1; return report(own); } }; };
  const peers = [peer(), peer(), peer()];
  const { calls } = await run(14, { connections: () => peers });
  assert.equal(calls[0].seconds, 70);
  assert.ok(n > 40);
});

test('screen sharing says nothing about the camera', async () => {
  const { calls } = await run(14, { camera: () => null, stats: (n) => report(n, { reason: 'cpu' }) });
  assert.equal(calls[0].cpu, null);
  assert.equal(calls[0].width, null);
  assert.equal(calls[0].dropped, 0);
});

test('"never throttled" counts only where the browser is known to report it', async () => {
  assert.equal((await run(14, { stats: (n) => report(n, { durations: false }) })).calls[0].cpu, 0);
  browser({ userAgent: 'Version/18.0 Safari/605' });
  assert.equal((await run(14)).calls[0].cpu, null);
  assert.equal((await run(14, { stats: (n) => report(n, { reason: 'bandwidth', durations: false }) })).calls[0].bandwidth, 100);
  browser();
});

test('the slow start of a connection does not count as throttling', async () => {
  const stats = (n) => {
    const all = report(n);
    all.get('O').qualityLimitationDurations = { none: 5 * Math.max(0, n - 6), cpu: 0, bandwidth: 5 * Math.min(n, 6), other: 0 };
    return all;
  };
  const { calls } = await run(14, { stats });
  assert.equal(calls[0].seconds, 70);
  assert.equal(calls[0].bandwidth, 0);
});

test('a page that is closed during the call still saves it', async () => {
  const { calls } = await run(20, { during: (i) => { if (i === 14) window.dispatchEvent(new Event('pagehide')); } });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].seconds, 65);
});

test('snapshots cope with other browsers', () => {
  const old = snapshot(new Map([
    ['c', { id: 'c', type: 'candidate-pair', nominated: true, state: 'succeeded', currentRoundTripTime: 0.1, localCandidateId: 'l' }],
    ['l', { id: 'l', type: 'local-candidate', candidateType: 'relay' }],
    ['o', { id: 'o', type: 'outbound-rtp', mediaType: 'video', bytesSent: 10 }],
    ['i', { id: 'i', type: 'inbound-rtp', mediaType: 'video', framesDecoded: 90, framesDropped: 10 }],
  ]), 0);
  assert.deepEqual([old.rtt, old.relay, old.out, old.frames, old.dropped, old.lost], [100, true, 10, 100, 10, null]);
  const bare = snapshot(new Map([['i', { id: 'i', type: 'inbound-rtp', kind: 'video' }]]), 0);
  assert.deepEqual([bare.frames, bare.dropped, bare.rtt, bare.relay], [null, null, null, false]);
});

test('restarted counters and long gaps are skipped', () => {
  const totals = emptyTotals();
  const one = snapshot(report(4), 0);
  assert.equal(addStep(totals, one, snapshot(report(1), 5000), true), 0);
  assert.equal(addStep(totals, one, snapshot(report(5), 60000), true), 0);
  assert.equal(addStep(totals, one, snapshot(report(5), 0), true), 0);
  assert.equal(totals.frames, 0);
  assert.equal(summarize(totals, { at: 1, saver: false, camera: null, trustNone: true }), null);
  const bare = summarize({ ...emptyTotals(), seconds: 90 }, { at: 1, saver: true, camera: null, trustNone: true });
  assert.deepEqual([bare.cpu, bare.bandwidth, bare.dropped, bare.loss, bare.rtt, bare.width, bare.fps], Array(7).fill(null));
});

test('two of the last three calls must be conspicuous', () => {
  const state = (...values) => byId(evaluateCalls(values.map((cpu) => call({ cpu })), false)).cpu.state;
  assert.equal(state(90), 'unknown');
  assert.equal(state(90, 0, 0), 'ok');
  assert.equal(state(30, 0, 41), 'warn');
  assert.equal(state(90, 90, 0, 0, 0), 'ok', 'only the last three count');
  const [cpu] = evaluateCalls([call({ cpu: 40 }), call({ cpu: 0 }), call({ cpu: 50 })], false);
  assert.equal(cpu.value, 45, 'the value describes the conspicuous calls');
  const edge = byId(evaluateCalls([call({ loss: 3, rtt: 300, dropped: 5 }), call({ loss: 3, rtt: 300, dropped: 5 })], false));
  assert.deepEqual([edge.loss.state, edge.rtt.state, edge.dropped.state], ['ok', 'ok', 'ok']);
  assert.equal(byId(evaluateCalls([call({ rtt: 400, relay: true }), call({ rtt: 400, relay: true })], false)).rtt.relay, true);
});

test('missing values are unknown, never good', () => {
  const none = byId(evaluateCalls([call({ cpu: null }), call({ cpu: null }), call({ cpu: null })], false));
  assert.deepEqual([none.cpu.state, none.cpu.reason], ['unknown', 'noValue']);
  assert.ok(evaluateCalls([], false).every((item) => item.state === 'unknown' && item.reason === 'fewCalls'));
});

test('calls with the other camera setting do not judge the current one', () => {
  const calls = [call({ cpu: 60, loss: 9 }), call({ cpu: 60, loss: 9 })];
  const after = byId(evaluateCalls(calls, true));
  assert.deepEqual([after.cpu.state, after.cpu.reason], ['unknown', 'fewSaver']);
  assert.equal(after.loss.state, 'warn');
});

test('device: blocked is a suggestion, not asked yet is not', () => {
  const device = byId(evaluateDevice({ secure: true, microphone: 'denied', cameraAccess: 'prompt', notifications: 'default', battery: { level: 24, charging: false } }));
  assert.deepEqual(Object.values(device).map((item) => [item.id, item.state]), [
    ['secure', 'ok'], ['microphone', 'warn'], ['cameraAccess', 'unknown'], ['notifications', 'unknown'], ['battery', 'warn'], ['wifi', 'unknown']]);
  assert.equal(device.cameraAccess.reason, 'notAsked');
  assert.equal(byId(evaluateDevice({ secure: true, microphone: null })).microphone.reason, 'noValue');
  // Without HTTPS one hint is enough, and without a baby monitor the battery does not matter.
  assert.deepEqual(evaluateDevice({ secure: false, microphone: 'denied' }).map((item) => [item.id, item.state]), [['secure', 'warn'], ['wifi', 'unknown']]);
  const battery = (value) => byId(evaluateDevice({ secure: true, battery: value })).battery.state;
  assert.deepEqual([battery(null), battery({ level: 10, charging: null }), battery({ level: 10, charging: true }), battery({ level: 80, charging: null })],
    ['unknown', 'unknown', 'ok', 'ok']);
});

test('a hidden suggestion returns only when it is clearly worse', () => {
  const warn = (id, value) => ({ id, state: 'warn', value });
  assert.equal(needsAttention(warn('loss', 4), {}), true);
  assert.equal(needsAttention(warn('loss', 5), { loss: 4 }), false);
  assert.equal(needsAttention(warn('loss', 6), { loss: 4 }), true);
  assert.equal(needsAttention(warn('battery', 80), { battery: 75 }), false);
  assert.equal(needsAttention(warn('battery', 85), { battery: 75 }), true);
  assert.equal(needsAttention({ id: 'loss', state: 'ok', value: 99 }, {}), false);
});

test('the store keeps ten calls for 30 days and survives damage', async () => {
  storage.set(STORE_KEY, JSON.stringify({ calls: Array.from({ length: 14 }, () => call()), hidden: { cpu: 4, bad: 'x' }, open: { calls: true } }));
  assert.equal(readStore().calls.length, 10);
  assert.deepEqual(readStore().hidden, { cpu: 4 });
  storage.set(STORE_KEY, JSON.stringify({ calls: [call({ at: Date.now() - 31 * DAY }), null, { at: 'x' }, call({ cpu: '<b>', name: 'x' })] }));
  assert.equal(readStore().calls.length, 1);
  assert.equal(readStore().calls[0].cpu, null);
  assert.ok(!('name' in readStore().calls[0]));
  for (const damaged of ['{', 'null', '[]', '"x"', '{"calls":{},"hidden":[],"open":7}']) {
    storage.set(STORE_KEY, damaged);
    assert.deepEqual(readStore(), { calls: [], hidden: {}, open: { calls: false, device: false } });
  }
  const { setItem } = localStorage;
  localStorage.setItem = () => { throw new Error('private mode'); };
  await assert.doesNotReject(run(14));
  localStorage.setItem = setItem;
});

test('reading the device never fails', async () => {
  window.isSecureContext = true;
  assert.deepEqual(await readDevice(), { secure: true, microphone: null, cameraAccess: null });
  browser({ permissions: { query: async ({ name }) => ({ state: name === 'camera' ? 'denied' : 'granted' }) } });
  globalThis.Notification = Object.assign(() => {}, { permission: 'default' });
  assert.deepEqual(await readDevice(() => { throw new Error('no battery'); }),
    { secure: true, microphone: 'granted', cameraAccess: 'denied', notifications: 'default', battery: null });
  window.isSecureContext = false;
  delete globalThis.Notification;
  assert.deepEqual(await readDevice(async () => ({ level: 50, charging: true })), { secure: false, battery: { level: 50, charging: true } });
  browser();
});

// ---------- In the card ----------

function manager({ saver = '0', load } = {}) {
  const code = card.slice(card.indexOf('const CA_SCREEN_SHARE_CHANNEL'), card.indexOf('class ConsentDialog'))
    .replace('return import(`/chatassistant_card/system-check.mjs?v=${encodeURIComponent(CA_VERSION)}`);', 'return load();');
  const asked = [];
  const track = { kind: 'video', enabled: true, readyState: 'live', stop() {}, getSettings: () => ({}) };
  const context = {
    window: { isSecureContext: true, addEventListener() {} }, console: { debug() {}, warn() {} }, load, setTimeout,
    navigator: { mediaDevices: { getUserMedia() {} } }, caT: (text) => text, caExternalPeer: () => false,
    safeGetStorage: (key) => (key === 'chatassistant_camera_saver' ? saver.value ?? saver : ''),
    caResolveDevice: async () => ({ id: '', missing: false }),
    caCapture: async (constraints) => {
      asked.push(constraints.video);
      return { getTracks: () => [track], getVideoTracks: () => [track], removeTrack() {}, addTrack() {} };
    },
    RTCPeerConnection: class {
      connectionState = 'new'; signalingState = 'stable'; getTransceivers() { return []; } addTrack() { return { replaceTrack: async () => {} }; } close() {}
    },
  };
  const rtc = vm.runInNewContext(`${code}\nnew WebRTCManager(() => {}, () => {})`, context);
  const connect = (id) => {
    const { pc } = rtc._peers.get(id);
    pc.connectionState = 'connected';
    pc.onconnectionstatechange();
    return pc;
  };
  return { rtc, asked, connect, track };
}

test('the economical picture applies from the next video call', async () => {
  const saver = { value: '1' };
  const { rtc, asked } = manager({ saver });
  await rtc.initialize('video');
  const economical = { width: { ideal: 640 }, height: { ideal: 360 }, frameRate: { ideal: 15 }, facingMode: 'user' };
  assert.deepEqual(structuredClone(asked.at(-1)), economical);
  saver.value = '0';
  await rtc.switchDevice('videoinput', '');
  assert.deepEqual(structuredClone(asked.at(-1)), economical, 'the running call keeps its size');
  rtc.close();
  await rtc.initialize('video');
  assert.deepEqual(structuredClone(asked.at(-1)), { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' });
});

test('one meter per video call, stopped at its end', async () => {
  const started = [];
  let stopped = 0;
  const load = async () => ({ measureCall: (options) => { started.push(options); return { stop() { stopped += 1; } }; } });
  const { rtc, connect, track } = manager({ load });
  await rtc.initialize('video');
  assert.equal(started.length, 0, 'nothing is loaded before the call is connected');
  const pc = connect('p2p_default');
  connect('p2p_default');
  await flush();
  assert.equal(started.length, 1);
  assert.deepEqual([...started[0].connections()], [pc]);
  assert.equal(started[0].camera(), track);
  track.enabled = false;
  assert.equal(started[0].camera(), null);
  track.enabled = true;
  rtc._screenShare = {};
  assert.equal(started[0].camera(), null);
  rtc._screenShare = null;
  rtc.closePeer('p2p_default');
  assert.equal(stopped, 1);
  rtc.close();
  assert.equal(stopped, 1);

  await rtc.initialize('audio');
  connect('p2p_default');
  await flush();
  assert.equal(started.length, 1, 'audio calls are not measured');
});

test('a call survives whatever goes wrong while measuring', async () => {
  const missing = manager({ load: async () => { throw new Error('offline'); } });
  await missing.rtc.initialize('video');
  missing.connect('p2p_default');
  await flush();
  assert.equal(missing.rtc._peers.size, 1);
  assert.doesNotThrow(() => missing.rtc.close());

  const failing = manager({ load: async () => ({ measureCall: () => ({ stop() { throw new Error('storage'); } }) }) });
  await failing.rtc.initialize('video');
  failing.connect('p2p_default');
  await flush();
  assert.doesNotThrow(() => failing.rtc.close());
  assert.equal(failing.rtc._peers.size, 0);

  // Hung up before the module arrived: nothing starts afterwards.
  let begun = 0;
  const late = manager({ load: async () => ({ measureCall: () => { begun += 1; return { stop() {} }; } }) });
  await late.rtc.initialize('video');
  late.connect('p2p_default');
  late.rtc.close();
  await flush();
  assert.equal(begun, 0);
});
