'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const script = new vm.Script(`${source}\nthis.Card = ChatAssistantCard; this.access = caAccess; this.Messenger = ChatAssistantMessenger;`);

function fixture(keys = ['whatsapp', 'telegram', 'signal']) {
  const storage = new Map();
  const context = {
    customElements: { get: () => true }, HTMLElement: class {}, navigator: {}, URLSearchParams, setTimeout, clearTimeout,
  };
  script.runInNewContext(context);
  context.window = {
    location: { search: '' },
    localStorage: { getItem: (key) => storage.get(key), setItem: (k, v) => storage.set(k, v) },
  };
  context.access.set({ user: { id: 'one' } }, null);
  const card = Object.create(context.Card.prototype);
  Object.assign(card, {
    _rt: { state: {}, cameras: [], dock: { _doorbellEvents: new Map() } },
    _hass: { user: { id: 'one' } }, _currentTab: 'stations',
    _unseenTranscriptCount: () => 0, _phoneMissedCount: () => 0, _phoneEnabled: () => false,
    _xploraTabAvailable: () => false, _messengerAvailable: true, _bridges: [{ id: 'b', name: 'Familie' }],
    _messengerTabs: keys.map((key) => ({ key, name: key })), _messengerUnread: { whatsapp: 2, telegram: 1 },
    _messengerEl: {}, _startTabHtml: () => '', _updateView() {}, _disposeCameraView() {},
  });
  return { card, context };
}
const chats = (card) => [...card._navigation().tabs.map((t) => t.id).filter((id) => id.startsWith('chat:'))];

test('off by default, on it replaces the tabs of all messengers but not the family group', () => {
  const { card } = fixture();
  assert.deepEqual(chats(card), ['chat:whatsapp', 'chat:telegram', 'chat:signal', 'chat:bridge:b']);
  card._toggleInbox();
  assert.deepEqual(chats(card), ['chat:all', 'chat:bridge:b']);
  const inbox = card._navigation().tabs.find((t) => t.id === 'chat:all');
  assert.equal(inbox.count, 3);
  assert.equal(inbox.label, 'Posteingang (3)');
  card._toggleInbox();
  assert.equal(chats(card).length, 4);
  assert.equal(card._navProfile().value.inbox, undefined);
});

test('a single messenger keeps its own tab', () => {
  const { card } = fixture(['whatsapp']);
  card._saveNavigation([], [], true);
  assert.deepEqual(chats(card), ['chat:whatsapp', 'chat:bridge:b']);
});

test('order and hidden messengers survive switching back and forth', () => {
  const { card } = fixture();
  card._saveNavigation(['chat:telegram', 'stations', 'chat:whatsapp', 'history'], ['chat:signal']);
  card._toggleInbox();
  assert.equal(card._navigation().tabs[0].id, 'chat:all');
  // Move the inbox behind the first tab, as the editor does
  const order = card._navigation().tabs.map((t) => t.id);
  card._saveNavigation([order[1], order[0], ...order.slice(2)], card._navigation().hidden);
  assert.equal(card._navigation().tabs[1].id, 'chat:all');
  card._toggleInbox();
  const { tabs, hidden } = card._navigation();
  assert.deepEqual([...tabs].map((t) => t.id).slice(0, 4), ['transcripts', 'chat:telegram', 'chat:whatsapp', 'chat:signal']);
  assert.deepEqual([...hidden], ['chat:signal']);
});

test('links and open tabs of one messenger lead to the inbox, which shows all of them', () => {
  const { card, context } = fixture();
  card._toggleInbox();
  context.window.location.search = '?ca_tab=chat:telegram';
  card._homeHtml([], []);
  assert.equal(card._currentTab, 'chat:all');
  assert.equal(card._messengerEl.module, '');
  context.window.location.search = '';
  card._goHomeTab = context.Card.prototype._goHomeTab;
  card._messengerEl.showLatest = () => {};
  card._goHomeTab('chat:bridge:b');
  assert.equal(card._currentTab, 'chat:bridge:b');
  card._goHomeTab('chat:signal');
  assert.equal(card._currentTab, 'chat:all');
  card._toggleInbox();
  card._goHomeTab('chat:signal');
  card._homeHtml([], []);
  assert.equal(card._messengerEl.module, 'signal');
});

test('open cards follow when the setting changes on another card', () => {
  const { card } = fixture();
  const other = Object.assign(Object.create(card), {
    _currentTab: 'chat:telegram', shadowRoot: { querySelector: () => ({}) }, _refreshTabBar() {},
  });
  other._messengerEl.showLatest = () => {};
  card._rt.uiCards = () => [other];
  card._toggleInbox();
  assert.equal(other._currentTab, 'chat:all');
  card._toggleInbox();
  assert.equal(other._currentTab, 'chat:whatsapp');
});
