'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const code = source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));
const options = { sensitivity: 60, duration: 1, cooldown: 60 };

// Real worker protocol with a simulated clock. What the classifier hears
// depends on whether the music is audible and whether the baby cries.
async function nursery({ musicScore = 0.6, playing = true, worker: responds = true, opts = {} } = {}) {
  let time = 0, worker, timers = [];
  const alarms = [], dismissed = [], modes = [];
  const music = { active: playing, quiet: false, hushes: 0,
    hush() { this.quiet = true; this.hushes++; }, release() { this.quiet = false; } };
  const ctx = {
    performance: { now: () => time }, CA_VERSION: 'test',
    setTimeout(fn, ms) { const t = { fn, at: time + ms }; timers.push(t); return t; },
    clearTimeout(t) { timers = timers.filter(x => x !== t); },
    Worker: class { constructor() { worker = this; } postMessage(data) { this.last = data; } terminate() {} },
    AudioWorkletNode: class { constructor() { this.port = { close() {} }; } connect() {} disconnect() {} },
  };
  vm.runInNewContext(code + '\nObject.assign(this, { CaCryMonitor, CaMusicCheck, CaNoiseDetector });', ctx);
  const session = { saver: { music }, context: { state: 'running', audioWorklet: { addModule() {} } },
    input: { connect() {}, disconnect() {} } };
  const check = session.check = new ctx.CaMusicCheck(session, e => alarms.push({ time, ...e }), e => dismissed.push(e));
  const monitor = new ctx.CaCryMonitor(session, { ...options, ...opts }, (...args) => check.hear(...args), m => modes.push(m));
  await monitor.start();
  worker.onmessage({ data: { ready: true } });
  const advance = to => {
    time = to;
    for (const t of timers.filter(x => x.at <= to)) { timers = timers.filter(x => x !== t); t.fn(); }
  };
  function run(seconds, { cry = 0, room = 0.0005 } = {}) {
    for (let i = 0; i < 2 * seconds; i++) {
      advance(time + 500);
      const leak = music.active && !music.quiet;
      monitor.window(Float32Array.of(cry ? 0.1 : leak ? 0.05 : room));
      if (monitor.busy && (responds || !music.quiet)) worker.onmessage({ data: { score: Math.max(cry, leak ? musicScore : 0) } });
    }
  }
  return { ctx, run, music, alarms, dismissed, monitor, check, modes, advance, now: () => time };
}

test('music that sounds like crying never alarms and is interrupted rarely', async () => {
  const room = await nursery();
  room.run(600);
  assert.equal(room.alarms.length, 0);
  assert.equal(room.music.quiet, false, 'the music comes back');
  assert.ok(room.dismissed.length > 0);
  // Ten minutes of the worst song: at most one pause of 4 s every 30 s.
  assert.ok(room.music.hushes <= 20, String(room.music.hushes));
});

test('crying over the music alarms within seconds and keeps reporting', async () => {
  const room = await nursery({ musicScore: 0 });
  room.run(20);
  assert.equal(room.music.hushes, 0, 'harmless music plays undisturbed');
  const start = room.now();
  room.run(20, { cry: 0.5 });
  assert.ok(room.alarms[0].time - start <= 4000, String(room.alarms[0].time - start));
  assert.ok(room.alarms.length > 3, 'presence is renewed');
  assert.equal(room.music.hushes, 1);
  assert.equal(room.dismissed.length, 0);
});

test('a baby waking up during cry-like music is found, at the latest after the pause limit', async () => {
  for (const cry of [0.35, 0.6, 0.95]) {
    const room = await nursery();
    room.run(181);
    const start = room.now();
    room.run(60, { cry });
    assert.ok(room.alarms.length, 'no alarm for ' + cry);
    const delay = room.alarms[0].time - start;
    assert.ok(delay <= 36000, `${cry}: ${delay}`);
    if (cry === 0.95) assert.ok(delay <= 6000, 'clearly stronger: ' + delay);
  }
});

test('without music, or without any answer in the pause, nothing holds back an alarm', async () => {
  const silent = await nursery({ playing: false });
  silent.run(3, { cry: 0.5 });
  assert.equal(silent.music.hushes, 0);
  assert.ok(silent.alarms[0].time <= 2500);

  const stuck = await nursery({ worker: false });
  stuck.run(12, { cry: 0.5 }); // the classifier hangs once it is quiet
  assert.ok(stuck.alarms[0]?.time <= 6500);
  assert.equal(stuck.dismissed.length, 0);
});

test('the room level is learned without the music, so quiet crying passes the gate', async () => {
  const room = await nursery({ musicScore: 0 });
  room.run(60);
  assert.equal(room.monitor.detect.levels.length, 0);
  room.music.active = false;
  room.run(30);
  assert.equal(room.monitor.detect.levels, null);
  assert.ok(room.monitor.detect.threshold < 0.0011);
});

test('other sounds are checked with their own classes', async () => {
  const room = await nursery({ opts: { detect: ['baby', 'dog'], profiles: {} } });
  const { check, music, alarms } = room;
  check.playing(room.now());
  let rearmed = 0;
  check.hear({ trigger: 'yamnet', profile: 'dog', score: 0.5 }, 0.5, () => rearmed++);
  room.advance(2000);
  room.monitor.sentAt = 2000;
  room.monitor.listen({ score: 0.9, scores: { 70: 0.05 } });
  assert.equal(alarms.length, 0, 'crying does not confirm a dog');
  room.monitor.listen({ score: 0, scores: { 70: 0.6 } });
  assert.equal(alarms[0].profile, 'dog');
  assert.equal(music.quiet, false);
  assert.equal(rearmed, 0);
});

test('the volume alarm ignores steady noise from the device and hears the room in the pause', async () => {
  for (const cry of [false, true]) {
    const { ctx, check, music, alarms, dismissed, advance, now } = await nursery();
    const detector = new ctx.CaNoiseDetector(options);
    for (let i = 0; i < 300; i++) {
      advance(now() + 100);
      check.playing();
      const samples = Float32Array.of(cry || !music.quiet ? 0.1 : 0.0005);
      const heard = detector.sample(samples, now());
      check.window(now() - 100, key => key === 'level' ? detector.loud(samples) : undefined, 3);
      if (heard) check.hear({ trigger: 'level' }, detector.rms(samples), () => { detector.next = 0; });
    }
    assert.equal(alarms.length > 0, cry);
    assert.equal(dismissed.length > 0, !cry);
    assert.ok(music.hushes <= 3, String(music.hushes));
  }
});

test('closing during a check leaves no late alarm', async () => {
  const room = await nursery();
  room.run(2);
  assert.equal(room.music.hushes, 1);
  room.check.close();
  room.monitor.close();
  room.advance(60000);
  assert.equal(room.alarms.length + room.dismissed.length, 0);
});

test('the voice from a dream jar counts as own sound: it pauses for a check, and crying still alarms', async () => {
  const room = await nursery({ playing: false });
  const jars = { active: true, quiet: false, pauses: 0, hush() { this.quiet = true; this.pauses++; }, release() { this.quiet = false; } };
  room.check.session.saver.jars = jars;
  delete room.music.hush; // an external speaker cannot pause
  room.run(4, { cry: 0.9 });
  assert.equal(jars.pauses, 1);
  assert.equal(jars.quiet, false, 'the voice comes back');
  assert.ok(room.alarms.length, 'crying in the pause alarms');
  assert.ok(room.alarms[0].time <= 6500, String(room.alarms[0].time));
});
