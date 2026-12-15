const assert = require('node:assert/strict');
const { webcrypto } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');
const { XploraChatController, toAmr } = require('../custom_components/chatassistant/cards/xplora-chat.js');

const first = 'sensor.first_watch_message';
const second = 'sensor.second_watch_message';
const now = 1_780_000_000_000;
const threadList = [
  { entity_id: first, name: 'First watch', status: 'ready' },
  { entity_id: second, name: 'Second watch', status: 'ready' },
];

test('loads cloud phrases and sends a quick text without clearing the draft', async () => {
  const calls = [];
  const controller = chat((action, data) => {
    calls.push({ action, ...data });
    if (action === 'threads') return { threads: [{ ...threadList[0], chat_actions: true }] };
    if (action === 'phrases') return { phrases: ['Kurzer Test'] };
    if (action === 'send') return { submitted: true };
    return { messages: [] };
  });
  await controller.open(first);
  assert.deepEqual(controller.room.phrases, ['Kurzer Test']);
  controller.setDraft('Keep this draft');
  await controller.send('Kurzer Test');
  assert.equal(controller.room.draft, 'Keep this draft');
  assert.deepEqual(calls.find((item) => item.action === 'send'), {
    action: 'send', entity_id: first, text: 'Kurzer Test',
  });
});

test('attaches media only to the watch selected when the file was prepared', async () => {
  const sent = [];
  const controller = chat((action, data) => {
    if (action === 'threads') return { threads: threadList.map((thread) => ({ ...thread, chat_actions: true })) };
    if (action === 'phrases') return { phrases: [] };
    if (action === 'send_media') {
      sent.push(data);
      return { submitted: true };
    }
    return { messages: [] };
  });
  await controller.open(first);
  await controller.select(second);
  assert.equal(await controller.sendMedia(first, 'image/jpeg', 'AAA='), false);
  assert.equal(await controller.sendMedia(second, 'image/jpeg', 'AAA='), true);
  assert.deepEqual(sent, [{ entity_id: second, mime_type: 'image/jpeg', content_base64: 'AAA=' }]);
});

function message(id, text, { timestamp = now, outgoing = false } = {}) {
  return { id, text, timestamp_ms: timestamp, outgoing };
}

function chat(handler, onChange = () => {}) {
  return new XploraChatController(async ({ type, ...data }) => {
    return handler(type.split('/').at(-1), data);
  }, onChange, () => now);
}

test('opens the preferred watch, shows its cache, then refreshes', async () => {
  const calls = [];
  const cached = message('cached', 'Earlier');
  const reply = message('reply', 'New reply');
  const rendered = [];
  const controller = chat((action, data) => {
    calls.push({ action, ...data });
    if (action === 'threads') return { threads: threadList };
    return { messages: data.refresh ? [cached, reply] : [cached] };
  }, () => rendered.push(controller.room?.messages));

  await controller.open(second);
  assert.deepEqual(calls, [
    { action: 'threads' },
    { action: 'messages', entity_id: second },
    { action: 'messages', entity_id: second, refresh: true },
  ]);
  assert.ok(rendered.some((messages) => messages?.length === 1));
  assert.deepEqual(controller.room.messages, [cached, reply]);
});

test('shows no selected room without an available watch and can retry discovery', async () => {
  let unavailable = true;
  const controller = chat((action) => {
    assert.equal(action, 'threads');
    if (unavailable) throw new Error('Unavailable');
    return { threads: [] };
  });

  await controller.open();
  assert.equal(controller.discoveryError, true);
  assert.equal(controller.room, undefined);

  unavailable = false;
  await controller.open();
  assert.equal(controller.discoveryError, false);
  assert.equal(controller.selected, '');
  assert.equal(controller.room, undefined);
});

