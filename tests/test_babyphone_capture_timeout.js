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
const code = source.slice(source.indexOf('function caCameraStatusHtml'), source.indexOf('function caCameraTalkHtml')) +
  source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));

const flush = async () => { for (let i = 0; i < 20; i++) await new Promise(setImmediate); };

function fixture({ permission = 'granted', captures }) {
  const timers = [];
  const ctx = {
    clearInterval, CA_VERSION: 'test', window: new EventTarget(), crypto: globalThis.crypto,
    caT: String, console: { info() {}, warn() {} },
    setTimeout(fn, ms) { const t = { fn, ms }; timers.push(t); return t; },
    clearTimeout(t) { const i = timers.indexOf(t); if (i >= 0) timers.splice(i, 1); },
    navigator: {
      permissions: { query: async () => ({ state: permission }) },
      mediaDevices: { getUserMedia: () => new Promise(() => {}) },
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
  monitor.send = async (action, data) => { commands.push([action, data]); return true; };
  let tries = 0;
  monitor.capture = () => captures[tries++]();
  // Fire the oldest timer with this delay.
  const fire = async ms => {
    await flush();
    const t = timers.find(timer => timer.ms === ms);
    assert.ok(t, `no timer of ${ms} ms (have ${timers.map(x => x.ms)})`);
    timers.splice(timers.indexOf(t), 1);
    t.fn();
    await flush();
  };
  return { monitor, panels, fields, commands, fire, timers, tries: () => tries };
}

const hang = () => new Promise(() => {});
const track = () => ({ stopped: false, stop() { this.stopped = true; } });
const stream = (...tracks) => ({ getTracks: () => tracks });

test('a hanging camera gets a second try and a late answer is switched off', async () => {
  let late;
  const first = new Promise(resolve => { late = resolve; });
  const good = stream(track());
  const f = fixture({ captures: [() => first, async () => good] });
  const session = { token: 't', panel: f.monitor.panel('') };
  f.monitor.session = session;
  const opened = f.monitor.openMedia(session);
  await f.fire(15000);
  assert.equal(f.fields['[data-state]'].textContent, 'Kamera antwortet nicht. Neuer Versuch …');
  await f.fire(2000);
  assert.equal(await opened, good);
  assert.equal(f.tries(), 2);
  const old = track();
  late(stream(old));
  await flush();
  assert.equal(old.stopped, true);
});

test('the browser may still ask: a longer limit while permission is open', async () => {
  const f = fixture({ permission: 'prompt', captures: [hang, hang] });
  const session = { token: 't', panel: f.monitor.panel('') };
  f.monitor.session = session;
  const opened = f.monitor.openMedia(session);
  opened.catch(() => {}); // checked below
  await flush();
  assert.deepEqual(f.timers.map(t => t.ms), [60000]);
  await f.fire(60000);
  await f.fire(2000);
  await f.fire(60000);
  await assert.rejects(opened, { name: 'TimeoutError' });
});

test('a blocked camera is not tried again', async () => {
  const denied = Object.assign(Error('denied'), { name: 'NotAllowedError' });
  const f = fixture({ captures: [() => Promise.reject(denied)] });
  const session = { token: 't', panel: f.monitor.panel('') };
  f.monitor.session = session;
  await assert.rejects(f.monitor.openMedia(session), denied);
  assert.equal(f.tries(), 1);
  assert.equal(session.captureError, denied);
});

test('stopping during the pause ends the start without another try', async () => {
  const f = fixture({ captures: [hang, hang] });
  const session = { token: 't', panel: f.monitor.panel('') };
  f.monitor.session = session;
  const opened = f.monitor.openMedia(session);
  opened.catch(() => {}); // checked below
  await f.fire(15000);
  f.monitor.session = null;
  await f.fire(2000);
  await assert.rejects(opened, /stopped/);
  assert.equal(f.tries(), 1);
});

test('a camera that never answers ends the start: receivers are warned, the sender explains', async () => {
  const f = fixture({ captures: [hang, hang] });
  const started = f.monitor.start({ duration: 1, cooldown: 5, sensitivity: 60 });
  await f.fire(15000);
  await f.fire(2000);
  await f.fire(15000);
  await started;
  assert.equal(f.monitor.session, null);
  assert.deepEqual(f.commands.map(([action]) => action), ['start', 'stop']);
  assert.equal(f.commands[1][1].failed, true);
  assert.equal(f.commands[1][1].token, f.commands[0][1].token);
  assert.match(f.panels.at(-1), /role="alert">Kamera oder Mikrofon antwortet nicht\. Andere Apps mit Kamera schließen/);
});

test('a blocked camera at start says so', async () => {
  const denied = Object.assign(Error('denied'), { name: 'NotAllowedError' });
  const f = fixture({ captures: [() => Promise.reject(denied)] });
  await f.monitor.start({ duration: 1, cooldown: 5, sensitivity: 60 });
  assert.deepEqual(f.commands.map(([action]) => action), ['start', 'stop']);
  assert.match(f.panels.at(-1), /Kamera oder Mikrofon ist gesperrt\. Bitte im Browser erlauben\./);
});

test('other failures keep the general note', async () => {
  const f = fixture({ captures: [] });
  f.monitor.send = async () => false;
  await f.monitor.start({ duration: 1, cooldown: 5, sensitivity: 60 });
  assert.match(f.panels.at(-1), /Babyphone nicht verfügbar/);
});
