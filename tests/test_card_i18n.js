// Every caT() and caK() text in the card has an English entry with the same placeholders.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);
const tableAt = source.indexOf('function caEnTexts() {');
const tableSource = source.slice(tableAt);

function keys() {
  const calls = /\bca[TK]\(\s*('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")/g;
  const literals = [...source.slice(0, tableAt).matchAll(calls)].map(([, literal]) => literal);
  return new Set(vm.runInNewContext(`[${literals.join(', ')}]`));
}

function declaration(signature) {
  const start = source.indexOf(signature);
  const end = source.indexOf('\n}\n', start) + 2;
  assert.ok(start >= 0 && end > start, signature);
  return source.slice(start, end);
}

function loadTranslations() {
  const context = { localStorage: { getItem: () => null }, navigator: { language: 'de-DE' } };
  const helperStart = source.indexOf('let caLangCode');
  const helperEnd = source.indexOf('// Building an Intl.DateTimeFormat', helperStart);
  vm.runInNewContext(`
    ${source.slice(helperStart, helperEnd)}
    ${tableSource}
    ${source.match(/^const CA_ESCAPE_MAP = .*;$/m)[0]}
    ${declaration('function caEscape(')}
    ${declaration('function caRejectText(')}
    ${declaration('class ConsentDialog {')}
    Object.assign(this, { caT, caSetLang, caRejectText, ConsentDialog });
  `, context);
  return context;
}

const placeholders = (s) => (s.match(/\{\d+\}/g) || []).sort().join(',');

test('every translated text has an English entry', () => {
  const table = vm.runInNewContext(`${tableSource}\ncaEnTexts();`);
  const missing = [...keys()].filter((key) => !Object.hasOwn(table, key) || !table[key].trim());
  assert.deepEqual(missing, [], 'Missing English translations');
});

test('English entries keep the placeholders and are HTML-safe', () => {
  const table = vm.runInNewContext(`${tableSource}\ncaEnTexts();`);
  for (const [de, en] of Object.entries(table)) {
    assert.equal(placeholders(en), placeholders(de), de);
    assert.ok(!/[<>"]/.test(en), `unsafe characters in: ${en}`);
  }
});

test('German keeps the source text, other languages get English', () => {
  const { caT, caSetLang } = loadTranslations();
  assert.equal(caT('Abbrechen'), 'Abbrechen');
  caSetLang({ locale: { language: 'fr' } });
  assert.equal(caT('Abbrechen'), 'Cancel');
  assert.equal(caT('Anruf an {0} …', 'Flur'), 'Calling Flur …');
});

test('incoming call names are escaped and quick replies follow the card language', () => {
  const { caSetLang, caRejectText, ConsentDialog } = loadTranslations();
  const german = ConsentDialog.renderIncomingCall('A & <B>', 'video');
  assert.match(german, /von <strong>A &amp; &lt;B&gt;<\/strong>/);
  assert.match(german, /data-reply="Bitte legen Sie das Paket vor die Haustür\. Danke!"/);
  assert.equal(caRejectText('Quick reply: Hello: there'), 'Schnellantwort:\nHello: there');

  caSetLang({ locale: { language: 'en' } });
  const english = ConsentDialog.renderIncomingCall('A & <B>', 'video');
  assert.match(english, /from <strong>A &amp; &lt;B&gt;<\/strong>/);
  assert.deepEqual([...english.matchAll(/data-reply="([^"]+)"/g)].map(([, reply]) => reply), [
    'Please leave the parcel at the front door. Thank you!',
    'One moment please, I’ll be right there!',
    'We’re unavailable right now. Please try again later.',
  ]);
  assert.equal(caRejectText('Schnellantwort: Hallo: zusammen'), 'Quick reply:\nHallo: zusammen');
});