test('keeps an outgoing draft on error and an accepted message pending until it appears', async () => {
  let sendFails = true;
  let refreshFails = false;
  let outgoing = [];
  const previous = message('old', 'Hello', { outgoing: true });
  const commands = [];
  const controller = chat((action, data) => {
    commands.push({ action, ...data });
    if (action === 'threads') return { threads: threadList };
    if (action === 'send') {
      if (sendFails) throw new Error('No response');
      return { submitted: true };
    }
    if (refreshFails) throw new Error('No messages');
    return { messages: [previous, ...outgoing] };
  });

  await controller.open(first);
  controller.setDraft('  Hello  ');
  await controller.send();
  assert.equal(controller.room.draft, '  Hello  ');
  assert.equal(controller.room.sendError, true);

  sendFails = false;
  refreshFails = true;
  await controller.send();
  assert.equal(controller.room.draft, '');
  assert.equal(controller.room.sendError, false);
  assert.equal(controller.room.refreshError, true);
  assert.deepEqual(controller.room.pending.map((pending) => pending.text), ['Hello']);
  assert.deepEqual(commands.at(-2), { action: 'send', entity_id: first, text: 'Hello' });

  refreshFails = false;
  await controller.refresh();
  assert.equal(controller.room.pending.length, 1, 'older identical text does not confirm the send');
  outgoing = [message('new', 'Hello', { outgoing: true })];
  await controller.refresh();
  assert.equal(controller.room.refreshError, false);
  assert.equal(controller.room.pending.length, 0);
});

test('one echo only confirms one of two identical outgoing texts', async () => {
  let messages = [];
  const controller = chat((action) => {
    if (action === 'threads') return { threads: threadList };
    if (action === 'send') return { submitted: true };
    return { messages };
  });
  await controller.open(first);
  for (let count = 0; count < 2; count++) {
    controller.setDraft('Again');
    await controller.send();
  }
  assert.equal(controller.room.pending.length, 2);
  messages = [message('one', 'Again', { outgoing: true })];
  await controller.refresh();
  assert.equal(controller.room.pending.length, 1);
  await controller.refresh();
  assert.equal(controller.room.pending.length, 1);
  messages = [...messages, message('two', 'Again', { outgoing: true })];
  await controller.refresh();
  assert.equal(controller.room.pending.length, 0);
});

test('keeps the active watch and its draft when another watch refresh finishes late', async () => {
  let completeFirst;
  let firstRefreshes = 0;
  const controller = chat((action, data) => {
    if (action === 'threads') return { threads: threadList };
    if (data.entity_id === first && data.refresh) {
      firstRefreshes++;
      return new Promise((resolve) => { completeFirst = resolve; });
    }
    return { messages: data.entity_id === second ? [message('second', 'Second watch reply')] : [] };
  });

  const opening = controller.open(first);
  await new Promise(setImmediate);
  assert.equal(controller.room.refreshing, true);
  await controller.refresh();
  assert.equal(firstRefreshes, 1, 'duplicate refresh is ignored');
  controller.setDraft('First watch draft');

  await controller.select(second);
  controller.setDraft('Second watch draft');
  completeFirst({ messages: [message('first', 'First watch reply')] });
  await opening;
  assert.equal(controller.selected, second);
  assert.equal(controller.room.draft, 'Second watch draft');
  assert.equal(controller.room.messages[0].id, 'second');
  assert.equal(controller.rooms.get(first).draft, 'First watch draft');
});

test('suggests a discovered watch before reading its messages', async () => {
  const calls = [];
  const controller = chat((action, data) => {
    calls.push({ action, ...data });
    if (action === 'threads') return { threads: threadList };
    return { messages: [] };
  });
  await controller.open();
  assert.equal(controller.suggestion.entity_id, first);
  assert.equal(controller.room, undefined);
  assert.deepEqual(calls, [{ action: 'threads' }]);
  assert.equal(await controller.add(), first);
  assert.equal(controller.selected, first);
  assert.deepEqual(calls.slice(1), [
    { action: 'messages', entity_id: first },
    { action: 'messages', entity_id: first, refresh: true },
  ]);
});

