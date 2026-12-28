'use strict';
// A camera that hangs while the sender starts (for example after its options
// were saved) gets a time limit, one more try, then a failure with a note.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const code = source.match(/^const CA_DEV_KEYS.*$/m)[0] + source.slice(source.indexOf('function caDevicePref'), source.indexOf('function caDeviceLabel')) +
  source.slice(source.indexOf('function safeGetStorage'), source.indexOf('\n}\n', source.indexOf('function safeSetStorage')) + 3) +
  source.slice(source.indexOf('function caCameraStatusHtml'), source.indexOf('function caCameraTalkHtml')) +
  source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));

const flush = async () => { for (let i = 0; i < 20; i++) await new Promise(setImmediate); };

// Only the browser is replaced: `media` answers getUserMedia, `query` the permission request.
function fixture({ permission = 'granted', query = async () => ({ state: permission }), media, saved = {}, list = async () => [] }) {
  let now = 0;
  const timers = [];
  const requests = [];
  const ctx = {
    clearInterval, CA_VERSION: 'test', window: Object.assign(new EventTarget(), { localStorage: { getItem: key => saved[key] ?? null } }), crypto: globalThis.crypto,
    caT: String, console: { info() {}, warn() {} },
    setTimeout(fn, ms, ...args) { const t = { fn: () => fn(...args), at: now + ms }; timers.push(t); return t; },
    clearTimeout(t) { const i = timers.indexOf(t); if (i >= 0) timers.splice(i, 1); },
    navigator: {
      permissions: { query },
      mediaDevices: { enumerateDevices: list, getUserMedia: constraints => { requests.push({ now, constraints }); return media[requests.length - 1](); } },
    },
    AudioContext: class { constructor() { this.state = 'running'; } close() {} },
  };
  vm.runInNewContext(code + '\nObject.assign(this, { CaBabyphone });', ctx);
  const panels = [];
  const fields = {};
  const monitor = new ctx.CaBabyphone({ _hass: { connection: new EventTarget() } });
  monitor.panel = html => {
    panels.push(html);
    return { querySelector: key => (fields[key] ??= {}), classList: { toggle() {} }, close() {} };
  };
  const commands = [];
  monitor.send = async (action, data) => { commands.push([action, data, now]); return true; };
  // Let time pass, firing the timers in order.
  const advance = async ms => {
    const end = now + ms;
    await flush();
    for (;;) {
      const next = timers.filter(t => t.at <= end).sort((x, y) => x.at - y.at)[0];
      if (!next) break;
      timers.splice(timers.indexOf(next), 1);
      now = next.at;
      next.fn();
      await flush();
    }
    now = end;
  };
  const open = resumed => {
    const session = monitor.session = { token: 't', panel: monitor.panel('') };
    const result = { session };
    result.promise = monitor.openMedia(session, resumed);
    result.promise.then(value => { result.stream = value; }, error => { result.error = error; });
    return result;
  };
  return { monitor, panels, fields, commands, advance, open, requests, times: () => requests.map(item => item.now) };
}

const later = () => {
  const result = {};
  result.promise = new Promise((resolve, reject) => Object.assign(result, { resolve, reject }));
  return result;
};
const failure = name => Object.assign(Error(name), { name });
const options = { duration: 1, cooldown: 5, sensitivity: 60 };
const hang = () => new Promise(() => {});
const track = () => ({ stopped: false, stop() { this.stopped = true; } });
const stream = (...tracks) => ({ getTracks: () => tracks });

test('a hanging camera gets a second try and a late answer is switched off', async () => {
  const first = later();
  const good = stream(track());
  const f = fixture({ media: [() => first.promise, async () => good] });
  const opened = f.open();
  await f.advance(15000);
  assert.equal(f.fields['[data-state]'].textContent, 'Kamera antwortet nicht. Neuer Versuch …');
  await f.advance(2000);
  assert.equal(opened.stream, good);
  assert.deepEqual(f.times(), [0, 17000]);
  const old = track();
  first.resolve(stream(old));
  await flush();
  assert.equal(old.stopped, true);
  assert.equal(good.getTracks()[0].stopped, false);
});

