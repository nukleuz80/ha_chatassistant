import test from 'node:test';
import assert from 'node:assert/strict';
import { caLocationUrl, caMentionInsert, caMentionQuery, caMsgFormatMentions } from '../frontend/src/messenger/format.js';

test('caMentionQuery detects active @query and ignores mid-word @', () => {
  assert.deepEqual(caMentionQuery('Hi @ali', 7), { start: 3, end: 7, query: 'ali' });
  assert.deepEqual(caMentionQuery('@', 1), { start: 0, end: 1, query: '' });
  assert.equal(caMentionQuery('test@example.org', 16), null);
  assert.equal(caMentionQuery('Hi @alice there', 15), null);
});

test('caMentionInsert inserts @Name and tracks UTF/offset metadata', () => {
  const res = caMentionInsert('Hi @al', { start: 3, end: 6 }, { id: 'u1', name: 'Alice' });
  assert.equal(res.text, 'Hi @Alice ');
  assert.equal(res.cursor, 10);
  assert.deepEqual(res.mention, { id: 'u1', name: 'Alice', offset: 3, length: 6 });
});

test('caMsgFormatMentions highlights mentions and escapes HTML', () => {
  const html = caMsgFormatMentions('Hi @Alice <script>', [], [{ id: 'u1', name: 'Alice', offset: 3, length: 6, me: true }]);
  assert.match(html, /<span class="mention me">@Alice<\/span>/);
  assert.ok(!html.includes('<script>'));
});

test('caLocationUrl builds OpenStreetMap link only for valid coordinates', () => {
  assert.equal(
    caLocationUrl({ lat: 52.52, lon: 13.405 }),
    'https://www.openstreetmap.org/?mlat=52.52&mlon=13.405'
  );
  assert.equal(caLocationUrl({ lat: 'bad', lon: 13.4 }), '');
  assert.equal(caLocationUrl(null), '');
});
