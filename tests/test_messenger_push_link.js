'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const context = {
  customElements: { get: () => true }, HTMLElement: class {}, navigator: {}, URLSearchParams, setTimeout, clearTimeout,
};
new vm.Script(`${source}\nthis.Card = ChatAssistantCard; this.Messenger = ChatAssistantMessenger;`).runInNewContext(context);

function setup(chats = []) {
  const opened = [];
  const calls = { load: 0, latest: 0 };
  const messenger = Object.create(context.Messenger.prototype);
  Object.assign(messenger, {
    _chats: chats, _modules: [{ key: 'telegram' }], _open: null,
    _loadChats: () => { calls.load += 1; },
    _openChat(module, id) { opened.push(`${module}:${id}`); this._open = { module, id }; },
    showLatest: () => { calls.latest += 1; },
  });
  const tabs = [];
  const card = Object.create(context.Card.prototype);
  Object.assign(card, {
    _messengerEl: messenger, _messengerTabs: [{ key: 'telegram', name: 'Telegram' }], _currentTab: 'stations',
    _isPreviewMode: () => false,
    _goHomeTab(tab) { tabs.push(tab); this._currentTab = tab; },
  });
  const link = (search) => { context.window = { location: { search } }; card._openMessengerLink(); };
  return { card, messenger, opened, calls, tabs, link };
}
const chat = { module: 'telegram', id: '7', ref: 'abc' };

test('a tapped push opens its chat once, and a later push of the same chat again', () => {
  const { messenger, opened, calls, tabs, link } = setup([chat]);
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=1');
  assert.deepEqual(tabs, ['chat:telegram']);
  assert.deepEqual(opened, ['telegram:7']);
  messenger._open = null;
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=1');
  assert.equal(opened.length, 1);
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=2');
  assert.equal(opened.length, 2);
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=3');
  assert.equal(opened.length, 2);
  assert.equal(calls.latest, 1);
});

test('a chat that is not loaded yet opens with the next list', () => {
  const { messenger, opened, calls, link } = setup();
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=1');
  assert.equal(calls.load, 1);
  assert.equal(opened.length, 0);
  messenger._chats = [{ ...chat, module: 'signal' }, chat];
  messenger._openWanted();
  assert.deepEqual(opened, ['telegram:7']);
  messenger._openWanted();
  assert.equal(opened.length, 1);
});

test('unknown messengers, other links and running calls change nothing', () => {
  const { card, opened, tabs, link } = setup([chat]);
  link('?ca_tab=chat%3Asignal&ca_chat=abc');
  link('?ca_tab=chat%3Atelegram');
  link('');
  card._call = {};
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=1');
  assert.equal(opened.length + tabs.length, 0);
  // After the call, the link still works
  card._call = null;
  link('?ca_tab=chat%3Atelegram&ca_chat=abc&ca_at=1');
  assert.equal(opened.length, 1);
});
