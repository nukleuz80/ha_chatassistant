'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
function section(start, end) {
  const from = source.indexOf(start);
  const to = source.indexOf(end, from);
  assert.ok(from >= 0 && to > from, start);
  return source.slice(from, to);
}

const settle = () => new Promise(resolve => setImmediate(resolve));

function fixture({ sampleRate = 16000, useWorklet = false, workletFails = false } = {}) {
  const tracks = [], requests = [], packets = [], errors = [], contextOpts = [], workletEvents = [];
  const connection = new EventTarget();
  let stopped = 0, processor, workletNode;
  connection.subscribeMessage = async (update, message) => {
    requests.push(message);
    connection.update = update;
    if (connection.busy) throw { code: 'busy' };
    return async () => { stopped++; };
  };
  const mediaDevices = {
    async getUserMedia() {
      const track = Object.assign(new EventTarget(), {
        readyState: 'live', stop() { this.readyState = 'ended'; },
      });
      tracks.push(track);
      return { getTracks: () => [track], getAudioTracks: () => [track] };
    },
  };
  const hass = { user: { is_admin: true }, connection, callWS: async message => packets.push(message) };
  const context = {
    window: new EventTarget(), navigator: { mediaDevices },
    AbortController, DOMException, setTimeout, clearTimeout, btoa,
    caT: String, caToast: (_, message) => errors.push(message),
    AudioContext: class {
      constructor(opts) {
        contextOpts.push(opts);
        this.sampleRate = sampleRate;
        if (useWorklet) {
          this.audioWorklet = {
            async addModule(url) {
              workletEvents.push(['addModule', url]);
              if (workletFails) throw new Error('worklet failed');
            },
          };
        }
      }
      async resume() {}
      async close() {}
      createGain() { return { gain: { value: 1 }, connect(dest) { return dest; }, disconnect() {} }; }
      createMediaStreamSource() { return { connect() {}, disconnect() {} }; }
      createScriptProcessor() { return processor = this.createMediaStreamSource(); }
    },
    Blob,
    URL: {
      createObjectURL: () => 'blob:mock-worklet',
      revokeObjectURL: url => workletEvents.push(['revoke', url]),
    },
    AudioWorkletNode: useWorklet ? class {
      constructor(_ctx, name) {
        workletEvents.push(['node', name]);
        this.port = { onmessage: null };
        workletNode = this;
      }
      connect(dest) { return dest; }
      disconnect() {}
    } : undefined,
  };
  const { card, call, dock } = vm.runInNewContext(`
    ${section('const CA_STT_RATE =', 'class CaVad')}
    ${section('const CA_STT_WORKLET =', 'class CaSttSegment')}
    ${section('function caBytesToBase64(', 'class CaChatE2ee')}
    ${section('function caSpeakThroughCamera(', 'class CaCameraPlayer')}
    ${section('function caPlaybackSession(', 'function caDoorSign(')}
    ({
      card: {
        ${section('  _bindCameraSpeech(', '  _cameraCommand(')},
        ${section('  _pauseCameraView() {', '  _disposeCameraView() {')}
      },
      call: { ${section('  async _capture(constraints)', '  async acquireLocalStream(')} },
      dock: { ${section('  async _watchVisit(', '  _renderDoorbell()')} },
    })
  `, context);
  Object.assign(card, { _hass: hass, _stationId: 'desk' });
  dock._rt = { state: card };
  const input = {}, send = {};
  const form = { querySelector: key => key === 'input' ? input : send };
  const talk = { querySelector() { return this; }, setAttribute(key, value) { this[key] = value; } };
  const player = { _syncSound() {}, stop() {} };
  const controls = {
    '#cameraSay': form, '#cameraTalk': talk, '#cameraResume': {},
    '#cameraSound': { setAttribute() {}, querySelector() { return this; } },
    '.doorbell-media': { dataset: {}, querySelector: () => ({}) },
  };
  const root = { querySelector: key => controls[key], querySelectorAll: () => [send] };
  const view = card._cameraView = { root, camera: { id: 'yard' }, player };
  card._bindCameraSpeech(view, talk);
  return {
    call, dock, connection, tracks, mediaDevices, requests, errors, packets, input, send, talk, player,
    contextOpts, workletEvents,
    pause: () => card._pauseCameraView(),
    stopped: () => stopped,
    frame: (samples = new Float32Array(2048).fill(1)) => processor.onaudioprocess({ inputBuffer: { getChannelData: () => samples } }),
    workletFrame: (samples = new Float32Array(2048).fill(0.5)) => workletNode.port.onmessage({ data: samples }),
    submit: () => form.onsubmit({ preventDefault() {} }),
    phase: phase => connection.update({ phase }),
  };
}

test('camera microphone relays only while live and disconnect releases it once', async () => {
  const f = fixture();
  f.talk.onclick();
  await settle();
  assert.deepEqual({ ...f.requests[0] }, { type: 'chatassistant/camera_talk', station_id: 'desk', camera_id: 'yard' });
  assert.equal(f.packets.length, 0);
  f.phase('live');
  assert.equal(f.talk['aria-pressed'], 'true');
  f.frame();
  const pcm = Buffer.from(f.packets[0].pcm, 'base64');
  assert.equal(pcm.length, 4096);
  assert.equal(pcm.readInt16LE(), 32767);
  f.connection.dispatchEvent(new Event('disconnected'));
  f.phase('live');
  f.frame();
  assert.equal(f.packets.length, 1);
  assert.equal(f.tracks[0].readyState, 'ended');
  assert.equal(f.player.speaking, false);
  assert.equal(f.stopped(), 1);
  assert.equal(f.errors.length, 1);
});

