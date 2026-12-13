import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const cardPath = new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const src = fs.readFileSync(cardPath, 'utf8');

function extractFn(name) {
  const start = src.indexOf(`function ${name}(`);
  assert.ok(start >= 0, `Missing ${name}`);
  let depth = 0;
  let inBrace = false;
  for (let i = start; i < src.length; i += 1) {
    const ch = src[i];
    if (ch === '{') {
      depth += 1;
      inBrace = true;
    } else if (ch === '}') {
      depth -= 1;
      if (inBrace && depth === 0) {
        return src.slice(start, i + 1);
      }
    }
  }
  throw new Error(`Unclosed ${name}`);
}

const sandbox = {};
vm.createContext(sandbox);
for (const name of ['caFilterChats', 'caDraftPrune', 'caInsertAtCursor']) {
  vm.runInContext(extractFn(name), sandbox);
}

test('caFilterChats filters by unread, group, pinned, and search query', () => {
  const chats = [
    { id: '1', name: 'Alice', unread: 2, kind: 'user', pinned: false },
    { id: '2', name: 'Family Group', unread: 0, kind: 'group', pinned: true },
    { id: '3', name: 'Bob', unread: 1, kind: 'user', pinned: true },
  ];
  assert.equal(sandbox.caFilterChats(chats, 'all', '').length, 3);
  assert.deepEqual(sandbox.caFilterChats(chats, 'unread', '').map((c) => c.id), ['1', '3']);
  assert.deepEqual(sandbox.caFilterChats(chats, 'group', '').map((c) => c.id), ['2']);
  assert.deepEqual(sandbox.caFilterChats(chats, 'pinned', '').map((c) => c.id), ['2', '3']);
  assert.deepEqual(sandbox.caFilterChats(chats, 'pinned', 'bob').map((c) => c.id), ['3']);
});

test('caDraftPrune removes empty and >30-day-old drafts', () => {
  const now = 2_000_000_000_000;
  const maxAge = 30 * 86400 * 1000;
  const pruned = sandbox.caDraftPrune(
    {
      fresh: { text: 'hello', ts: now - 1000 },
      old: { text: 'stale', ts: now - maxAge - 1 },
      empty: { text: '', ts: now },
    },
    now,
    maxAge
  );
  assert.deepEqual(JSON.parse(JSON.stringify(pruned)), {
    fresh: { text: 'hello', ts: now - 1000 },
  });
});

test('caInsertAtCursor inserts emoji at cursor and updates caret position', () => {
  const res = sandbox.caInsertAtCursor('Hello world', 5, 5, ' 😀');
  assert.equal(res.text, 'Hello 😀 world');
  assert.equal(res.cursor, 8);
});
