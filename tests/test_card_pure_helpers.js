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

const sandbox = {
  CA_ESCAPE_MAP: { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' },
  CA_SNAPSHOT_PREFIX: '/api/chatassistant/snapshot/',
  CA_DOORBELL_FALLBACK_MS: 15000,
  CA_DOORBELL_GIVE_UP_MS: 25000,
  URL,
};
vm.createContext(sandbox);

for (const name of [
  'caEscape',
  'caSafeImageSrc',
  'caCompareVersions',
  'caCleanPeerVersion',
  'caDoorbellDelays',
  'caQuietUntil',
  'caMsgSafeUrl',
  'caMsgLinkify',
  'caMsgFirstHttpUrl',
  'caMsgFormatText',
  'caMsgSize',
  'caMsgHighlight',
  'caMsgSearchSnippet',
  'caMsgInitials',
  'caPhoneNumber',
  'caLocalImagePath',
  'caKidsContacts',
  'caKidsPhoto',
  'caMsgLinksOf',
  'caMsgHost',
  'caMsgFileIcon',
]) {
  vm.runInContext(extractFn(name), sandbox);
}

vm.runInContext(src.match(/const CA_PHONE_NUMBER_RE = .*;/)[0], sandbox);

test('Kids contacts keep only individual targets in the configured order', () => {
  assert.equal(sandbox.caKidsContacts({ station: 'one' }).length, 0);
  const items = sandbox.caKidsContacts([
    null, {}, { station: '  ' }, { number: 'no' }, { number: ['42'] }, { station: 'all' },
    { station: 'one', number: '42' }, { number: '1'.repeat(33) },
    { station: ' one ', name: ' First ', photo: 'person.demo' },
    { number: '+1 (202) 555-0101', mode: 'video' },
    { station: 'remote_f_demo', mode: 'audio' },
  ]);
  assert.deepEqual(JSON.parse(JSON.stringify(items)), [
    { station: 'one', number: '', name: 'First', photo: 'person.demo', mode: 'video' },
    { station: '', number: '+12025550101', name: '', photo: '', mode: 'audio' },
    { station: 'remote_f_demo', number: '', name: '', photo: '', mode: 'audio' },
  ]);
  assert.equal(sandbox.caKidsContacts(Array.from({ length: 25 }, (_, i) => ({ station: String(i) }))).length, 24);
});

test('Kids photos only use local paths, including pictures resolved from entities', () => {
  const hass = {
    hassUrl: (path) => '/base' + path,
    states: {
      'image.demo': { attributes: { entity_picture: '/api/image/demo' } },
      'person.demo': { attributes: { entity_picture: 'https://example.invalid/photo' } },
    },
  };
  assert.equal(sandbox.caKidsPhoto(hass, 'image.demo'), '/base/api/image/demo');
  assert.equal(sandbox.caKidsPhoto(hass, '/local/photo.jpg'), '/base/local/photo.jpg');
  for (const value of ['person.demo', 'person.missing', 'https://example.invalid', '//example.invalid',
    '/\\example.invalid', '/\n/example.invalid', '/\t/example.invalid', 'data:image/png;base64,AA==']) {
    assert.equal(sandbox.caKidsPhoto(hass, value), '');
  }
});

test('caEscape handles HTML/script payloads, nullish values, and long texts', () => {
  assert.equal(sandbox.caEscape(null), '');
  assert.equal(sandbox.caEscape(undefined), '');
  assert.equal(sandbox.caEscape(0), '0');
  assert.equal(
    sandbox.caEscape('<script>alert("x&y\'")</script>'),
    '&lt;script&gt;alert(&quot;x&amp;y&#39;&quot;)&lt;/script&gt;'
  );
  const long = '<'.repeat(5000);
  assert.equal(sandbox.caEscape(long).length, 20000);
});

test('caSafeImageSrc and caMsgSafeUrl allow safe schemes and reject dangerous URLs', () => {
  assert.equal(sandbox.caSafeImageSrc('data:image/png;base64,AAAA='), 'data:image/png;base64,AAAA=');
  assert.equal(sandbox.caSafeImageSrc('data:image/webp;base64,ABCD'), 'data:image/webp;base64,ABCD');
  assert.equal(sandbox.caSafeImageSrc('blob:https://ha.local/123'), 'blob:https://ha.local/123');
  assert.equal(
    sandbox.caSafeImageSrc('/api/chatassistant/snapshot/cam_1.jpg?token=abc-1'),
    '/api/chatassistant/snapshot/cam_1.jpg?token=abc-1'
  );
  assert.equal(sandbox.caSafeImageSrc('data:image/svg+xml;base64,PHN2Zz4='), '');
  assert.equal(sandbox.caSafeImageSrc('javascript:alert(1)'), '');
  assert.equal(sandbox.caSafeImageSrc('https://evil.example/a.png'), '');
  assert.equal(sandbox.caSafeImageSrc(null), '');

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
  assert.equal(sandbox.caCompareVersions('2.76.0', '2.76.0'), 0);
  assert.equal(sandbox.caCompareVersions('2.76.0-beta.1', '2.76.0'), -1);
  assert.equal(sandbox.caCompareVersions('2.76.0', '2.76.0-beta.1'), 1);
  assert.equal(sandbox.caCompareVersions('1.10.0', '1.2.0'), 1);
  assert.ok(Number.isNaN(sandbox.caCompareVersions('', '0.0.1')));
  // Pre-releases by SemVer, numbers as numbers (Brainstorm 996e327d).
  const cmp = sandbox.caCompareVersions;
  assert.equal(cmp('1.1.0-rc.9', '1.1.0-rc.14'), -1);
  assert.equal(cmp('1.1.0-rc.14', '1.1.0-rc.9'), 1);
  assert.equal(cmp('1.1.0-beta.9', '1.1.0-rc.1'), -1);
  assert.equal(cmp('1.1.0-rc.14', '1.1.0'), -1);
  assert.equal(cmp('1.1.0', '1.1.0-rc.14'), 1);
  assert.equal(cmp('1.1.0-rc.14', '1.1.0-rc.14'), 0);
  assert.equal(cmp('1.1.0-rc', '1.1.0-rc.1'), -1);
  assert.equal(cmp('1.1.0-rc.1', '1.1.0-rc.x'), -1);
  assert.equal(cmp('v1.0.3', '1.0.3+build.5'), 0);
  for (const junk of ['Unsinn', '1.1', '1.1.0-', '1.1.0-rc..1', null, undefined, '1.x.0']) {
    assert.ok(Number.isNaN(cmp(junk, '1.1.0')), String(junk));
    assert.ok(Number.isNaN(cmp('1.1.0', junk)), String(junk));
  }

  assert.deepEqual(JSON.parse(JSON.stringify(sandbox.caDoorbellDelays(5))), { fallback: 6000, giveUp: 8000 });
  assert.deepEqual(JSON.parse(JSON.stringify(sandbox.caDoorbellDelays(45))), { fallback: 15000, giveUp: 25000 });
  assert.deepEqual(JSON.parse(JSON.stringify(sandbox.caDoorbellDelays(NaN))), { fallback: 15000, giveUp: 25000 });

  const base = new Date(2026, 11, 14, 10, 0, 0, 0);
  assert.equal(sandbox.caQuietUntil('1h', base), base.getTime() + 3600 * 1000);
  assert.equal(sandbox.caQuietUntil('8h', base), base.getTime() + 8 * 3600 * 1000);
  const early = new Date(2026, 11, 14, 5, 30, 0, 0);
  assert.equal(sandbox.caQuietUntil('morning', early), new Date(2026, 11, 14, 7, 0, 0, 0).getTime());
  assert.equal(sandbox.caQuietUntil('morning', base), new Date(2026, 11, 15, 7, 0, 0, 0).getTime());
  assert.equal(sandbox.caQuietUntil('always', base), null);
  assert.equal(sandbox.caQuietUntil('unknown', base), null);
});

test('the old-version note follows SemVer and stays quiet for unreadable versions', () => {
  const at = src.indexOf('  _selfVersionNote() {');
  const end = src.indexOf('\n  }\n', at) + 4;
  assert.ok(at > 0 && end > at);
  const note = (card, integ, protocol = {}) => {
    const ctx = {
      CA_VERSION: card, CA_PROTOCOL: 2, CA_MIN_PROTOCOL: 1,
      caCompareVersions: sandbox.caCompareVersions, caEscape: sandbox.caEscape,
      caT: (text, ...args) => text.replace(/\{(\d)\}/g, (_, i) => args[i]),
    };
    vm.createContext(ctx);
    const fn = vm.runInContext(`(function ${src.slice(at + 2, end)})`, ctx);
    return fn.call({ _integrationInfo: { version: integ, ...protocol } });
  };
  // rc.9 → rc.14: the page is old and offers the reload button.
  const older = note('1.1.0-rc.9', '1.1.0-rc.14');
  assert.match(older, /Installiert ist v1\.1\.0-rc\.14/);
  assert.match(older, /btnReloadCard/);
  // rc.14 card on a rc.9 integration: waiting for the restart, no button.
  const newer = note('1.1.0-rc.14', '1.1.0-rc.9');
  assert.match(newer, /Nach dem nächsten Neustart/);
  assert.doesNotMatch(newer, /btnReloadCard/);
  assert.match(note('1.1.0-beta.9', '1.1.0-rc.1'), /btnReloadCard/);
  assert.match(note('1.1.0-rc.14', '1.1.0'), /btnReloadCard/);
  assert.equal(note('1.1.0', '1.1.0'), '');
  assert.equal(note('1.1.0', 'Unsinn'), '');
  assert.equal(note('dev', '1.1.0'), '');
  // A protocol break still shows, its direction taken from the protocol.
  assert.match(note('dev', '1.1.0', { min_protocol: 3 }), /btnReloadCard/);
  assert.doesNotMatch(note('dev', '1.1.0', { protocol: 0 }), /btnReloadCard/);
});