for (const permission of ['prompt', 'unsupported']) {
  test(`a new sender explains itself before Home Assistant gives up after 60 s (${permission})`, { timeout: 10000 }, async () => {
    const query = permission === 'prompt' ? undefined : async () => { throw TypeError(); };
    const f = fixture({ permission, query, media: [hang, hang] });
    const started = f.monitor.start(options);
    await f.advance(34000);
    assert.equal(f.requests.length, 1, 'enough time to answer the browser');
    await f.advance(20000);
    await started;
    assert.deepEqual(f.times(), [0, 37000]);
    const [action, data, at] = f.commands.at(-1);
    assert.equal(action, 'stop');
    assert.equal(data.failed, true);
    assert.ok(at < 60000 - 5000, `stopped after ${at} ms`);
    assert.match(f.panels.at(-1), /Kamera oder Mikrofon antwortet nicht/);
  });
}

test('a start by Home Assistant has the short time, a returning sender the longer one', { timeout: 10000 }, async () => {
  for (const [token, second] of [['remote', 37000], ['own', 62000]]) {
    const f = fixture({ permission: 'prompt', media: [hang, hang] });
    f.monitor.resumeToken = 'own';
    const started = f.monitor.start({ ...options, token });
    await f.advance(90000);
    await started;
    assert.deepEqual(f.times(), [0, second]);
    assert.ok(f.commands.at(-1)[2] < 120000 - 30000);
  }
});

test('a stop or a new start during the permission request asks for no camera', async () => {
  const answers = [];
  const f = fixture({
    query: () => { const answer = later(); answers.push(answer); return answer.promise; },
    media: [async () => stream(track())],
  });
  const old = f.open();
  await flush();
  const current = f.open();
  await flush();
  for (const answer of answers) answer.resolve({ state: 'granted' });
  await flush();
  assert.match(old.error.message, /stopped/);
  assert.ok(current.stream);
  assert.equal(f.requests.length, 1);

  const g = fixture({ query: () => answers[0].promise, media: [] });
  const stopped = g.open();
  g.monitor.session = null;
  await flush();
  assert.match(stopped.error.message, /stopped/);
  assert.equal(g.requests.length, 0);
});

test('a permission request that never ends does not hold up the camera', async () => {
  const good = stream(track());
  const f = fixture({ query: hang, media: [async () => good] });
  const opened = f.open();
  await f.advance(1000);
  assert.equal(opened.stream, good);
  assert.deepEqual(f.times(), [1000]);
  // The quick start asks the same question first
  const blocked = f.monitor.blocked();
  await f.advance(1000);
  assert.equal(await blocked, false);
});

test('a late constraint error does not open the camera again', async () => {
  const first = later();
  const good = stream(track());
  const f = fixture({ media: [() => first.promise, async () => good] });
  const opened = f.open();
  await f.advance(17000);
  first.reject(failure('OverconstrainedError'));
  await flush();
  assert.equal(opened.stream, good);
  assert.equal(f.requests.length, 2);
});

test('a constraint error in time still falls back to the defaults', async () => {
  const good = stream(track());
  const f = fixture({ media: [() => Promise.reject(failure('OverconstrainedError')), async () => good] });
  const opened = f.open();
  await flush();
  assert.equal(opened.stream, good);
  assert.equal(f.requests[1].constraints.audio, true);
});

const crib = {
  saved: { ca_dev_monitor: 'crib', ca_dev_mic: 'desk' },
  list: async () => [{ kind: 'videoinput', deviceId: 'crib', label: 'Crib' }, { kind: 'audioinput', deviceId: 'desk', label: 'Desk' }],
};
// Camera and microphone each request asked for; undefined is the browser's choice
const asked = f => f.requests.map(({ constraints: { video, audio } }) => [video.deviceId?.exact, audio.deviceId?.exact]);

