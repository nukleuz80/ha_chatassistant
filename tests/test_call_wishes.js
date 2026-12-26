// Waiting calls: what the person sees, and that nothing calls without a tap.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const url = new URL('../custom_components/chatassistant/cards/call-wishes.mjs', import.meta.url);
const source = readFileSync(url, 'utf8');
const { TEXTS, CallWishes } = await import(url);

class Node {
  constructor() { this.children = []; this.attributes = {}; this.handlers = {}; }
  setAttribute(key, value) { this.attributes[key] = value; }
  addEventListener(type, handler) { this.handlers[type] = handler; }
  append(...nodes) { for (const node of nodes) { node.parent = this; this.children.push(node); } }
  remove() { this.parent.children = this.parent.children.filter((node) => node !== this); }
}
globalThis.document = { createElement: () => new Node() };

function page(answers = {}) {
  const sent = [], calls = [], toasts = [], lists = [];
  const root = new Node();
  const state = { busy: false };
  const wishes = new CallWishes({
    ws: async (message) => {
      sent.push(message);
      const answer = answers[message.type.split('/').pop()];
      if (answer?.code) throw answer;
      return answer ?? {};
    },
    root: () => root, call: (...args) => calls.push(args), busy: () => state.busy,
    change: (list) => lists.push(list), toast: (text, kind) => toasts.push([text, kind]),
  }, false);
  const bars = () => root.children;
  const tap = async (label) => {
    const row = bars()[0].children[2];
    row.children.find((button) => button.textContent === label).handlers.click();
    await new Promise(setImmediate);
  };
  return { wishes, sent, calls, toasts, lists, state, bars, tap };
}

const ask = { action: 'ask', wish_id: 'w1', caller_id: 'kid', caller_name: '$& <b>Kids</b>', call_mode: 'video' };

test('texts exist in both languages and names stay text', () => {
  assert.deepEqual(Object.keys(TEXTS.de), Object.keys(TEXTS.en));
  assert.doesNotMatch(Object.values(TEXTS.de).join(' '), /\b(Sie|Ihre?)\b/);
  assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|outerHTML|document\.write/);
});

test('only the tap on "now" places the call, back to the person who waited', async () => {
  const { wishes, sent, calls, bars, tap } = page({ answer: { call: { target_id: 'kid', call_mode: 'video' } } });
  wishes.event(ask);
  assert.match(bars()[0].children[1].textContent, /^\$& <b>Kids<\/b> would like a video call/);
  assert.deepEqual([sent, calls], [[], []]);
  await tap('Call now');
  assert.deepEqual(sent, [{ type: 'chatassistant/call_wish/answer', wish_id: 'w1', answer: 'now' }]);
  assert.deepEqual(calls, [['kid', ask.caller_name, 'video']]);
  assert.equal(bars().length, 0);
});

test('later and not today call nobody', async () => {
  for (const [label, answer] of [['In 10 minutes', 'later'], ['Not today', 'not_today']]) {
    const { wishes, sent, calls, tap } = page({ answer: { call: null } });
    wishes.event(ask);
    await tap(label);
    assert.equal(sent[0].answer, answer);
    assert.deepEqual(calls, []);
  }
});

test('a question closes only itself and never disturbs a call', () => {
  const { wishes, state, bars } = page();
  state.busy = true;
  wishes.event(ask);
  assert.equal(bars().length, 0);
  state.busy = false;
  wishes.event(ask);
  wishes.event({ action: 'close', wish_id: 'other' });
  assert.equal(bars().length, 1);
  wishes.event({ action: 'close', wish_id: 'w1' });
  assert.equal(bars().length, 0);
});

test('a new connection brings back the list and the open question', async () => {
  const answers = { list: { wishes: [{ wish_id: 'w2', target_id: 'dad' }], question: ask } };
  const { wishes, lists, bars } = page(answers);
  await wishes.sync();
  assert.equal(lists.at(-1)[0].wish_id, 'w2');
  assert.equal(bars().length, 1);
  answers.list = { wishes: [], question: null };
  await wishes.sync();
  assert.equal(bars().length, 0);
});

test('the offer after a refused call asks first and comes once', async () => {
  const { wishes, sent, toasts, bars, tap } = page();
  wishes.offer('dad', 'Office', 'audio');
  wishes.offer('mum', 'Kitchen', 'audio');
  assert.equal(bars().length, 1);
  await tap('No');
  assert.deepEqual(sent, []);
  wishes.offer('dad', 'Office', 'audio');
  await tap('Yes, connect');
  assert.deepEqual(sent, [{ type: 'chatassistant/call_wish/add', target_id: 'dad', call_mode: 'audio' }]);
  assert.equal(toasts[0][1], 'success');
  wishes.update([{ wish_id: 'w1', target_id: 'dad' }]);
  wishes.offer('dad', 'Office', 'audio');
  assert.equal(bars().length, 0);
});

test('every refusal has its own words, everything else one general text', async () => {
  for (const code of ['wish_limit', 'wish_not_today', 'wish_not_possible', 'unknown_error']) {
    const { wishes, toasts } = page({ add: { code } });
    await wishes.add('dad', 'Office', 'audio');
    assert.deepEqual(toasts, [[TEXTS.en[code] ?? TEXTS.en.failed, 'error']]);
  }
  const { wishes, calls, toasts } = page({ answer: { code: 'wish_waiting' } });
  await wishes.answer(ask, 'now');
  assert.deepEqual([calls, toasts], [[], [[TEXTS.en.wish_waiting, 'error']]]);
});

test('the call uses the mode the person has agreed to', async () => {
  const { wishes, calls, tap } = page({ answer: { call: { target_id: 'kid', call_mode: 'video' } } });
  wishes.event({ ...ask, call_mode: 'audio' });
  await tap('Call now');
  assert.equal(calls[0][2], 'audio');
});
