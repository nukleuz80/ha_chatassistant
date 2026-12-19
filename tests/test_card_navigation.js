'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const script = new vm.Script(source + '\nthis.Card = ChatAssistantCard;');

function fixture({ storage = new Map(), callWS, user = 'one' } = {}) {
  const context = {
    customElements: { get: () => true }, HTMLElement: class {}, navigator: {},
    URLSearchParams, setTimeout, clearTimeout,
  };
  script.runInNewContext(context);
  context.window = {
    location: { search: '' },
    localStorage: { getItem: (key) => storage.get(key), setItem: (k, v) => storage.set(k, v) },
  };
  const card = Object.create(context.Card.prototype);
  Object.assign(card, {
    _rt: { state: {}, cameras: [{ id: 'bell', name: 'Door' }], dock: { _doorbellEvents: new Map() } },
    _hass: { user: { id: user }, callWS }, _currentTab: 'stations',
    _unseenTranscriptCount: () => 0, _phoneMissedCount: () => 0,
    _phoneEnabled: () => true, _xploraTabAvailable: () => false,
  });
  return { card, context };
}

const ids = (card) => [...card._homeTabs().matchAll(/data-home-tab="([^"]+)"/g)].map((m) => m[1]);

test('new tabs keep their slots, removed and duplicate IDs are ignored, settings stays last', () => {
  const { card } = fixture();
  card._saveNavigation(['settings', 'history', 'gone', 'history', 'stations', 'transcripts'], ['settings']);
  assert.deepEqual(ids(card), ['history', 'phone', 'stations', 'transcripts', 'cam:bell', 'settings']);
  card._phoneEnabled = () => false;
  assert.deepEqual(ids(card), ['history', 'stations', 'transcripts', 'cam:bell', 'settings']);
  card._saveNavigation([], ids(card));
  assert.deepEqual(ids(card), ['stations', 'settings']);
});

test('hidden tabs return temporarily for missed calls, unread messages and doorbell events', () => {
  const { card } = fixture();
  card._messengerAvailable = true;
  card._messengerTabs = [{ key: 'demo', name: 'Test' }];
  const hidden = ['phone', 'transcripts', 'chat:demo', 'cam:bell'];
  card._saveNavigation([], hidden);
  assert.deepEqual(ids(card), ['stations', 'history', 'settings']);
  card._rt.dock._doorbellEvents.set('bell', {});
  card._messengerUnread = { demo: 1 };
  card._phoneMissedCount = card._unseenTranscriptCount = () => 2;
  assert.equal(card._homeTabs().match(/ca-temporary/g).length, 4);
  card._rt.dock._doorbellEvents.clear();
  card._messengerUnread = {};
  card._phoneMissedCount = card._unseenTranscriptCount = () => 0;
  assert.deepEqual(ids(card), ['stations', 'history', 'settings']);
  assert.deepEqual([...card._navigation().hidden], hidden);
});

test('a deep link opens a hidden tab once and leaves the saved preference intact', () => {
  const { card, context } = fixture();
  card._saveNavigation([], ['history']);
  card._loadCallLog = () => {};
  card._historyTabHtml = card._startTabHtml = () => '';
  context.window.location.search = '?ca_tab=history';
  assert.match(card._homeHtml([], []), /ca-temporary active/);
  assert.equal(card._currentTab, 'history');
  card._currentTab = 'stations';
  context.window.location.search = '';
  assert.doesNotMatch(card._homeHtml([], []), /data-home-tab="history"/);
});