test('a chosen camera that hangs gives way to the default one, and its late answer changes nothing', async () => {
  for (const late of ['error', 'stream']) {
    const first = later();
    const good = stream(track());
    const saved = { ...crib.saved };
    const f = fixture({ ...crib, saved, media: [() => first.promise, async () => good] });
    const opened = f.open();
    await f.advance(17000);
    assert.equal(opened.stream, good);
    assert.deepEqual(asked(f), [['crib', 'desk'], [undefined, 'desk']]);
    f.monitor.showDefaults(opened.session);
    assert.equal(f.fields['[data-default]'].hidden, false);
    assert.equal(f.fields['[data-default]'].textContent, '{0} nicht verfügbar. Ein anderes Gerät wird benutzt.');
    assert.equal(f.fields['[data-camera-back]'].hidden, true);
    assert.deepEqual(saved, crib.saved);
    const old = track();
    if (late === 'error') first.reject(failure('NotReadableError'));
    else first.resolve(stream(old));
    await flush();
    assert.equal(f.requests.length, 2);
    assert.equal(opened.session.defaults.camera, true);
    assert.equal(opened.session.defaults.microphone, false);
    assert.equal(old.stopped, late === 'stream');
    assert.equal(good.getTracks()[0].stopped, false);
  }
});

test('if the default camera hangs too, the start ends in time with the note', async () => {
  const f = fixture({ ...crib, permission: 'prompt', media: [hang, hang] });
  const started = f.monitor.start(options);
  await f.advance(60000);
  await started;
  assert.deepEqual(asked(f), [['crib', 'desk'], [undefined, 'desk']]);
  const [action, , at] = f.commands.at(-1);
  assert.equal(action, 'stop');
  assert.ok(at < 60000 - 5000, `stopped after ${at} ms`);
  assert.match(f.panels.at(-1), /Kamera oder Mikrofon antwortet nicht/);
});

test('without a chosen camera a hanging one leaves no note about another device', async () => {
  const good = stream(track());
  const f = fixture({ media: [hang, async () => good] });
  const opened = f.open();
  await f.advance(17000);
  assert.equal(opened.stream, good);
  assert.deepEqual(asked(f), [[undefined, undefined], [undefined, undefined]]);
  f.monitor.showDefaults(opened.session);
  assert.equal(f.fields['[data-default]'].hidden, true);
});

test('a refused chosen camera is not replaced by another one', async () => {
  const denied = failure('NotAllowedError');
  const f = fixture({ ...crib, media: [() => Promise.reject(denied)] });
  const opened = f.open();
  await f.advance(20000);
  assert.equal(opened.error, denied);
  assert.equal(f.requests.length, 1);
});

test('a device list that never comes has the same time limit', async () => {
  const first = later();
  const good = stream(track());
  let asked = 0;
  const devices = [{ kind: 'videoinput', deviceId: 'crib', label: 'Crib' }];
  const f = fixture({ saved: { ca_dev_monitor: 'crib' }, list: () => (asked++ ? Promise.resolve(devices) : first.promise), media: [async () => good] });
  const opened = f.open();
  await f.advance(17000);
  assert.equal(opened.stream, good);
  first.resolve(devices);
  await flush();
  assert.equal(f.requests.length, 1);
});

for (const [when, calls] of [['before', 1], ['after', 4]]) {
  test(`a device list that hangs ${when} opening keeps the chosen camera`, async () => {
    // Each look at the devices asks for the list once per chosen device
    let lists = 0;
    const list = () => (++lists === calls ? hang() : crib.list());
    const good = stream(track());
    const f = fixture({ ...crib, list, media: Array(3).fill(async () => good) });
    const opened = f.open();
    await f.advance(17000);
    assert.equal(opened.stream, good);
    assert.ok(lists > calls);
    assert.deepEqual(asked(f), Array(when === 'after' ? 2 : 1).fill(['crib', 'desk']));
    f.monitor.showDefaults(opened.session);
    assert.equal(f.fields['[data-default]'].hidden, true);
  });
}

test('a camera that opened before the device list hung is off before the second try', async () => {
  let lists = 0;
  const list = () => (++lists === 4 ? hang() : crib.list());
  const [old, sound, fresh] = [track(), track(), track()];
  let freed;
  const good = stream(fresh);
  const f = fixture({ ...crib, list, media: [async () => stream(old, sound), async () => { freed = old.stopped && sound.stopped; return good; }] });
  const opened = f.open();
  await f.advance(14000);
  assert.equal(old.stopped, false);
  await f.advance(3000);
  assert.equal(freed, true);
  assert.equal(opened.stream, good);
  assert.equal(fresh.stopped, false);
});

