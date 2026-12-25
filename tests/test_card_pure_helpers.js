import test from 'node:test';
import assert from 'node:assert/strict';
import { caQuietUntil } from '../frontend/src/core/device.js';
import { caDoorbellDelays } from '../frontend/src/core/doorbell-status.js';
import { caEscape, caSafeImageSrc } from '../frontend/src/core/escape.js';
import { caCompareVersions } from '../frontend/src/core/photo.js';
import {
  caMsgFileIcon, caMsgFirstHttpUrl, caMsgFormatText, caMsgHighlight, caMsgHost, caMsgInitials,
  caMsgLinkify, caMsgLinksOf, caMsgSafeUrl, caMsgSearchSnippet, caMsgSize,
} from '../frontend/src/messenger/format.js';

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

  assert.equal(caMsgSafeUrl('https://example.org/test'), 'https://example.org/test');
  assert.equal(caMsgSafeUrl('http://localhost:8123'), 'http://localhost:8123');
  assert.equal(caMsgSafeUrl('mailto:info@example.org'), 'mailto:info@example.org');
  assert.equal(caMsgSafeUrl('javascript:alert(1)'), '');
  assert.equal(caMsgSafeUrl('data:text/html,hi'), '');
  assert.equal(caMsgSafeUrl(''), '');
});

test('caMsgLinkify, caMsgFirstHttpUrl, caMsgFormatText, and caMsgLinksOf handle punctuation and XSS', () => {
  const html = caMsgLinkify('Siehe (https://example.org/a?b=1).\n<script>');
  assert.ok(html.includes('<a href="https://example.org/a?b=1"'));
  assert.ok(html.includes(').<br>&lt;script&gt;'));

  assert.equal(caMsgFirstHttpUrl('kein link'), '');
  assert.equal(
    caMsgFirstHttpUrl('Text https://example.org/pfad?x=1, weiter'),
    'https://example.org/pfad?x=1'
  );

  const formatted = caMsgFormatText('Klick hier und https://a.de', [
    { offset: 6, length: 4, url: 'https://safe.example' },
    { offset: 0, length: 5, url: 'javascript:alert(1)' },
    { offset: 99, length: 5, url: 'https://out.of.bounds' },
  ]);
  assert.ok(formatted.includes('<a href="https://safe.example"'));
  assert.ok(!formatted.includes('javascript:alert(1)'));
  assert.ok(formatted.includes('<a href="https://a.de"'));

  const links = caMsgLinksOf({
    link: { url: 'https://one.example' },
    links: [{ url: 'https://one.example' }, { url: 'javascript:bad()' }, { url: 'https://two.example' }],
    text: 'Check https://two.example and https://three.example!',
  });
  assert.deepEqual(links, ['https://one.example', 'https://two.example', 'https://three.example']);
  assert.equal(caMsgHost('https://www.example.org/abc'), 'example.org');
  assert.equal(caMsgHost('not-a-url'), '');
});

test('caMsgHighlight and caMsgSearchSnippet escape HTML and respect Unicode codepoints', () => {
  assert.equal(caMsgHighlight('<b>Hallo</b>', ''), '&lt;b&gt;Hallo&lt;/b&gt;');
  assert.equal(
    caMsgHighlight('Hallo <Welt> hallo', 'hallo'),
    '<mark>Hallo</mark> &lt;Welt&gt; <mark>hallo</mark>'
  );
  // Emoji takes 2 UTF-16 code units but 1 Unicode code point
  const snippetHtml = caMsgSearchSnippet(
    { text: '😀 <Test> Treffer', matches: [{ start: 2, end: 8 }] },
    'Test'
  );
  assert.equal(snippetHtml, '😀 <mark>&lt;Test&gt;</mark> Treffer');
});

test('caMsgSize, caMsgInitials, and caMsgFileIcon cover edge cases', () => {
  assert.equal(caMsgSize(0), '');
  assert.equal(caMsgSize(512), '512 B');
  assert.equal(caMsgSize(1536), '2 KB');
  assert.equal(caMsgSize(2 * 1024 * 1024), '2,0 MB');

  assert.equal(caMsgInitials(''), '?');
  assert.equal(caMsgInitials('Anrufer-A (Jan)'), 'AN');
  assert.equal(caMsgInitials('Max Mustermann'), 'MM');
  assert.equal(caMsgInitials('   Alice   '), 'AL');

  assert.equal(caMsgFileIcon({ media: 'audio', file: {} }), 'mdi:music-note');
  assert.equal(caMsgFileIcon({ file: { name: 'rechnung.PDF' } }), 'mdi:file-pdf-box');
  assert.equal(caMsgFileIcon({ file: { mime: 'application/zip' } }), 'mdi:folder-zip-outline');
  assert.equal(caMsgFileIcon({ file: { name: 'daten.xlsx' } }), 'mdi:file-table-outline');
  assert.equal(caMsgFileIcon({ file: { name: 'brief.docx' } }), 'mdi:file-document-outline');
  assert.equal(caMsgFileIcon({ file: {} }), 'mdi:file-outline');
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
