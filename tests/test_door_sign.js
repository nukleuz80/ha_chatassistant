import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const url = new URL('../custom_components/chatassistant/cards/door-sign.mjs', import.meta.url);
const source = readFileSync(url, 'utf8');
const { TEXTS, DoorSignCalls, connectionConfig } = await import(url);

test('QR doorbell texts exist in both languages', () => {
  assert.deepEqual(Object.keys(TEXTS.de), Object.keys(TEXTS.en));
  assert.doesNotMatch(Object.values(TEXTS.de).join(' '), /\b(Sie|Ihre?)\b/);
  for (const key of source.matchAll(/\bt\.([a-zA-Z0-9]+)/g)) assert.ok(TEXTS.de[key[1]], key[1]);
});

test('with a TURN server the station only connects through it', () => {
  const servers = [{ urls: 'turn:turn.example' }];
  assert.deepEqual(connectionConfig({ ice_servers: servers, relay_only: true }), { iceServers: servers, iceTransportPolicy: 'relay' });
  assert.equal(connectionConfig({ ice_servers: servers, relay_only: false }).iceTransportPolicy, 'all');
  assert.equal(source.match(/new RTCPeerConnection\(/g).length, 1);
  assert.match(source, /new RTCPeerConnection\(connectionConfig\(accepted\)\)/);
});

test('visitor texts never become markup and no door can be opened', () => {
  assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|outerHTML|document\.write/);
  assert.doesNotMatch(source, /unlock|callService/i);
});

function calls(blocked = false) {
  const log = [];
  const door = new DoorSignCalls({
    hass: () => ({ callWS: async (msg) => { log.push(msg.action); } }),
    stationId: () => 'tablet', german: () => true, blocked: () => blocked,
    ring: (on) => log.push(on ? 'ring' : 'quiet'), media: async () => null,
  });
  door.render = () => {};
  return { door, log };
}
const event = (action, id = 'a') => ({ event_type: 'door_sign', action, visit_id: id, name: 'Door', media: 'audio' });

test('a busy device ignores the ring and foreign events change nothing', () => {
  const busy = calls(true);
  busy.door.handle(event('ringing'));
  assert.equal(busy.door.visit, null);
  assert.deepEqual(busy.log, []);
  const { door } = calls();
  door.handle(event('ringing'));
  door.handle(event('ended', 'b'));
  door.handle(event('ringing', 'b'));
  assert.equal(door.visit.id, 'a');
  assert.equal(door.active, false);
});

test('ringing stops when it is over, declined or answered elsewhere', () => {
  for (const action of ['ended', 'stopped', 'claimed']) {
    const { door, log } = calls();
    door.handle(event('ringing'));
    door.handle(event(action));
    assert.equal(door.visit, null);
    assert.deepEqual(log, ['ring', 'quiet']);
  }
  const { door, log } = calls();
  door.handle(event('ringing'));
  door.decline();
  assert.deepEqual(log, ['ring', 'end', 'quiet']);
});

test('a ring ends by itself when the end never arrives', (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const { door, log } = calls();
  door.handle({ ...event('ringing'), seconds: 60 });
  t.mock.timers.tick(59999);
  assert.equal(door.visit.id, 'a');
  t.mock.timers.tick(1);
  assert.equal(door.visit, null);
  assert.deepEqual(log, ['ring', 'quiet']);
  // A call that was answered goes on, and so does the next ring.
  door.handle({ ...event('ringing', 'b'), seconds: 60 });
  door.send = () => new Promise(() => {});
  void door.accept(false);
  t.mock.timers.tick(120000);
  assert.equal(door.active, true);
  assert.equal(door.visit.id, 'b');
  door.close();
});

test('back online, only visits the server still knows ring on', () => {
  const sync = (...visits) => ({ event_type: 'door_sign', action: 'sync', visits });
  const { door, log } = calls();
  door.handle(sync());
  door.handle(event('ringing'));
  door.handle(sync('a'));
  assert.equal(door.visit.id, 'a');
  door.handle(sync('b'));
  assert.equal(door.visit, null);
  assert.deepEqual(log, ['ring', 'quiet']);
  door.handle(event('ringing', 'b'));
  door.visit.accepted = true;
  door.handle(sync());
  door.handle({ ...event('ringing', 'c'), seconds: 60 });
  assert.equal(door.visit.id, 'b');
  door.close();
});

test('a second device that was too late says so', async () => {
  const { door } = calls();
  door.send = async () => { throw Object.assign(new Error(), { code: 'gone' }); };
  door.handle(event('ringing'));
  await door.accept(false);
  assert.equal(door.visit.status, TEXTS.de.taken);
  door.close();
});

test('the notice of the last visit does not swallow the next ring', () => {
  const { door, log } = calls();
  door.handle(event('ringing'));
  door.visit.accepted = true;
  door.handle(event('ended'));
  assert.equal(door.visit.finished, true);
  door.handle(event('ringing', 'b'));
  assert.equal(door.visit.id, 'b');
  assert.equal(log.at(-1), 'ring');
  door.close();
});

test('events during slow loading keep their order', async () => {
  const card = readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
  const method = card.slice(card.indexOf('  async handleDoorSign('), card.indexOf('  transferDoorbellToCamera('));
  for (const action of ['stopped', 'claimed', 'ended']) {
    let loaded;
    let loads = 0;
    const slow = new Promise((resolve) => { loaded = resolve; });
    const runtime = vm.runInNewContext(`({${method}})`, {
      caDoorSign: () => { loads += 1; return slow; }, caIsGerman: () => true, caDoorSignMedia: null, console,
    });
    const rings = [];
    Object.assign(runtime, {
      state: { _audioSynth: { stop: () => rings.push(false) } },
      engine: { _initCallModules() {}, _playIncomingRing: () => rings.push(true) },
      hasActiveSession: () => false, allowsIncoming: () => true,
    });
    // Without a ring nothing is loaded
    await runtime.handleDoorSign(event(action));
    assert.equal(loads, 0);
    const events = [runtime.handleDoorSign(event('ringing')), runtime.handleDoorSign(event(action))];
    class Calls extends DoorSignCalls { render() {} }
    loaded({ DoorSignCalls: Calls });
    await Promise.all(events);
    assert.equal(loads, 1);
    assert.equal(runtime.doorSign.visit, null);
    assert.deepEqual(rings, [true, false]);
  }
});

test('after a lost connection the station says that it still talks to the visitor', async () => {
  const card = readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
  const start = card.indexOf('  _startStation() {');
  const method = card.slice(start, card.indexOf('\n  }\n', start) + 4);
  let active;
  class SignalingClient {
    constructor(...args) { [active] = args.filter((arg, index) => index === 5); }
    init() { return Promise.resolve(true); }
  }
  const station = vm.runInNewContext(`({${method}})`, { SignalingClient, console });
  Object.assign(station, {
    _chatCrypto: { publicKey: () => Promise.resolve(null) },
    _rt: { hasActiveSession: () => false, doorSign: null },
  });
  await station._startStation();
  assert.equal(active(), false);
  station._rt.doorSign = { active: true };
  assert.equal(active(), true);
});
