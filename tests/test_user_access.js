'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const script = new vm.Script(`${source}
this.Card = ChatAssistantCard; this.Runtime = ChatAssistantRuntime; this.access = caAccess; this.may = caMay;`);

function page(storage = new Map()) {
  const context = {
    customElements: { get: () => true }, HTMLElement: class {}, navigator: {},
    URLSearchParams, setTimeout, clearTimeout,
  };
  script.runInNewContext(context);
  context.window = {
    location: { search: '', pathname: '/' },
    localStorage: { getItem: (key) => storage.get(key) ?? null, setItem: (k, v) => storage.set(k, v) },
  };
  return context;
}

function card(context, areas, user = { id: 'kid' }) {
  const hass = { user };
  if (areas !== undefined) context.access.set(hass, areas);
  const item = Object.create(context.Card.prototype);
  return Object.assign(item, {
    _rt: { state: {}, cameras: [{ id: 'bell', name: 'Door' }], xploraAvailable: true, dock: { _doorbellEvents: new Map() } },
    _config: {}, _hass: hass, _currentTab: 'stations', _stationId: 'st_kid', _transcripts: [{ filename: 'a' }],
    _messengerAvailable: true, _messengerTabs: [{ key: 'telegram', name: 'Telegram' }], _roomId: 'room',
    _stations: ['a', 'b', 'c'].map((id) => ({ station_id: id, name: id, status: 'idle', online: true, public_key: {} })),
    _unseenTranscriptCount: () => 0, _phoneMissedCount: () => 0, _xploraUnreadCount: () => 0,
    _phoneEnabled: () => true, _roomFriends: () => [], _babyStartTileHtml: () => '', _babyLive: () => new Map(), _babyLiveHtml: () => '', _babyReviewsHtml: () => '', _txItemHtml: () => 'PROTOCOL',
    _selfVersionNote: () => '', _roomVersionCompat: () => null, _stationVersionCompat: () => null,
    _isContactMuted: () => false, _statsBackendOn: () => true,
  });
}

const tabs = (item) => [...item._defaultTabs()].map((tab) => tab.id);
const all = ['stations', 'phone', 'transcripts', 'history', 'stats', 'chat:telegram', 'xplora', 'cam:bell'];

test('each area shows only its own tabs, administrators and others see everything', () => {
  const context = page();
  for (const [areas, expected] of [
    [null, all],
    [['chat', 'xplora'], ['stations', 'xplora']],
    [['calls'], ['stations']], [['babyphone'], ['stations']], [['phone'], ['phone']],
    [['cameras'], ['cam:bell']], [['history'], ['transcripts', 'history', 'stats']],
    [['messenger'], ['chat:telegram']], [[], []],
  ]) assert.deepEqual(tabs(card(context, areas)), expected, String(areas));
  assert.deepEqual(tabs(card(context, [], { id: 'boss', is_admin: true })).filter((id) => id !== 'automations'), all);
});

test('the start tab has only the allowed tiles and buttons', () => {
  const context = page();
  const html = (areas) => { const item = card(context, areas); return item._startTabHtml(item._stations); };
  const chat = html(['chat']);
  assert.match(chat, /data-chat="a"/);
  for (const hidden of [/data-audio=/, /data-video=/, /btnBabyphone/, /btnJoinHauskonferenz/, /btnBroadcastCall/, /btnAddFriend/, /room_partner/, /PROTOCOL/]) {
    assert.doesNotMatch(chat, hidden);
  }
  const calls = html(['calls']);
  for (const shown of [/data-audio="a"/, /btnJoinHauskonferenz/, /btnBroadcastCall/, /btnAddFriend/]) assert.match(calls, shown);
  assert.doesNotMatch(calls, /data-chat=/);
  const baby = html(['babyphone']);
  assert.match(baby, /id="btnBabyphone"/);
  assert.doesNotMatch(baby, /data-(audio|chat)=|ca-section-title/);
  assert.match(html(null), /PROTOCOL/);
});

test('no call or chat button for a station whose user may not use it', () => {
  const item = card(page(), null);
  item._stations[0].accepts_calls = false;
  item._stations[1].accepts_chat = false;
  const html = item._startTabHtml(item._stations);
  assert.doesNotMatch(html, /data-(audio|video)="a"/);
  assert.match(html, /data-chat="a"/);
  assert.match(html, /data-audio="b"/);
  assert.doesNotMatch(html, /data-chat="b"/);
});

test('nothing blocked flashes up while loading, the next visit knows the areas at once', () => {
  const storage = new Map();
  const first = card(page(storage));
  const waiting = first._homeHtml([], []);
  assert.doesNotMatch(waiting, /data-home-tab/);
  assert.equal(first._currentTab, 'stations');
  card(page(storage), ['xplora']);
  assert.deepEqual(tabs(card(page(storage))), ['xplora']);
  assert.deepEqual(tabs(card(page(new Map([['chatassistant_areas_kid', 'broken']])))), []);
});

test('with nothing allowed only the settings of the device remain, a link opens nothing', () => {
  const context = page();
  context.window.location.search = '?ca_tab=history';
  const item = card(context, []);
  item._isPreviewMode = () => false;
  item._settingsTabHtml = () => 'SETTINGS';
  assert.match(item._homeHtml([], []), /SETTINGS/);
  assert.equal(item._currentTab, 'settings');
  delete item._settingsTabHtml;
  Object.assign(item, { _escape: String, _presenceIcon: () => '', _presenceLabel: () => '', _navSummary: () => '', _myAddressesHtml: () => '', _stationState: () => ({}) });
  const settings = [...item._settingsTabHtml([]).matchAll(/data-set-tab="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(settings, ['device', 'calls', 'privacy']);
  assert.deepEqual([...item._globalRingOptions()].filter((option) => option[2]).length, 0);
});

test('a change ends the services of the card and starts them again', () => {
  const context = page();
  const events = [];
  const log = (name) => () => { events.push(name); };
  const runtime = Object.assign(Object.create(context.Runtime.prototype), {
    state: { _hass: { user: { id: 'kid' } }, _transcripts: [1], _roomClient: { disconnect: log('room') } },
    cameras: [{ id: 'bell' }], _cameraListRequest: 0, tabs: null, dock: { closeDoorbell: log('doorbell') },
    engine: { _phoneStop: log('phone'), _stopMessenger: log('messenger'), _loadStationUi: log('load') },
    uiCards: () => [], syncModuleNeeds: () => {}, broadcastUi: (method) => events.push(method),
  });
  runtime.setAreas(['xplora']);
  assert.deepEqual(events, ['phone', 'messenger', 'doorbell', '_leaveDirectChat', 'room', '_syncCameraTabs', 'load', '_updateView']);
  assert.deepEqual([runtime.cameras.length, runtime.state._transcripts.length], [0, 0]);
  events.length = 0;
  runtime.setAreas(['xplora']);
  assert.deepEqual(events, []);
  runtime.setAreas(null);
  assert.deepEqual(events, ['load', '_updateView']);
});
