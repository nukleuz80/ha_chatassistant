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
  let reloads = 0;
  const page = { store, added, open, reloads: () => reloads, blocked: false, answer: { enabled: true, added: 1 } };
  const localStorage = { getItem: (key) => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)) };
  function open(id) {
    const context = vm.createContext({ console: { warn() {} }, window: {
      get localStorage() {
        if (page.blocked) throw Object.assign(new Error(), { name: 'SecurityError' });
        return localStorage;
      },
      location: { reload() { throw new Error('unsaved work'); } },
    }, caOfferReload: () => { reloads++; } });
    vm.runInContext(`
      ${slice('function safeGetStorage', '\nfunction safeSetStorage')}
      ${slice('function safeSetStorage', '\n}\n')}\n}
      ${source.includes('function caCallHistoryKey') ? slice('function caCallHistoryKey', '\nfunction caMakeInitialState') : ''}
      const caStationIdentity = () => ({ _stationId: 'station_demo' });
      const caT = String;
      ${slice('function caMakeInitialState()', '\n}\n')}\n}
      class Runtime { uiCards() { return []; } ${method('setHass')} }
      class Card { ${method('_persistHistory')} ${method('async _importCallHistoryOnce')} }
      this.page = { Runtime, Card, caMakeInitialState };`, context);
    const { Runtime, Card, caMakeInitialState } = context.page;
    const state = caMakeInitialState();
    const runtime = Object.assign(new Runtime(), { state });
    const login = (user) => runtime.setHass({
      user: user && { id: user },
      callWS: async (message) => { if (!message.type.endsWith('/add')) return null;
        added.push([user, Array.from(message.items, (item) => item.peerName)]);
        if (page.answer instanceof Error) throw page.answer;
        return page.answer;
      },
    });
    login(id);
    return { state, login, card: Object.setPrototypeOf(state, Card.prototype) };
  }
  return page;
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

test('another account on the same page is offered one reload and takes nothing over', () => {
  const page = browser();
  const { card, login } = page.open('one');
  card._callHistory = [call('Demo A')];
  card._persistHistory();
  login(null);
  login('one');
  assert.equal(page.reloads(), 0, 'neither the same nor a missing user is asked');

  login('two');
  login('two');
  assert.equal(page.reloads(), 1);
  // A call that ends before the page is gone still belongs to its account.
  card._callHistory = [call('Demo B'), ...card._callHistory];
  card._persistHistory();
  assert.equal(card._hass.user.id, 'one');
  assert.deepEqual(names(page.open('one').card), ['Demo B', 'Demo A']);
  assert.deepEqual(names(page.open('two').card), []);
  assert.equal(page.reloads(), 1, 'the new page does not ask again');
});

test('an unknown account keeps nothing', () => {
  const { store, open, reloads } = browser();
  const unknown = open(null);
  unknown.card._callHistory = [call('Demo C')];
  unknown.card._persistHistory();
  assert.equal(store.size, 0);
  unknown.login('one');
  assert.equal(reloads(), 0);
  assert.deepEqual(names(unknown.card), []);
});

test('an import that Home Assistant did not take is repeated', async () => {
  const page = browser();
  const { card } = page.open('one');
  card._callHistory = [call('Demo A')];
  for (const answer of [{ enabled: false, added: 0 }, undefined, new Error('offline')]) {
    page.answer = answer;
    await card._importCallHistoryOnce();
  }
  page.answer = { enabled: true, added: 0 };
  await card._importCallHistoryOnce();
  await card._importCallHistoryOnce();
  assert.equal(page.added.length, 4);
});

test('blocked storage does not stop the end of a call', () => {
  const page = browser();
  const { card } = page.open('one');
  card._callHistory = [{ ...call('Demo A'), snapshotData: 'data' }];
  page.blocked = true;
  card._persistHistory();
  assert.deepEqual(names(card), ['Demo A']);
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
  for (const damaged of ['{', 'null', '{}', '[null]', '[1,"a",null]']) {
    assert.deepEqual(names(open(damaged).card), []);
  }
  function open(value) { return browser({ [`${OLD}_one`]: value }).open('one'); }
});
