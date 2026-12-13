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

const sandbox = {
  caEscape: (s) => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'),
  caMsgSafeUrl: (u) => /^https?:\/\//i.test(String(u || '')),
  caMsgLinkify: (s) => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'),
};
vm.createContext(sandbox);
for (const name of ['caMsgFormatText', 'caLocationUrl', 'caMentionQuery', 'caMentionInsert', 'caMsgFormatMentions']) {
  vm.runInContext(extractFn(name), sandbox);
}

test('caMentionQuery detects active @query and ignores mid-word @', () => {
  assert.deepEqual(JSON.parse(JSON.stringify(sandbox.caMentionQuery('Hi @ali', 7))), { start: 3, end: 7, query: 'ali' });
  assert.deepEqual(JSON.parse(JSON.stringify(sandbox.caMentionQuery('@', 1))), { start: 0, end: 1, query: '' });
  assert.equal(sandbox.caMentionQuery('test@example.org', 16), null);
  assert.equal(sandbox.caMentionQuery('Hi @alice there', 15), null);
});

test('caMentionInsert inserts @Name and tracks UTF/offset metadata', () => {
  const res = sandbox.caMentionInsert('Hi @al', { start: 3, end: 6 }, { id: 'u1', name: 'Alice' });
  assert.equal(res.text, 'Hi @Alice ');
  assert.equal(res.cursor, 10);
  assert.deepEqual(JSON.parse(JSON.stringify(res.mention)), { id: 'u1', name: 'Alice', offset: 3, length: 6 });
});

test('caMsgFormatMentions highlights mentions and escapes HTML', () => {
  const html = sandbox.caMsgFormatMentions('Hi @Alice <script>', [], [{ id: 'u1', name: 'Alice', offset: 3, length: 6, me: true }]);
  assert.match(html, /<span class="mention me">@Alice<\/span>/);
  assert.ok(!html.includes('<script>'));
});

test('caLocationUrl builds OpenStreetMap link only for valid coordinates', () => {
  assert.equal(
    sandbox.caLocationUrl({ lat: 52.52, lon: 13.405 }),
    'https://www.openstreetmap.org/?mlat=52.52&mlon=13.405'
  );
  assert.equal(sandbox.caLocationUrl({ lat: 'bad', lon: 13.4 }), '');
  assert.equal(sandbox.caLocationUrl(null), '');
});
