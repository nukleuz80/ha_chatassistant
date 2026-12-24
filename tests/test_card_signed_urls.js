// Home Assistant signs URLs with a new key after every restart. An open card
// must not ask for an old one again: HA counts that as a failed login.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);
const cardScript = new vm.Script(`${source}
  Object.assign(this, { ChatAssistantCard, ChatAssistantMessenger, ChatOverlay });
`);
const HOUR = 3600 * 1000;
const PHOTO = '/api/chatassistant/messenger/media/signal/chat/photo';
const tick = () => new Promise(setImmediate);

function setup() {
  const clock = { now: 1_800_000_000_000 };
  const context = {
    localStorage: { getItem: () => null },
    navigator: { language: 'de' },
    customElements: { get: () => true },
    HTMLElement: class {},
    console: { ...console, warn() {}, debug() {} },
    Date: class extends Date { static now() { return clock.now; } },
  };
  cardScript.runInNewContext(context);

  const connection = new EventTarget();
  connection.connected = true;
  const requests = [];
  const ha = {
    key: 1,
    hold: false,
    requests,
    lose() { connection.connected = false; connection.dispatchEvent(new Event('disconnected')); },
    restart() {
      ha.lose();
      ha.key += 1;
      ha.back();
    },
    back() { connection.connected = true; connection.dispatchEvent(new Event('ready')); },
  };
  const hass = {
    connection,
    callWS: ({ path: target }) => {
      const answer = { path: `${target}?authSig=key${ha.key}` };
      if (!connection.connected) return Promise.reject(3);
      return new Promise((resolve, reject) => {
        requests.push({ path: target, finish: () => resolve(answer), fail: reject });
        if (!ha.hold) resolve(answer);
      });
    },
  };

  const elements = [];
  const messenger = Object.create(context.ChatAssistantMessenger.prototype);
  Object.assign(messenger, {
    _hass: hass,
    _isMessageDeleted: () => false,
    shadowRoot: {
      querySelectorAll: () => elements,
      contains: (el) => elements.includes(el),
    },
  });
  const watch = () => messenger._mediaUrls.watch((ready) => messenger._renewMedia(ready));

  const element = (tagName, props = {}) => {
    const attrs = {};
    const loads = [];
    const el = {
      tagName, dataset: { media: PHOTO }, isConnected: true, loads, addEventListener() {}, remove() {},
      classList: { contains: (name) => name === 'chat-avatar-photo' },
      getAttribute: (name) => attrs[name] ?? null,
      removeAttribute(name) { delete attrs[name]; },
      get src() { return attrs.src || ''; },
      set src(url) { attrs.src = url; loads.push(url); },
      ...props,
    };
    elements.push(el);
    return el;
  };
  return { ...context, clock, ha, hass, messenger, watch, element };
}

test('a restart drops every signed media URL', async () => {
  const { ha, messenger } = setup();
  assert.match(await messenger._signedMedia(PHOTO), /key1$/);
  assert.match(await messenger._signedMedia(PHOTO), /key1$/);
  assert.equal(ha.requests.length, 1, 'reused while connected');
  ha.restart();
  assert.match(await messenger._signedMedia(PHOTO), /key2$/);
});

test('signed media URLs expire with some time in reserve', async () => {
  const { clock, ha, messenger } = setup();
  await messenger._signedMedia(PHOTO);
  clock.now += 20 * HOUR;
  await messenger._signedMedia(PHOTO);
  assert.equal(ha.requests.length, 1);
  clock.now += 3 * HOUR;
  await messenger._signedMedia(PHOTO);
  assert.equal(ha.requests.length, 2, 'renewed before the 24 hours are over');
});

test('a signature requested before the restart is not used afterwards', async () => {
  const { ha, messenger } = setup();
  ha.hold = true;
  const pending = messenger._signedMedia(PHOTO);
  await tick();
  const [old] = ha.requests;
  ha.hold = false;
  ha.restart();
  old.finish();
  assert.match(await pending, /key2$/);
  assert.match(await messenger._signedMedia(PHOTO), /key2$/);
});

test('signing waits for the connection, other errors are reported', async () => {
  const { ha, messenger } = setup();
  ha.hold = true;
  const lost = messenger._signedMedia(PHOTO);
  await tick();
  ha.requests[0].fail(3);
  ha.hold = false;
  ha.lose();
  await tick();
  assert.equal(ha.requests.length, 1, 'nothing is sent without a connection');
  ha.key = 2;
  ha.back();
  assert.match(await lost, /key2$/);

  ha.hold = true;
  const refused = messenger._signedMedia(`${PHOTO}2`);
  await tick();
  ha.requests.at(-1).fail(new Error('refused'));
  await assert.rejects(refused, /refused/);
});

