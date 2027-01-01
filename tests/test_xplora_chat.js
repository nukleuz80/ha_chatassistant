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

function xploraCard({ language = 'de', reducedMotion = false } = {}) {
  const cardCode = readFileSync(require.resolve('../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
  const timers = new Map();
  let nextTimer = 0;
  const { ChatAssistantCard, ChatAssistantRuntime, caAccess } = runInNewContext(
    `${cardCode}\n({ ChatAssistantCard, ChatAssistantRuntime, caAccess });`,
    {
      localStorage: { getItem: () => null }, navigator: { language },
      customElements: { get: () => true }, HTMLElement: class {}, crypto: webcrypto,
      window: { matchMedia: () => ({ matches: reducedMotion }) },
      setTimeout(callback, delay) {
        timers.set(++nextTimer, { callback, delay });
        return nextTimer;
      },
      clearTimeout: (id) => timers.delete(id),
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
  const tabCount = { textContent: '' };
  const tab = {
    querySelector: (selector) => selector === '.tab-label' ? tabLabel : tabCount,
    classList: { toggle(_, unread) { tab.unread = unread; } },
    setAttribute() {},
    focus() { tab.focused = true; },
    animate(_, options) { tab.iterations = options.iterations; return { cancel() {} }; },
  };
  const dot = { hidden: true };
  const bannerLabel = { textContent: '' };
  const banner = { hidden: true, querySelector: () => bannerLabel };
  const controller = chat((action) => action === 'threads' ? { threads: threadList } : { messages: [] });
  Object.assign(controller, { threads: threadList, suggested: first });
  const watch = Object.assign(Object.create(Watch.prototype), {
    controller,
    watch: { replaceChildren(...options) { this.options = options; } },
    configure({ subscribeVisibleWatch }) { this.subscribeVisibleWatch = subscribeVisibleWatch; },
    showWatchTab(activeTab) { this.activeTab = activeTab; },
  });
  const slot = { replaceWith() { watch.isConnected = true; } };
  const runtime = Object.create(ChatAssistantRuntime.prototype);
  const card = Object.assign(Object.create(ChatAssistantCard.prototype), {
    _rt: runtime, _config: {}, _currentTab: 'stations',
    _updateView() {
      this._updateXploraUnread();
      if (this._currentTab === 'xplora') this.mounted = this._mountXploraChat();
    },
    shadowRoot: {
      getElementById: (id) => ({ tabXplora: tab, xploraBanner: banner, caXploraSlot: slot })[id],
      querySelectorAll: () => [dot],
    },
  });
  const threads = [
    { ...threadList[0], unread: 0, last_incoming_ms: 0 },
    { ...threadList[1], unread: 2, last_incoming_ms: now - 1000 },
  ];
  const calls = [];
  let invalidate;
  const hass = {
    user: { id: 'user' },
    states: {},
    connection: {
      async subscribeMessage(listener, { type }) {
        if (type !== 'chatassistant/xplora/subscribe_threads') return () => {};
        invalidate = listener;
        listener({ refresh: true });
        return () => { invalidate = null; };
      },
    },
    async callWS({ type }) {
      calls.push(type);
      assert.equal(type, 'chatassistant/xplora/threads');
      return { threads: threads.map((thread) => ({ ...thread })) };
    },
  };
  caAccess.set(hass, null);
  Object.assign(runtime, { cards: new Set(), state: { _hass: hass }, uiCards: () => [card] });
  const settle = () => new Promise(setImmediate);
  return {
    card, watch, tab, tabLabel, tabCount, dot, banner, bannerLabel, threads, calls, timers, hass,
    async start() {
      runtime._discoverXplora(hass);
      await settle();
      card._xploraChat = watch;
      card._updateXploraUnread();
    },
    async event(change) { invalidate(change); await settle(); },
    async stop() { await runtime._stopXploraSubscription(); assert.equal(invalidate, null); },
  };
}

test('a live incoming message updates labels and shows a watch banner and tab pulse', async () => {
  const ui = xploraCard();
  const { watch, tab, tabLabel, tabCount, dot, banner, bannerLabel, threads, calls } = ui;
  await ui.start();
  assert.equal(tabLabel.textContent, 'Xplora (2)');
  assert.equal(tabCount.textContent, 2);
  assert.deepEqual(Array.from(watch.watch.options, (option) => option.text), ['First watch', 'Second watch (2)']);
  assert.equal(banner.hidden, true, 'initial unread messages only update the indicators');
  assert.equal(dot.hidden, false);
  assert.equal(tab.iterations, undefined);

  Object.assign(threads[0], { unread: 1, last_incoming_ms: now });
  const priorCalls = calls.length;
  await ui.event({ entity_id: first });
  assert.equal(calls.length, priorCalls + 1, 'only the existing thread lookup is made');
  assert.equal(tabLabel.textContent, 'Xplora (3)');
  assert.deepEqual(Array.from(watch.watch.options, (option) => option.text), ['First watch (1)', 'Second watch (2)']);
  assert.equal(bannerLabel.textContent, 'Neue Nachricht von First watch');
  assert.equal(banner.hidden, false);
  assert.equal(tab.iterations, 3);

  threads.forEach((thread) => { thread.unread = 0; });
  await ui.event({});
  assert.equal(tabLabel.textContent, 'Xplora');
  assert.deepEqual(Array.from(watch.watch.options, (option) => option.text), ['First watch', 'Second watch']);
  assert.equal(dot.hidden, true);
  assert.equal(banner.hidden, true);
  await ui.stop();
});

test('the banner opens the named watch and is suppressed for its open chat', async () => {
  const ui = xploraCard();
  const { card, watch, tab, banner, threads } = ui;
  await ui.start();
  Object.assign(threads[1], { unread: 3, last_incoming_ms: now });
  await ui.event({ entity_id: second });
  assert.equal(banner.hidden, false);

  card._openXploraBanner();
  await card.mounted;
  assert.equal(card._currentTab, 'xplora');
  assert.equal(watch.activeTab, 'chat');
  assert.equal(watch.controller.selected, second);
  assert.equal(tab.focused, true);
  assert.equal(banner.hidden, true);

  Object.assign(threads[1], { unread: 4, last_incoming_ms: now + 1000 });
  await ui.event({ entity_id: second });
  assert.equal(banner.hidden, true, 'the selected chat is already open');

  Object.assign(threads[0], { unread: 1, last_incoming_ms: now + 2000 });
  await ui.event({ entity_id: first });
  assert.equal(banner.hidden, false, 'a different watch still gets a banner');
  await watch.subscribeVisibleWatch(first);
  assert.equal(banner.hidden, true, 'opening that watch dismisses its banner');
  await ui.stop();
});

test('media labels use HA state, and reduced motion and reconnects suppress pulses', async () => {
  const ui = xploraCard({ language: 'en', reducedMotion: true });
  const { hass, card, tab, banner, bannerLabel, threads, timers } = ui;
  await ui.start();
  hass.states[first] = { attributes: { account_user_id: 'parent', list: [] } };
  const rows = hass.states[first].attributes.list;

  rows.push({ type: 'IMAGE', create: now, sender: { id: 'parent' } });
  await ui.event({ entity_id: first });
  assert.equal(banner.hidden, true, 'an outgoing message does not increase unread');
  assert.equal(tab.iterations, undefined);

  Object.assign(threads[0], { unread: 1, last_incoming_ms: now });
  await ui.event({ refresh: true });
  await ui.event({ entity_id: first });
  assert.equal(banner.hidden, true, 'the reconnect snapshot does not replay history');

  rows.unshift({ type: 'IMAGE', create: now / 1000 + 1, sender: { userId: 'watch' } });
  rows.push({ type: 'VOICE', create: now + 1000, sender: { id: 'parent' } });
  Object.assign(threads[0], { unread: 2, last_incoming_ms: now + 1000 });
  await ui.event({ entity_id: first });
  assert.equal(bannerLabel.textContent, 'New photo from First watch');
  assert.equal(tab.unread, true);
  assert.equal(tab.iterations, undefined);

  rows.push({ type: 'MP3', data: { tm: now + 2000 }, sender: { id: 'watch' } });
  threads[0].last_incoming_ms = now + 2000;
  await ui.event({ entity_id: first });
  assert.equal(bannerLabel.textContent, 'New voice message from First watch');
  const timer = timers.get(card._xploraBannerTimer);
  assert.equal(timers.size, 1, 'a new message replaces the previous banner timer');
  assert.equal(timer.delay, 10_000);
  timer.callback();
  assert.equal(banner.hidden, true);
  assert.equal(tab.unread, true, 'the unread color remains after the banner expires');
  await ui.stop();
});

test('marks only rendered incoming messages as read for the visible watch', async () => {
  const reads = [];
  const histories = {
    [first]: [message('first-in', 'First'), message('first-out', 'Own', { outgoing: true, timestamp: now + 1 })],
    [second]: [
      message('second-in', 'Second', { timestamp: now + 2 }),
      { notice: true, text: 'Watch', timestamp_ms: now + 3 },
    ],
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

test('arrival audio is mono PCM at 16 kHz, clipped to 15 seconds and little endian', async () => {
  const code = readFileSync(require.resolve('../custom_components/chatassistant/cards/xplora-chat.js'), 'utf8');
  let closed = false;
  const sandbox = {
    Blob,
    AudioContext: class {
      async decodeAudioData() { return { duration: 30 }; }
      close() { closed = true; }
    },
    OfflineAudioContext: class {
      constructor(channels, frames, rate) {
        assert.deepEqual([channels, frames, rate], [1, 240000, 16000]);
      }
      createBufferSource() { return { connect() {}, start() {} }; }
      async startRendering() { return { getChannelData: () => new Float32Array([-2, 0, 1]) }; }
    },
    FileReader: class {
      async readAsDataURL(blob) {
        this.result = 'data:;base64,' + Buffer.from(await blob.arrayBuffer()).toString('base64');
        this.onload();
      }
    },
  };
  runInNewContext(code.replace(/^export /gm, '').replaceAll('import.meta.url', '"http://example.test/"'), sandbox);
  const audio = await sandbox.arrivalAudio(new Blob());
  assert.deepEqual([...Buffer.from(audio, 'base64')], [1, 128, 0, 0, 255, 127]);
  assert.ok(closed);
});

test('arrival import waits for the selected watch and survives another render', () => {
  const code = readFileSync(require.resolve('../custom_components/chatassistant/cards/xplora-chat.js'), 'utf8');
  let Watch;
  runInNewContext(code.replace(/^export /gm, '').replaceAll('import.meta.url', '"http://example.test/"'), {
    customElements: { get: () => false, define: (_, element) => { Watch = element; } },
    HTMLElement: class {},
  });
  const watch = Object.create(Watch.prototype);
  const clip = new Blob(['voice']);
  const imported = [];
  watch.texts = {};
  watch.arrivals = { querySelector: () => ({ replaceChildren() {} }) };
  watch.importClip = { watch: second, blob: clip };
  watch.buildArrivals = () => {
    imported.push(watch.importClip.blob);
    watch.importClip = null;
  };
  watch.syncArrivals(first);
  assert.equal(watch.arrivals.open, false);
  watch.syncArrivals(second);
  watch.syncArrivals(second);
  assert.equal(watch.arrivals.open, true);
  assert.deepEqual(imported, [clip]);
});

test('arrival check editor saves both parents and one local time per weekday for this watch', async () => {
  const code = readFileSync(require.resolve('../custom_components/chatassistant/cards/xplora-chat.js'), 'utf8');
  let Watch;
  const nodes = [];
  const document = {
    createElement(tag) {
      const node = {
        tag, style: {}, children: [], append(child) { this.children.push(child); },
        replaceChildren() { this.children = []; }, contains: () => true,
        setAttribute() {}, removeAttribute() {}, add() {},
      };
      nodes.push(node);
      return node;
    },
  };
  runInNewContext(code.replace(/^export /gm, '').replaceAll('import.meta.url', '"http://example.test/"'), {
    customElements: { get: () => false, define: (_, element) => { Watch = element; } },
    HTMLElement: class {}, document, Option: class {},
  });
  const watch = Object.create(Watch.prototype);
  const calls = [];
  watch.arrivalWatch = second;
  watch.locale = 'de-DE';
  watch.texts = {};
  watch.arrivals = { querySelector: () => document.createElement('div') };
  watch.getHass = () => ({ states: {} });
  watch.controller = { command(action, fields) {
    calls.push({ action, ...fields });
    return { items: [], parents: { a: 'A', b: 'B' }, labels: {
      default_phrase: 'Bin unterwegs', default_question: 'Schon da?',
    } };
  } };
  watch.buildArrivals();
  await Promise.resolve();
  const editor = nodes.filter(node => node.tag === 'form')[1];
  const fields = editor.children.flatMap(child => child.children);
  assert.equal(fields[0].checked, false);
  fields[0].checked = true;
  fields[1].value = 'a';
  fields[2].value = 'b';
  nodes.filter(node => node.type === 'time').slice(-7)[2].value = '15:00';
  await editor.onsubmit({ preventDefault() {} });
  assert.deepEqual(JSON.parse(JSON.stringify(calls[1])), {
    action: 'check', entity_id: second, language: 'de',
    check: { enabled: true, parents: ['a', 'b'], plan: ['', '', '15:00', '', '', '', ''],
      buffer: 15, delay: 10, limit: 60, travel: 0, phrase: 'Bin unterwegs',
      question: 'Schon da?', calendar: '', echo: '' },
  });
  let called = false;
  watch.openCallOptions = () => { called = true; };
  const notice = { text: 'Watch', notice: true, call: true };
  watch.bubble(notice, false).children[0].onclick();
  assert.equal(called, true);
  watch.controller.room = { readOnly: true };
  assert.equal(watch.bubble(notice, false).children.length, 0);
});

for (const [tab, entry] of [
  ['school', { start: '08:00', end: '13:00' }],
  ['reminders', { name: 'Homework', start: '16:00' }],
]) {
  test(`only the editor offers day presets, not the list row / ${tab}`, () => {
    class Node {
      constructor(tag) { Object.assign(this, { tag, dataset: {}, attributes: {}, listeners: {}, children: [], own: '' }); }
      append(...items) { this.children.push(...items); }
      replaceChildren(...items) { this.children = items; }
      get textContent() { return this.own + this.children.map((item) => item.textContent ?? item).join(''); }
      set textContent(text) { this.own = text; this.children = []; }
      setAttribute(name, value) { this.attributes[name] = value; }
      toggleAttribute() {}
      addEventListener(name, listener) { this.listeners[name] = listener; }
      all(match) {
        return this.children.filter((item) => item instanceof Node)
          .flatMap((item) => [...(match(item) ? [item] : []), ...item.all(match)]);
      }
      querySelectorAll(selector) {
        assert.ok(['button', 'input[type=checkbox]'].includes(selector));
        return this.all((item) => (selector === 'button' ? item.tag === 'button' : item.type === 'checkbox'));
      }
      querySelector() { return null; }
    }
    const code = readFileSync(require.resolve('../custom_components/chatassistant/cards/xplora-chat.js'), 'utf8');
    let Watch;
    runInNewContext(code.replace(/^export /gm, '').replaceAll('import.meta.url', '"http://example.test/"'), {
      customElements: { get: () => false, define: (_, element) => { Watch = element; } },
      HTMLElement: class {}, document: { createElement: (tag) => new Node(tag) },
    });
    const list = new Node('div');
    const status = new Node('p');
    const panel = { querySelector: (selector) => (selector === '.school-times' ? list : status) };
    const watch = Object.assign(Object.create(Watch.prototype), {
      locale: 'en',
      texts: { presetEveryDay: 'Every day', presetWeekdays: 'Weekdays', presetWeekend: 'Weekend' },
      tabPanels: new Map([[tab, [null, panel]]]),
      scheduleView: {
        tab, draft: null, loading: false,
        data: { can_control: true, can_edit: true, schedules: [
          { ...entry, id: 'one', enabled: true, week: '0100000' },
          { ...entry, id: 'two', enabled: true, week: '0010000' },
        ] },
      },
    });
    const byClass = (root, name) => root.all((item) => item.className === name);
    const action = (name) => list.querySelectorAll('button').find((item) => item.dataset.scheduleAction === name);

    watch.renderSchedules();
    assert.equal(byClass(list, 'schedule-presets').length, 0);
    assert.match(action('toggle:one').attributes['aria-label'], / · Mon$/);

    action('edit:one').listeners.click();
    const editors = byClass(list, 'schedule-editor');
    assert.equal(editors.length, 1);
    assert.equal(byClass(list, 'schedule-presets').length, 1);
    const [presets] = byClass(editors[0], 'schedule-presets');
    assert.deepEqual(presets.children.map((item) => item.textContent), ['Every day', 'Weekdays', 'Weekend']);
    presets.children[2].listeners.click();
    assert.deepEqual([...watch.scheduleView.draft.weekdays], ['sat', 'sun']);
    assert.deepEqual(editors[0].querySelectorAll('input[type=checkbox]')
      .filter((item) => item.checked).map((item) => item.value), ['sat', 'sun']);
  });
}

test('the track comes from the websocket command of the Xplora integration', async () => {
  const { XploraChatController } = await import('../custom_components/chatassistant/cards/xplora-chat.js');
  const history = { entry_id: 'account', wuid: 'watch' };
  const overview = { day: '2026-01-02', today: '2026-01-02', fix: { lat: 1, lng: 2, tm: 5e12 / 3 }, history };
  const requests = [];
  let answer;
  const controller = new XploraChatController(async (message) => {
    requests.push(message);
    if (message.type === 'chatassistant/xplora/movement') return { ...overview };
    if (answer instanceof Error) throw answer;
    return { points: answer };
  }, () => {});
  answer = [
    { lat: 3, lng: 4, tm: 1767312000, addr: 'private' }, { lat: 91, lng: 4, tm: 1767312000 },
    { lat: '3', lng: 4, tm: 1767312000 }, { lat: 5, lng: 6, tm: 1767312060000 }, { lat: 5, lng: 6 },
  ];
  let data = await controller.movement({ entity_id: 'sensor.demo' });
  assert.deepEqual(requests[1], { type: 'xplora_watch/location_history', ...history, day: '2026-01-02' });
  assert.deepEqual(data.points, [{ lat: 3, lng: 4, tm: 1767312000000 }, { lat: 5, lng: 6, tm: 1767312060000 }]);
  assert.deepEqual(data.fix, data.points[1], 'the newer point is the last position');
  assert.equal('history' in data, false);
  answer = Object.assign(new Error(), { code: 'unknown_command' });
  data = await controller.movement({ entity_id: 'sensor.demo' });
  assert.deepEqual([data.points, data.fix.lat], [[], 1]);
  answer = Object.assign(new Error(), { code: 'unauthorized' }); // Xplora login, not our permission
  await assert.rejects(controller.movement({ entity_id: 'sensor.demo' }), { message: 'history' });
  overview.history = null;
  requests.length = 0;
  await controller.movement({ entity_id: 'sensor.demo' });
  assert.equal(requests.length, 1);
});