test('a default camera that hangs does not cost the chosen one its second try', async () => {
  const busy = () => Promise.reject(failure('NotReadableError'));
  const good = stream(track());
  const f = fixture({ ...crib, media: [busy, hang, async () => good] });
  const opened = f.open();
  await f.advance(17000);
  assert.equal(opened.stream, good);
  assert.deepEqual(asked(f), [['crib', 'desk'], [undefined, 'desk'], ['crib', 'desk']]);
});

test('the note names only a device that is really another one', async () => {
  const real = (kind, deviceId) => ({ ...track(), kind, getSettings: () => ({ deviceId }) });
  for (const [camera, hidden] of [['crib', true], ['door', false], [undefined, false]]) {
    const good = stream(real('video', camera), real('audio', 'desk'));
    const f = fixture({ ...crib, media: [hang, async () => good] });
    const opened = f.open();
    await f.advance(17000);
    assert.deepEqual(asked(f), [['crib', 'desk'], [undefined, 'desk']]);
    f.monitor.showDefaults(opened.session);
    assert.equal(f.fields['[data-default]'].hidden, hidden, String(camera));
  }
  const refused = () => Promise.reject(failure('OverconstrainedError'));
  const good = stream(real('video', 'crib'), real('audio', 'other'));
  const f = fixture({ ...crib, media: [refused, refused, refused, refused, async () => good] });
  const opened = f.open();
  await flush();
  assert.equal(opened.stream, good);
  assert.equal(opened.session.defaults.camera, false);
  assert.equal(opened.session.defaults.microphone, true);
});

test('a refusal during the pause is respected', async () => {
  const first = later();
  const denied = failure('NotAllowedError');
  const f = fixture({ media: [() => first.promise, hang] });
  const opened = f.open();
  await f.advance(16000);
  first.reject(denied);
  await f.advance(2000);
  assert.equal(opened.error, denied);
  assert.equal(opened.session.captureError, denied);
  assert.equal(f.requests.length, 1);
});

test('a blocked camera is not tried again', async () => {
  const denied = failure('NotAllowedError');
  const f = fixture({ media: [() => Promise.reject(denied)] });
  const opened = f.open();
  await f.advance(5000);
  assert.equal(opened.error, denied);
  assert.equal(opened.session.captureError, denied);
  assert.equal(f.requests.length, 1);
});

test('stopping during the pause ends the start without another try', async () => {
  const f = fixture({ media: [hang, hang] });
  const opened = f.open();
  await f.advance(15000);
  f.monitor.session = null;
  await f.advance(2000);
  assert.match(opened.error.message, /stopped/);
  assert.equal(f.requests.length, 1);
});

test('a camera that never answers ends the start: receivers are warned, the sender explains', async () => {
  const f = fixture({ media: [hang, hang] });
  const started = f.monitor.start(options);
  await f.advance(32000);
  await started;
  assert.equal(f.monitor.session, null);
  assert.deepEqual(f.commands.map(([action]) => action), ['start', 'stop']);
  assert.equal(f.commands[1][1].failed, true);
  assert.equal(f.commands[1][1].token, f.commands[0][1].token);
  assert.match(f.panels.at(-1), /role="alert">Kamera oder Mikrofon antwortet nicht\. Andere Apps mit Kamera schließen/);
});

test('a blocked camera at start says so', async () => {
  const f = fixture({ media: [() => Promise.reject(failure('NotAllowedError'))] });
  await f.monitor.start(options);
  assert.deepEqual(f.commands.map(([action]) => action), ['start', 'stop']);
  assert.match(f.panels.at(-1), /Kamera oder Mikrofon ist gesperrt\. Bitte im Browser erlauben\./);
});

test('other failures keep the general note', async () => {
  const f = fixture({ media: [] });
  f.monitor.send = async () => false;
  await f.monitor.start(options);
  assert.match(f.panels.at(-1), /Babyphone nicht verfügbar/);
});
