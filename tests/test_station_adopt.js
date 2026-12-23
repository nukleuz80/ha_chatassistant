'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const section = (from, to) => source.slice(source.indexOf(from), source.indexOf(to, source.indexOf(from)));
const code = section('function safeGetStorage(', 'function caVoiceQualityKey(') +
  section('function caExistingStationId(', 'function caGlobalReachability(') +
  section('class SignalingClient {', '// ==========================================');

function storage(values = {}) {
  const store = { ...values };
  Object.defineProperties(store, {
    getItem: { value: key => Object.hasOwn(store, key) ? store[key] : null },
    setItem: { value: (key, value) => { store[key] = String(value); } },
    removeItem: { value: key => { delete store[key]; } },
  });
  return store;
}

function open(local, session = storage(), adopt = 'st_old') {
  const requests = [], events = [];
  let reloads = 0;
  const window = { localStorage: local, sessionStorage: session, location: { reload() { reloads++; } } };
  const context = { window, console: { log() {}, error() {}, debug() {} }, CA_VERSION: 'test', CA_PROTOCOL: 1, setTimeout() {} };
  vm.runInNewContext(code + '\nthis.SignalingClient = SignalingClient;', context);
  const hass = { connection: {
    async sendMessagePromise(request) {
      requests.push(request);
      if (request.type === 'chatassistant/register' && request.adopt) return { success: true, adopt };
      return { success: true, conferences: [] };
    },
    async subscribeMessage() { return () => {}; },
    addEventListener() {},
  } };
  const client = new context.SignalingClient(hass, 'st_new', 'iPhone', event => events.push(event));
  return { client, requests, events, reloads: () => reloads };
}

test('a device takes its known id over once, with its settings', async () => {
  const local = storage({
    chatassistant_station_id: 'st_new', chatassistant_dnd_st_new: 'true',
    chatassistant_babyphone_st_new_night: 'new', chatassistant_babyphone_st_old_night: 'old', other: 'kept',
  });
  const session = storage();
  const first = open(local, session);
  assert.equal(await first.client.init(), false);
  assert.equal(first.reloads(), 1);
  assert.deepEqual(first.events, [], 'nothing starts under the discarded id');
  assert.deepEqual({ ...local }, {
    chatassistant_station_id: 'st_old', chatassistant_dnd_st_old: 'true',
    chatassistant_babyphone_st_old_night: 'old', other: 'kept',
  });
  local.setItem('chatassistant_station_id', 'st_new'); // something forces the other id again
  const second = open(local, session);
  assert.equal(await second.client.init(), true);
  assert.equal(second.requests[0].adopt, undefined);
  assert.equal(second.reloads(), 0, 'never a reload loop');
});

test('a fixed id in the card setup and blocked storage are left alone', async () => {
  const fixed = open(storage({ chatassistant_station_id: 'st_new' }));
  fixed.client.pinned = true;
  assert.equal(await fixed.client.init(), true);
  assert.equal(fixed.requests[0].adopt, undefined);
  const empty = open(storage()); // private mode without lasting storage
  assert.equal(await empty.client.init(), true);
  assert.equal(empty.requests[0].adopt, undefined);
});
