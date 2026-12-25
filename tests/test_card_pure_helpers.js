import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { caQuietUntil } from '../frontend/src/core/device.js';
import { caDoorbellDelays } from '../frontend/src/core/doorbell-status.js';
import { caEscape, caSafeImageSrc } from '../frontend/src/core/escape.js';
import { caCompareVersions } from '../frontend/src/core/photo.js';

const cardPath = new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const src = fs.readFileSync(cardPath, 'utf8');

function extractFn(name) {
  const start = src.indexOf(`function ${name}(`);
  assert.ok(start >= 0, `Missing ${name}`);
  let depth = 0;
  let inBrace = false;
  let quote = '';
  let inClass = false;
  for (let i = start; i < src.length; i += 1) {
    const ch = src[i];
    if (quote) {
      if (ch === '\\') { i += 1; continue; }
      if (ch === quote && !(quote === '/' && inClass)) { quote = ''; inClass = false; }
      else if (quote === '/' && ch === '[') { inClass = true; }
      else if (quote === '/' && ch === ']') { inClass = false; }
      continue;
    }
    if (ch === "'" || ch === '"' || ch === '`') { quote = ch; continue; }
    if (ch === '/' && src[i + 1] === '/') { i = src.indexOf('\n', i); if (i < 0) break; continue; }
    if (ch === '/' && /[(,=:[!&|?;\n]/.test(src.slice(Math.max(0, i - 20), i).trimEnd().slice(-1))) {
      quote = '/';
      continue;
    }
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

// The messenger helpers are not modules yet
const sandbox = { caEscape, URL };
vm.createContext(sandbox);

for (const name of [
  'caMsgSafeUrl',
  'caMsgLinkify',
  'caMsgFirstHttpUrl',
  'caMsgFormatText',
  'caMsgSize',
  'caMsgHighlight',
  'caMsgSearchSnippet',
  'caMsgInitials',
  'caMsgLinksOf',
  'caMsgHost',
  'caMsgFileIcon',
]) {
  vm.runInContext(extractFn(name), sandbox);
}

test('caEscape handles HTML/script payloads, nullish values, and long texts', () => {
  assert.equal(caEscape(null), '');
  assert.equal(caEscape(undefined), '');
  assert.equal(caEscape(0), '0');
  assert.equal(
    caEscape('<script>alert("x&y\'")</script>'),
    '&lt;script&gt;alert(&quot;x&amp;y&#39;&quot;)&lt;/script&gt;'
  );
  const long = '<'.repeat(5000);
  assert.equal(caEscape(long).length, 20000);
});

test('caSafeImageSrc and caMsgSafeUrl allow safe schemes and reject dangerous URLs', () => {
  assert.equal(caSafeImageSrc('data:image/png;base64,AAAA='), 'data:image/png;base64,AAAA=');
  assert.equal(caSafeImageSrc('data:image/webp;base64,ABCD'), 'data:image/webp;base64,ABCD');
  assert.equal(caSafeImageSrc('blob:https://ha.local/123'), 'blob:https://ha.local/123');
  assert.equal(
    caSafeImageSrc('/api/chatassistant/snapshot/cam_1.jpg?token=abc-1'),
    '/api/chatassistant/snapshot/cam_1.jpg?token=abc-1'
  );
  assert.equal(caSafeImageSrc('data:image/svg+xml;base64,PHN2Zz4='), '');
  assert.equal(caSafeImageSrc('javascript:alert(1)'), '');
  assert.equal(caSafeImageSrc('https://evil.example/a.png'), '');
  assert.equal(caSafeImageSrc(null), '');

  assert.equal(sandbox.caMsgSafeUrl('https://example.org/test'), 'https://example.org/test');
  assert.equal(sandbox.caMsgSafeUrl('http://localhost:8123'), 'http://localhost:8123');
  assert.equal(sandbox.caMsgSafeUrl('mailto:info@example.org'), 'mailto:info@example.org');
  assert.equal(sandbox.caMsgSafeUrl('javascript:alert(1)'), '');
  assert.equal(sandbox.caMsgSafeUrl('data:text/html,hi'), '');
  assert.equal(sandbox.caMsgSafeUrl(''), '');
});

test('caMsgLinkify, caMsgFirstHttpUrl, caMsgFormatText, and caMsgLinksOf handle punctuation and XSS', () => {
  const html = sandbox.caMsgLinkify('Siehe (https://example.org/a?b=1).\n<script>');
  assert.ok(html.includes('<a href="https://example.org/a?b=1"'));
  assert.ok(html.includes(').<br>&lt;script&gt;'));

  assert.equal(sandbox.caMsgFirstHttpUrl('kein link'), '');
  assert.equal(
    sandbox.caMsgFirstHttpUrl('Text https://example.org/pfad?x=1, weiter'),
    'https://example.org/pfad?x=1'
  );

  const formatted = sandbox.caMsgFormatText('Klick hier und https://a.de', [
    { offset: 6, length: 4, url: 'https://safe.example' },
    { offset: 0, length: 5, url: 'javascript:alert(1)' },
    { offset: 99, length: 5, url: 'https://out.of.bounds' },
  ]);
  assert.ok(formatted.includes('<a href="https://safe.example"'));
  assert.ok(!formatted.includes('javascript:alert(1)'));
  assert.ok(formatted.includes('<a href="https://a.de"'));

  const links = sandbox.caMsgLinksOf({
    link: { url: 'https://one.example' },
    links: [{ url: 'https://one.example' }, { url: 'javascript:bad()' }, { url: 'https://two.example' }],
    text: 'Check https://two.example and https://three.example!',
  });
  assert.deepEqual(JSON.parse(JSON.stringify(links)), ['https://one.example', 'https://two.example', 'https://three.example']);
  assert.equal(sandbox.caMsgHost('https://www.example.org/abc'), 'example.org');
  assert.equal(sandbox.caMsgHost('not-a-url'), '');
});

test('caMsgHighlight and caMsgSearchSnippet escape HTML and respect Unicode codepoints', () => {
  assert.equal(sandbox.caMsgHighlight('<b>Hallo</b>', ''), '&lt;b&gt;Hallo&lt;/b&gt;');
  assert.equal(
    sandbox.caMsgHighlight('Hallo <Welt> hallo', 'hallo'),
    '<mark>Hallo</mark> &lt;Welt&gt; <mark>hallo</mark>'
  );
  // Emoji takes 2 UTF-16 code units but 1 Unicode code point
  const snippetHtml = sandbox.caMsgSearchSnippet(
    { text: '😀 <Test> Treffer', matches: [{ start: 2, end: 8 }] },
    'Test'
  );
  assert.equal(snippetHtml, '😀 <mark>&lt;Test&gt;</mark> Treffer');
});

test('caMsgSize, caMsgInitials, and caMsgFileIcon cover edge cases', () => {
  assert.equal(sandbox.caMsgSize(0), '');
  assert.equal(sandbox.caMsgSize(512), '512 B');
  assert.equal(sandbox.caMsgSize(1536), '2 KB');
  assert.equal(sandbox.caMsgSize(2 * 1024 * 1024), '2,0 MB');

  assert.equal(sandbox.caMsgInitials(''), '?');
  assert.equal(sandbox.caMsgInitials('Anrufer-A (Jan)'), 'AN');
  assert.equal(sandbox.caMsgInitials('Max Mustermann'), 'MM');
  assert.equal(sandbox.caMsgInitials('   Alice   '), 'AL');

  assert.equal(sandbox.caMsgFileIcon({ media: 'audio', file: {} }), 'mdi:music-note');
  assert.equal(sandbox.caMsgFileIcon({ file: { name: 'rechnung.PDF' } }), 'mdi:file-pdf-box');
  assert.equal(sandbox.caMsgFileIcon({ file: { mime: 'application/zip' } }), 'mdi:folder-zip-outline');
  assert.equal(sandbox.caMsgFileIcon({ file: { name: 'daten.xlsx' } }), 'mdi:file-table-outline');
  assert.equal(sandbox.caMsgFileIcon({ file: { name: 'brief.docx' } }), 'mdi:file-document-outline');
  assert.equal(sandbox.caMsgFileIcon({ file: {} }), 'mdi:file-outline');
});

test('caCompareVersions, caDoorbellDelays, and caQuietUntil cover boundaries', () => {
  assert.equal(caCompareVersions('2.76.0', '2.76.0'), 0);
  assert.equal(caCompareVersions('2.76.0-beta.1', '2.76.0'), -1);
  assert.equal(caCompareVersions('2.76.0', '2.76.0-beta.1'), 1);
  assert.equal(caCompareVersions('1.10.0', '1.2.0'), 1);
  assert.equal(caCompareVersions('', '0.0.1'), -1);

  assert.deepEqual(caDoorbellDelays(5), { fallback: 6000, giveUp: 8000 });
  assert.deepEqual(caDoorbellDelays(45), { fallback: 15000, giveUp: 25000 });
  assert.deepEqual(caDoorbellDelays(NaN), { fallback: 15000, giveUp: 25000 });

  const base = new Date(2026, 11, 14, 10, 0, 0, 0);
  assert.equal(caQuietUntil('1h', base), base.getTime() + 3600 * 1000);
  assert.equal(caQuietUntil('8h', base), base.getTime() + 8 * 3600 * 1000);
  const early = new Date(2026, 11, 14, 5, 30, 0, 0);
  assert.equal(caQuietUntil('morning', early), new Date(2026, 11, 14, 7, 0, 0, 0).getTime());
  assert.equal(caQuietUntil('morning', base), new Date(2026, 11, 15, 7, 0, 0, 0).getTime());
  assert.equal(caQuietUntil('always', base), null);
  assert.equal(caQuietUntil('unknown', base), null);
});