test('refusal and stopping during permission cannot start a camera subscription', async () => {
  const f = fixture();
  const open = f.mediaDevices.getUserMedia;
  f.mediaDevices.getUserMedia = async () => { throw new DOMException('Denied', 'NotAllowedError'); };
  f.talk.onclick();
  await settle();
  assert.deepEqual(f.errors, ['Mikrofon nicht verfügbar']);
  let grant;
  f.mediaDevices.getUserMedia = () => new Promise(resolve => { grant = resolve; });
  f.talk.onclick();
  await assert.rejects(f.call._capture({ audio: true }), { name: 'NotReadableError' });
  f.talk.onclick();
  grant(await open());
  await settle();
  assert.equal(f.tracks[0].readyState, 'ended');
  assert.equal(f.requests.length, 0);
});

test('pausing discards a late subscription and prevents sending until resumed', async () => {
  const f = fixture();
  let resolve, update, stops = 0;
  f.connection.subscribeMessage = callback => {
    update = callback;
    return new Promise(done => { resolve = done; });
  };
  f.talk.onclick();
  await settle();
  f.pause();
  assert.equal(f.tracks[0].readyState, 'ended');
  assert.equal(f.talk.disabled, true);
  assert.equal(f.send.disabled, true);
  resolve(async () => { stops++; });
  await settle();
  update({ phase: 'live' });
  assert.equal(stops, 1);
  assert.equal(f.talk['aria-pressed'], 'false');
  f.input.value = 'Hallo';
  f.submit();
  assert.equal(f.input.value, 'Hallo');
  assert.equal(f.errors.length, 0);
});

test('busy and failed text stay editable and success preserves the next draft', async () => {
  const f = fixture();
  f.input.value = '  Hallo  ';
  f.connection.busy = true;
  f.submit();
  await settle();
  assert.deepEqual(f.errors, ['An dieser Kamera spricht gerade jemand.']);
  assert.equal(f.input.value, '  Hallo  ');
  assert.equal(f.requests[0].text, 'Hallo');
  f.connection.busy = false;
  for (const phase of ['failed', 'ended']) {
    f.submit();
    await settle();
    f.phase('live');
    assert.equal(f.player.speaking, true);
    if (phase === 'ended') f.input.value = 'Weiter';
    f.phase(phase);
    assert.equal(f.input.value, phase === 'ended' ? 'Weiter' : '  Hallo  ');
    assert.equal(f.send.disabled, false);
  }
  assert.equal(f.tracks.length, 0);
});

test('an intercom call and a camera cannot take each other’s microphone', async () => {
  const f = fixture();
  const call = await f.call._capture({ audio: true });
  f.talk.onclick();
  await settle();
  assert.equal(f.requests.length, 0);
  assert.equal(f.tracks[0].readyState, 'live');
  call.getTracks()[0].stop();
  f.talk.onclick();
  await settle();
  f.phase('live');
  await assert.rejects(f.call._capture({ audio: true }), { name: 'NotReadableError' });
  assert.equal(f.tracks[1].readyState, 'live');
  f.talk.onclick();
  assert.equal(f.tracks[1].readyState, 'ended');
  const next = await f.call._capture({ audio: true });
  next.getTracks()[0].stop();
});

test('doorbell and camera keep the first microphone in either order', async () => {
  for (const doorFirst of [true, false]) {
    const f = fixture();
    let onAir = false;
    const live = { profile_id: 'front', onAir() { onAir = true; } };
    const door = async () => {
      await f.dock._watchVisit(null, live);
      await f.connection.update({ phase: 'intercom', speaking: true });
    };
    if (doorFirst) await door();
    f.talk.onclick();
    await settle();
    if (!doorFirst) {
      f.phase('live');
      await door();
    }
    assert.equal(onAir, doorFirst);
    assert.equal(f.tracks.length, 1);
    assert.equal(f.tracks[0].readyState, 'live');
    if (doorFirst) live.dispose();
    else f.talk.onclick();
    assert.equal(f.tracks[0].readyState, 'ended');
  }
});

test('camera microphone uses native sample rate with AudioWorklet and ScriptProcessor fallback', async () => {
  const worklet = fixture({ sampleRate: 48000, useWorklet: true });
  worklet.talk.onclick();
  await settle();
  assert.equal(worklet.contextOpts[0], undefined);
  worklet.phase('live');
  worklet.workletFrame(new Float32Array(6144).fill(0.5));
  assert.equal(worklet.packets.length, 1);
  assert.equal(Buffer.from(worklet.packets[0].pcm, 'base64').length, 4096);
  assert.deepEqual(worklet.workletEvents, [
    ['addModule', 'blob:mock-worklet'],
    ['revoke', 'blob:mock-worklet'],
    ['node', 'ca-stt-tap'],
  ]);
  worklet.talk.onclick();

  const fallback = fixture({ sampleRate: 48000, useWorklet: true, workletFails: true });
  fallback.talk.onclick();
  await settle();
  fallback.phase('live');
  fallback.frame(new Float32Array(6144).fill(0.25));
  assert.equal(fallback.packets.length, 1);
  assert.equal(Buffer.from(fallback.packets[0].pcm, 'base64').length, 4096);
  fallback.talk.onclick();
});

test('camera speech setup timer leaves 5 s margin beyond 30 s backend setup limit', () => {
  const fnSource = section('function caSpeakThroughCamera(', 'class CaCameraPlayer');
  assert.match(fnSource, /setTimeout\(\(\)\s*=>\s*finish\(true,\s*reason\),\s*35000\)/);
});
