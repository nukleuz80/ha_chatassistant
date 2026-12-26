'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(
  __dirname, '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const slice = (from, to) => source.slice(source.indexOf(from), source.indexOf(to, source.indexOf(from)));
const method = (name) => slice(`\n  ${name}(`, '\n  }\n') + '\n  }\n';

const OLD = 'chatassistant_call_history';

/** One browser. Every open() is a page load with the given account. */
function browser(saved = {}) {
  const store = new Map(Object.entries(saved));
  const added = [];
  const localStorage = { getItem: (key) => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)) };
  const open = (id) => {
    const context = vm.createContext({ console, window: { localStorage } });
    vm.runInContext(`
      ${slice('function safeGetStorage', '\nfunction safeSetStorage')}
      ${slice('function safeSetStorage', '\n}\n')}\n}
      ${source.includes('function caCallHistoryKey') ? slice('function caCallHistoryKey', '\nfunction caMakeInitialState') : ''}
      const caStationIdentity = () => ({ _stationId: 'station_demo' });
      const caT = String, localStorage = window.localStorage;
      ${slice('function caMakeInitialState()', '\n}\n')}\n}
      class Runtime { uiCards() { return []; } ${method('setHass')} }
      class Card { ${method('_persistHistory')} ${method('async _importCallHistoryOnce')} }
      this.page = { Runtime, Card, caMakeInitialState };`, context);
    const { Runtime, Card, caMakeInitialState } = context.page;
    const state = caMakeInitialState();
    const runtime = Object.assign(new Runtime(), { state });
    const login = (user) => runtime.setHass({
      user: user && { id: user },
      callWS: async (message) => { if (message.type.endsWith('/add')) added.push([user, Array.from(message.items, (item) => item.peerName)]); },
    });
    login(id);
    return { state, login, card: Object.setPrototypeOf(state, Card.prototype) };
  };
  return { store, added, open };
}

const names = (card) => Array.from(card._callHistory, (item) => item.peerName);
const call = (peerName) => ({ id: peerName, timestamp: 1, peerName, status: 'connected' });

test('each account sees and imports only its own local calls', async () => {
  const { added, open } = browser();
  const first = open('one');
  first.card._callHistory = [call('Demo A')];
  first.card._persistHistory();

  const second = open('two');
  assert.deepEqual(names(second.card), []);
  await second.card._importCallHistoryOnce();
  assert.deepEqual(added, []);
  second.card._callHistory = [call('Demo B')];
  second.card._persistHistory();

  const again = open('one');
  assert.deepEqual(names(again.card), ['Demo A']);
  await again.card._importCallHistoryOnce();
  await open('one').card._importCallHistoryOnce();
  assert.deepEqual(added, [['one', ['Demo A']]], 'once, although the other account has imported before');
});

test('the account can change without a new page, an unknown account keeps nothing', () => {
  const { store, open } = browser();
  const page = open('one');
  page.card._callHistory = [call('Demo A')];
  page.card._persistHistory();
  const kept = page.card._callHistory;
  page.login('one');
  assert.equal(page.card._callHistory, kept);
  page.login('two');
  assert.deepEqual(names(page.card), []);
  page.login('one');
  assert.deepEqual(names(page.card), ['Demo A']);

  const before = [...store];
  const unknown = open(null);
  assert.deepEqual(names(unknown.card), []);
  unknown.card._callHistory = [call('Demo C')];
  unknown.card._persistHistory();
  assert.deepEqual([...store], before);
});

test('calls saved before accounts were separated are neither shown nor imported', async () => {
  const list = JSON.stringify([call('Demo A')]);
  const { store, added, open } = browser({ [OLD]: list });
  const { card } = open('one');
  assert.deepEqual(names(card), []);
  await card._importCallHistoryOnce();
  assert.deepEqual(added, []);
  assert.equal(store.get(OLD), list, 'left untouched');
});

test('a damaged list starts empty', () => {
  for (const damaged of ['{', 'null', '{}']) {
    assert.deepEqual(names(open(damaged).card), []);
  }
  function open(value) { return browser({ [`${OLD}_one`]: value }).open('one'); }
});
