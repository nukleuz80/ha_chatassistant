// Every caT() text in the card has an English entry with the same placeholders (v2.61.9).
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

function keys() {
  const body = source.slice(0, tableAt);
  const out = new Set();
  const re = /caT\('((?:[^'\\]|\\.)*)'/g;
  let m;
  while ((m = re.exec(body))) out.add(vm.runInNewContext(`'${m[1]}'`));
  return out;
}

const placeholders = (s) => (s.match(/\{\d+\}/g) || []).sort().join(',');

test('every translated text has an English entry', () => {
  const table = vm.runInNewContext(`${source.slice(tableAt)}\ncaEnTexts();`);
  const missing = [...keys()].filter((k) => !(k in table));
  assert.deepEqual(missing, []);
});

test('English entries keep the placeholders and are HTML-safe', () => {
  const table = vm.runInNewContext(`${source.slice(tableAt)}\ncaEnTexts();`);
  for (const [de, en] of Object.entries(table)) {
    assert.equal(placeholders(en), placeholders(de), de);
    assert.ok(!/[<>"]/.test(en), `unsafe characters in: ${en}`);
  }
});

test('German keeps the source text, other languages get English', () => {
  const start = source.indexOf('let caLangCode');
  const end = source.indexOf('\n}\n', source.indexOf('function caT(')) + 3;
  const ctx = { localStorage: { getItem: () => null }, navigator: { language: 'de-DE' } };
  vm.runInNewContext(`${source.slice(start, end)}\n${source.slice(tableAt)}\nthis.caT = caT; this.caSetLang = caSetLang;`, ctx);
  assert.equal(ctx.caT('Abbrechen'), 'Abbrechen');
  ctx.caSetLang({ locale: { language: 'fr' } });
  assert.equal(ctx.caT('Abbrechen'), 'Cancel');
  assert.equal(ctx.caT('Anruf an {0} …', 'Flur'), 'Calling Flur …');
});
