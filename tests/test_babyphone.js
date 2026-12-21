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
  const ctx = { clearInterval, clearTimeout, window: new EventTarget(), crypto: globalThis.crypto, ...globals };
  vm.runInNewContext(code + '\nObject.assign(this, { CaNoiseDetector, CaBabyphone });', ctx);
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