test('visible pictures stay, lazy ones get a new URL', async () => {
  const { ha, messenger, watch, element } = setup();
  watch();
  const shown = element('IMG');
  const lazy = element('IMG', { complete: false, naturalWidth: 0 });
  await Promise.all([messenger._loadMedia(shown), messenger._loadMedia(lazy)]);
  Object.assign(shown, { complete: true, naturalWidth: 64 });
  delete lazy.dataset.media; // the chat list removes it once handled

  ha.lose();
  assert.match(shown.src, /key1$/);
  assert.equal(lazy.src, '', 'scrolling during the restart must not load the old URL');
  ha.key = 2;
  ha.back();
  await tick();
  assert.equal(shown.loads.length, 1);
  assert.match(lazy.src, /key2$/);
});

test('loaded players keep running, others continue with a new URL', async () => {
  const { ha, messenger, watch, element } = setup();
  watch();
  const player = (end) => {
    const el = element('AUDIO', {
      _caPath: PHOTO, controls: true, autoplay: true, duration: 60, currentTime: 12, paused: false, ended: false,
      plays: 0, buffered: { length: 1, start: () => 0, end: () => end },
    });
    el.play = async () => { el.plays += 1; };
    el.src = `${PHOTO}?authSig=key1`;
    return el;
  };
  const loaded = player(60);
  const partly = player(20);
  const paused = Object.assign(player(20), { paused: true });
  ha.restart();
  await tick();
  assert.equal(loaded.loads.length, 1);
  assert.match(partly.src, /key2$/);
  assert.deepEqual([partly.currentTime, partly.plays], [12, 1]);
  assert.match(paused.src, /key2$/);
  assert.deepEqual([paused.autoplay, paused.plays], [false, 0]);
});

test('doorbell snapshots are signed again after a restart', async () => {
  const { ha, hass, ChatAssistantCard } = setup();
  const card = { _hass: hass, _updateView: test.mock.fn() };
  const src = () => ChatAssistantCard.prototype._snapshotSrc.call(card, {
    snapshotUrl: '/api/chatassistant/snapshot/ring.jpg',
  });
  src();
  await tick();
  assert.match(src(), /key1$/);
  ha.lose();
  assert.equal(src(), '');
  assert.equal(card._updateView.mock.callCount(), 2, 'drops the old link from the view');
  ha.key = 2;
  ha.back();
  await tick();
  assert.match(src(), /key2$/);
});

test('media in the call chat gets a new URL and expires with the file', async () => {
  const { clock, ha, hass, ChatAssistantCard, ChatOverlay } = setup();
  const chat = new ChatOverlay();
  chat.activate('all');
  const card = Object.assign(Object.create(ChatAssistantCard.prototype), { _chat: chat, _updateChatList: test.mock.fn() });
  Object.defineProperty(card, '_hass', { value: hass });
  const message = chat.addMessage('Station', null, null, false, 'intercom', { id: 'clip', kind: 'voice' }, 'all', {});
  const html = () => chat._mediaHtml(message);
  await card._resolveChatMedia(message);
  assert.match(html(), /key1/);
  ha.lose();
  assert.doesNotMatch(html(), /authSig/);
  ha.key = 2;
  ha.back();
  await tick();
  assert.match(html(), /key2/);
  assert.equal(card._updateChatList.mock.callCount(), 2);
  clock.now += 24 * HOUR;
  assert.doesNotMatch(html(), /authSig/);
});

test('redrawing the call chat keeps a loaded player', () => {
  const { ChatOverlay } = setup();
  const chat = new ChatOverlay();
  chat.addMessage('Station', 'Text', null, false, 'intercom', { kind: 'voice', src: 'blob:new' });
  const { key } = chat._messages[0];
  const player = (src, end) => ({
    dataset: { key: String(key) }, currentTime: 5, paused: false, duration: 10,
    buffered: { length: 1, start: () => 0, end: () => end },
    getAttribute: () => src, play: test.mock.fn(async () => {}), replaceWith: test.mock.fn(),
  });
  for (const [end, kept] of [[10, true], [6, false]]) {
    const before = player('/old', end);
    const after = Object.assign(player('blob:new', 0), { currentTime: 0 });
    chat.renderMessages({
      querySelectorAll: (selector) => (selector.startsWith('audio') ? [before] : []),
      querySelector: (selector) => (selector.startsWith('audio') ? after : { note: 'the bubble has the same key' }),
      addEventListener() {},
    });
    assert.equal(after.replaceWith.mock.callCount(), kept ? 1 : 0);
    assert.equal((kept ? before : after).play.mock.callCount(), 1);
    if (!kept) assert.equal(after.currentTime, 5);
  }
});