test('profile uses HA user data and serializes writes', async () => {
  const requests = [];
  const { card } = fixture({ callWS: async (request) => {
    requests.push(request);
    return { value: { order: ['history', 'stations'], hidden: ['phone'] } };
  } });
  const state = card._navProfile();
  await state.ready;
  assert.deepEqual(ids(card), ['history', 'transcripts', 'stations', 'cam:bell', 'settings']);
  card._saveNavigation(['stations', 'history'], ['transcripts']);
  card._saveNavigation([], []);
  await state.pending;
  assert.deepEqual(JSON.parse(JSON.stringify(requests)), [
    { type: 'frontend/get_user_data', key: 'chatassistant_nav' },
    { type: 'frontend/set_user_data', key: 'chatassistant_nav',
      value: { order: ['stations', 'history'], hidden: ['transcripts'] } },
    { type: 'frontend/set_user_data', key: 'chatassistant_nav', value: { order: [], hidden: [] } },
  ]);
});

test('offline changes are local to the user and survive a stale response', async () => {
  const storage = new Map();
  const { card } = fixture({ storage });
  card._saveNavigation([], ['history']);
  await card._navProfile().pending;
  assert.ok(!ids(fixture({ storage }).card).includes('history'));
  assert.ok(ids(fixture({ storage, user: 'two' }).card).includes('history'));
  let resolve;
  const online = fixture({ storage, callWS: ({ type }) => type === 'frontend/get_user_data'
    ? new Promise((done) => { resolve = done; }) : Promise.resolve() }).card;
  const state = online._navProfile();
  online._saveNavigation([], ['phone']);
  resolve({ value: { order: [], hidden: [] } });
  await state.ready;
  assert.ok(!ids(online).includes('phone'));
});

test('keyboard moves retain focus, announce position and enforce visibility limits', () => {
  const { card } = fixture();
  let focus;
  const live = {};
  const rows = () => card._navigation().tabs.map(({ id }) => ({
    dataset: { navId: id }, querySelector: () => ({ focus() { focus = id; } }),
  }));
  const editor = { querySelector: () => live, querySelectorAll: rows };
  card._bindNavSettings({ querySelector: () => editor });
  const target = { closest: (selector) => selector === '[data-nav]' ? target : rows().find((row) => row.dataset.navId === 'phone'),
    dataset: { nav: 'toggle' } };
  const move = (key) => editor.onkeydown({ key, target, preventDefault() {} });
  move('ArrowUp');
  assert.equal(ids(card)[0], 'phone');
  assert.match(live.textContent, /Position 1 von 5/);
  assert.equal(focus, 'phone');
  move('ArrowDown');
  assert.equal(ids(card)[1], 'phone');
  card._currentTab = 'settings';
  card._saveNavigation([], ['stations', 'history', 'transcripts', 'cam:bell']);
  editor.onclick({ target });
  assert.deepEqual(ids(card), ['phone', 'settings']);
  target.dataset.nav = 'reset';
  editor.onclick({ target });
  assert.equal(ids(card).length, 6);
});

test('existing camera and stats choices are defaults until the user resets navigation', () => {
  const storage = new Map();
  const { card } = fixture({ storage });
  card._callLog = { enabled: true };
  card._showStatsTab = false;
  storage.set(card._cameraVisibilityKey(card._rt.cameras[0]), '1');
  assert.ok(!ids(card).includes('stats'));
  assert.ok(!ids(card).includes('cam:bell'));
  card._saveNavigation([], []);
  assert.ok(ids(card).includes('stats'));
  assert.ok(ids(card).includes('cam:bell'));
});

test('hidden start tab falls back to the first visible tab and a late Xplora grant keeps its slot', () => {
  const { card } = fixture();
  card._saveNavigation(['history', 'stations'], ['stations', 'xplora']);
  card._historyTabHtml = () => '';
  card._loadCallLog = () => {};
  assert.doesNotMatch(card._homeHtml([], []), /data-home-tab="stations"/);
  assert.equal(card._currentTab, 'history');
  card._xploraTabAvailable = () => true;
  card._xploraUnreadCount = () => 1;
  assert.deepEqual(ids(card), ['history', 'phone', 'transcripts', 'xplora', 'cam:bell', 'settings']);
  card._xploraUnreadCount = () => 0;
  assert.ok(!ids(card).includes('xplora'));
});
