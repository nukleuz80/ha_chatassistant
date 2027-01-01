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
  const adopted = [];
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
  client.onAdopt = (id) => adopted.push(id);
  return { client, requests, events, adopted, reloads: () => reloads };
}

test('a device takes its known id over once, with its settings', async () => {
  const local = storage({
    chatassistant_station_id: 'st_new', chatassistant_dnd_st_new: 'true',
    chatassistant_babyphone_st_new_night: 'new', chatassistant_babyphone_st_old_night: 'old', other: 'kept',
  });
  const session = storage();
  const first = open(local, session);
  assert.equal(await first.client.init(), false);
  assert.deepEqual(first.adopted, ['st_old']);
  assert.equal(first.reloads(), 0, 'the page may hold unsaved work');
  assert.deepEqual(first.events, [], 'nothing starts under the discarded id');
  assert.deepEqual({ ...local }, {
    chatassistant_station_id: 'st_old', chatassistant_dnd_st_old: 'true',
    chatassistant_babyphone_st_old_night: 'old', other: 'kept',
  });
  local.setItem('chatassistant_station_id', 'st_new'); // something forces the other id again
  const second = open(local, session);
  assert.equal(await second.client.init(), true);
  assert.equal(second.requests[0].adopt, undefined);
  assert.deepEqual(second.adopted, [], 'never a loop');
});

test('adoption moves only keys for the exact station and leaves account IDs intact', async () => {
  const local = storage({
    chatassistant_station_id: 'st_new',
    'chatassistant_chatkey:st_new:st_new': 'own',
    'chatassistant_chatkeys_former:demo:st_new': 'former',
    'chatassistant_chatkey_claim:st_new': 'demo',
    'chatassistant_chatkey:demo:st_new_other': 'other',
  });
  await open(local).client.init();
  assert.deepEqual({ ...local }, {
    chatassistant_station_id: 'st_old',
    'chatassistant_chatkey:st_new:st_old': 'own',
    'chatassistant_chatkeys_former:demo:st_old': 'former',
    'chatassistant_chatkey_claim:st_old': 'demo',
    'chatassistant_chatkey:demo:st_new_other': 'other',
  });
});

test('a device that cannot store the known id keeps working under its own', async () => {
  const saved = storage({ chatassistant_station_id: 'st_new' });
  const local = { getItem: saved.getItem, setItem() { throw new Error('full'); }, removeItem() {} };
  const page = open(local);
  assert.equal(await page.client.init(), true);
  assert.deepEqual(page.requests.filter(r => r.type === 'chatassistant/register').map(r => Boolean(r.adopt)), [true, false]);
  assert.deepEqual(page.adopted, []);
});

test('the runtime restarts the station under the known id without a reload', async () => {
  const runtime = source.slice(source.indexOf('  adoptStation(stationId) {'), source.indexOf('  stationTabsUnavailable('));
  const log = [];
  const context = { safeGetStorage: (key) => ({ chatassistant_dnd_st_old: 'true' })[key] ?? '',
    CaChatE2ee: class { constructor(id, account) { this.id = id; this.account = account; } } };
  vm.runInNewContext(`this.Runtime = class { ${runtime} };`, context);
  const rt = Object.assign(new context.Runtime(), {
    tabs: { stop: () => log.push('tabs') }, state: { _stationId: 'st_new', _hass: { user: { id: 'demo' } } },
    engine: { _armDndTimer() {}, async _stopStation() { log.push('stop'); throw new Error('offline'); } },
    updateStationTabs: () => log.push('start'), broadcastUi: () => log.push('view'),
  });
  await rt.adoptStation('st_old');
  assert.deepEqual(log, ['tabs', 'stop', 'start', 'view']);
  assert.equal(rt.state._stationId, 'st_old');
  assert.equal(rt.state._isDnd, true);
  assert.equal(rt.state._chatCrypto.id, 'st_old');
  assert.equal(rt.state._chatCrypto.account, 'demo');
  assert.equal(rt.tabs, null);
});

test('no page reload without a click', () => {
  const calls = source.split('\n').filter(line => line.includes('location.reload()'));
  assert.equal(calls.length, 2);
  for (const line of calls) assert.match(line, /onclick = \(\) =>|action: \(\) =>/);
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
