import test from 'node:test';
import assert from 'node:assert/strict';
import { caDraftPrune, caFilterChats, caInsertAtCursor } from '../frontend/src/messenger/format.js';

test('caFilterChats filters by unread, group, pinned, and search query', () => {
  const chats = [
    { id: '1', name: 'Alice', unread: 2, kind: 'user', pinned: false },
    { id: '2', name: 'Family Group', unread: 0, kind: 'group', pinned: true },
    { id: '3', name: 'Bob', unread: 1, kind: 'user', pinned: true },
  ];
  assert.equal(caFilterChats(chats, 'all', '').length, 3);
  assert.deepEqual(caFilterChats(chats, 'unread', '').map((c) => c.id), ['1', '3']);
  assert.deepEqual(caFilterChats(chats, 'group', '').map((c) => c.id), ['2']);
  assert.deepEqual(caFilterChats(chats, 'pinned', '').map((c) => c.id), ['2', '3']);
  assert.deepEqual(caFilterChats(chats, 'pinned', 'bob').map((c) => c.id), ['3']);
});

test('caDraftPrune removes empty and >30-day-old drafts', () => {
  const now = 2_000_000_000_000;
  const maxAge = 30 * 86400 * 1000;
  const pruned = caDraftPrune(
    {
      fresh: { text: 'hello', ts: now - 1000 },
      old: { text: 'stale', ts: now - maxAge - 1 },
      empty: { text: '', ts: now },
    },
    now,
    maxAge
  );
  assert.deepEqual(pruned, {
    fresh: { text: 'hello', ts: now - 1000 },
  });
});

test('caInsertAtCursor inserts emoji at cursor and updates caret position', () => {
  const res = caInsertAtCursor('Hello world', 5, 5, ' 😀');
  assert.equal(res.text, 'Hello 😀 world');
  assert.equal(res.cursor, 8);
});
