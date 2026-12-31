'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const start = source.indexOf('class ChatAssistantMessenger extends HTMLElement');
const end = source.indexOf('\n}', start) + 2;
const Messenger = new Function('HTMLElement', 'caT', 'return ' + source.slice(start, end))(
  class {}, (text) => text,
);
const hit = { id: '25', anchor: 'arch:123:26' };

function messenger(callWS) {
  const box = { dataset: {}, querySelectorAll: () => [bubble] };
  const bubble = {
    dataset: { id: hit.id },
    focus() { this.focused = true; },
    querySelector: () => null,
    scrollIntoView(options) { this.block = options.block; },
    classList: new Set(),
  };
  bubble.classList.remove = bubble.classList.delete;
  const latest = { hidden: true, classList: { remove() {} } };
  const card = Object.assign(Object.create(Messenger.prototype), {
    _open: { module: 'whatsapp', id: 'import_demo' },
    _hass: { callWS },
    _messages: [{ id: 'latest' }],
    shadowRoot: { querySelector: (selector) => ({ '.msgs': box, '.to-latest': latest })[selector] },
    _renderResults() {}, _renderMessages() {}, _applyReactionUpdates() {},
    _applyMessageUpdates() {}, _toast(text) { this.error = text; },
  });
  return { card, box, bubble, latest };
}

test('Archivtreffer erhält Fokus, Hervorhebung und Rückkehr zum neuesten Stand', async () => {
  const calls = [];
  const { card, bubble, latest } = messenger(async (request) => {
    calls.push(request);
    return { messages: request.archive_context_id
      ? Array.from({ length: 22 }, (_, i) => ({ id: String(i + 5) })) : [{ id: 'latest' }] };
  });
  card._messages = [hit];
  await card._jumpTo(hit);
  assert.equal(calls[0].archive_context_id, hit.id);
  assert.equal(card._noMore, false);
  assert.equal(bubble.focused, true);
  assert.equal(bubble.block, 'center');
  assert.ok(bubble.classList.has('flash'));
  assert.equal(latest.hidden, false);
  await card._loadMessages(true);
  assert.equal(calls[1].archive_context_id, undefined);
  assert.equal(card._messages[0].id, 'latest');
  assert.equal(latest.hidden, true);
});

test('Verspäteter Kontext verändert weder neuen Chat noch Ladeanzeige', async () => {
  const first = Promise.withResolvers();
  const second = Promise.withResolvers();
  const { card, box, bubble } = messenger((request) =>
    request.archive_context_id ? first.promise : second.promise);
  const jump = card._jumpTo(hit);
  card._open = { module: 'whatsapp', id: 'import_other' };
  const loading = card._loadMessages(true);
  first.resolve({ messages: [hit] });
  await jump;
  assert.equal(box.dataset.loading, '1');
  assert.equal(card._messages[0].id, 'latest');
  assert.equal(bubble.focused, undefined);
  second.resolve({ messages: [{ id: 'other' }] });
  await loading;
  assert.equal(card._messages[0].id, 'other');
  assert.equal(box.dataset.loading, undefined);
});

test('Gelöschter Archivtreffer lässt den aktuellen Verlauf stehen', async () => {
  const { card, latest } = messenger(async () => ({ messages: [{ ...hit, deleted: true }] }));
  await card._jumpTo(hit);
  assert.ok(card.error);
  assert.equal(card._messages[0].id, 'latest');
  assert.equal(latest.hidden, true);
});

test('Live-Treffer nutzt weiterhin den bisherigen Cursor', async () => {
  let request;
  const { card } = messenger(async (msg) => {
    request = msg;
    return { messages: [hit] };
  });
  await card._jumpTo({ id: hit.id, anchor: 'live' }, true);
  assert.equal(request.before, 'live');
  assert.equal(request.limit, 40);
  assert.equal(request.archive_context_id, undefined);
});