test('enables a default-disabled sensor after Add and waits for Home Assistant', async () => {
  let phase = 'disabled';
  const calls = [];
  const controller = chat((action, data) => {
    calls.push({ action, ...data });
    if (action === 'threads') return { threads: [{ ...threadList[0], status: phase }] };
    if (action === 'enable') {
      phase = 'unavailable';
      return { enabled: true };
    }
    return { messages: [] };
  });

  await controller.open();
  assert.equal(controller.suggestion.status, 'disabled');
  assert.deepEqual(calls, [{ action: 'threads' }]);
  assert.equal(await controller.add(), first);
  assert.equal(controller.awaitingSensor, first);
  assert.equal(controller.room, undefined);
  assert.deepEqual(calls.slice(1), [
    { action: 'enable', entity_id: first }, { action: 'threads' },
  ]);

  phase = 'ready';
  await controller.open();
  assert.equal(controller.awaitingSensor, '');
  assert.equal(controller.selected, first);
  assert.deepEqual(calls.slice(3), [
    { action: 'threads' },
    { action: 'messages', entity_id: first },
    { action: 'messages', entity_id: first, refresh: true },
  ]);
});


test('a read-only Xplora grant reads the cache without refreshing or sending', async () => {
  const calls = [];
  const controller = chat((action, data) => {
    calls.push({ action, ...data });
    if (action === 'threads') return { threads: [{ ...threadList[0], read_only: true }] };
    return { messages: [message('cached', 'Incoming')] };
  });

  await controller.open(first);
  controller.setDraft('Do not send');
  await controller.send();
  await controller.refresh();
  assert.equal(controller.room.readOnly, true);
  assert.equal(controller.room.messages[0].id, 'cached');
  assert.deepEqual(calls, [
    { action: 'threads' },
    { action: 'messages', entity_id: first },
    { action: 'messages', entity_id: first },
  ]);
});


test('admin direct access opens exactly one ready watch without an existing preference', async () => {
  const calls = [];
  const controller = chat((action, data) => {
    calls.push({ action, ...data });
    if (action === 'threads') return { threads: [threadList[0]] };
    return { messages: [] };
  });
  controller.autoOpenSingle = true;
  await controller.open();
  assert.equal(controller.selected, first);
  assert.deepEqual(calls, [
    { action: 'threads' },
    { action: 'messages', entity_id: first },
    { action: 'messages', entity_id: first, refresh: true },
  ]);
});

test('admin direct access leaves multiple watches or a disabled sensor as suggestions', async () => {
  for (const threads of [threadList, [{ ...threadList[0], status: 'disabled' }]]) {
    const calls = [];
    const controller = chat((action) => {
      calls.push(action);
      return { threads };
    });
    controller.autoOpenSingle = true;
    await controller.open();
    assert.equal(controller.suggestion.entity_id, first);
    assert.equal(controller.room, undefined);
    assert.deepEqual(calls, ['threads']);
  }
});

test('an incoming event updates the tab and watch labels while Xplora is closed', async () => {
  const cardCode = readFileSync(require.resolve('../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
  const { ChatAssistantCard, ChatAssistantRuntime } = runInNewContext(
    `${cardCode}\n({ ChatAssistantCard, ChatAssistantRuntime });`,
    {
      localStorage: { getItem: () => null }, navigator: { language: 'de' },
      customElements: { get: () => true }, HTMLElement: class {}, crypto: webcrypto,
    },
  );
  const watchCode = readFileSync(require.resolve('../custom_components/chatassistant/cards/xplora-chat.js'), 'utf8');
  let Watch;
  runInNewContext(watchCode.replace(/^export /gm, '').replaceAll('import.meta.url', '"http://example.test/"'), {
    customElements: { get: () => false, define: (_, element) => { Watch = element; } },
    HTMLElement: class {},
    Option: class { constructor(text, value) { Object.assign(this, { text, value }); } },
  });
  const tabLabel = { textContent: '' };
  const tab = { querySelector: () => tabLabel, setAttribute() {} };
  const watch = Object.assign(Object.create(Watch.prototype), {
    controller: { threads: threadList, suggested: first },
    watch: { replaceChildren(...options) { this.options = options; } },
  });
  const runtime = Object.create(ChatAssistantRuntime.prototype);
  const card = Object.assign(Object.create(ChatAssistantCard.prototype), {
    _rt: runtime, _updateView() { this._updateXploraUnread(); },
    shadowRoot: { getElementById: () => tab },
  });
  const unread = new Map([[first, 0], [second, 2]]);
  let invalidate;
  const hass = {
    user: { id: 'user' },
    connection: {
      async subscribeMessage(listener) {
        invalidate = listener;
        return () => { invalidate = null; };
      },
    },
    async callWS() {
      return { threads: threadList.map((thread) => ({ ...thread, unread: unread.get(thread.entity_id) })) };
    },
  };
  Object.assign(runtime, { cards: new Set(), state: { _hass: hass }, uiCards: () => [card] });
  runtime._discoverXplora(hass);
  await new Promise(setImmediate);
  card._xploraChat = watch;
  card._updateXploraUnread();
  assert.equal(tabLabel.textContent, 'Xplora (2)');
  assert.deepEqual(Array.from(watch.watch.options, (option) => option.text), ['First watch', 'Second watch (2)']);

  unread.set(first, 1);
  invalidate({ entity_id: first });
  await new Promise(setImmediate);
  assert.equal(tabLabel.textContent, 'Xplora (3)');
  assert.deepEqual(Array.from(watch.watch.options, (option) => option.text), ['First watch (1)', 'Second watch (2)']);

  unread.set(first, 0);
  invalidate({});
  await new Promise(setImmediate);
  assert.equal(tabLabel.textContent, 'Xplora (2)');
  assert.deepEqual(Array.from(watch.watch.options, (option) => option.text), ['First watch', 'Second watch (2)']);
  await runtime._stopXploraSubscription();
  assert.equal(invalidate, null);
});

test('marks only rendered incoming messages as read for the visible watch', async () => {
  const reads = [];
  const histories = {
    [first]: [message('first-in', 'First'), message('first-out', 'Own', { outgoing: true, timestamp: now + 1 })],
    [second]: [message('second-in', 'Second', { timestamp: now + 2 })],
  };
  const controller = chat((action, data) => {
    if (action === 'threads') return { threads: threadList };
    if (action === 'mark_read') reads.push(data);
    return { messages: histories[data.entity_id] };
  });
  await controller.open(first);
  await controller.markVisibleRead(false);
  assert.deepEqual(reads, []);
  await controller.markVisibleRead(true);
  await controller.markVisibleRead(true);
  assert.deepEqual(reads, [{ entity_id: first, timestamp_ms: now, message_ids: ['first-in'] }]);
  await controller.select(second);
  await controller.markVisibleRead(true);
  assert.deepEqual(reads[1], { entity_id: second, timestamp_ms: now + 2, message_ids: ['second-in'] });
  histories[first] = [...histories[first], message('first-tied', 'Same timestamp')];
  await controller.select(first);
  await controller.markVisibleRead(true);
  assert.deepEqual(reads[2], {
    entity_id: first, timestamp_ms: now, message_ids: ['first-in', 'first-tied'],
  });
  assert.equal(reads.length, 3);
});

test('a watch link received during discovery opens the linked conversation', async () => {
  let resolveThreads;
  const reads = [];
  const controller = chat((action, data) => {
    if (action === 'threads') return new Promise((resolve) => { resolveThreads = resolve; });
    reads.push(data.entity_id);
    return { messages: [] };
  });
  const opening = controller.open(first);
  await controller.open('linked-watch');
  resolveThreads({ threads: [threadList[0], { ...threadList[1], thread_id: 'linked-watch' }] });
  await opening;
  assert.equal(controller.selected, second);
  assert.deepEqual(reads, [second, second]);
});

test('toAmr refuses without browser audio support so the original recording is sent', async () => {
  await assert.rejects(toAmr(new Blob([new Uint8Array(4)], { type: 'audio/webm' })), /amr/);
});
