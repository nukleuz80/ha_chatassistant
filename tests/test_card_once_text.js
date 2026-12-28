import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const start = src.indexOf('function caWrapText(');
const context = vm.createContext({ Intl });
vm.runInContext(src.slice(start, src.indexOf('\n}\n', start) + 2), context);
const wrap = (text, max = 10) => Array.from(context.caWrapText(text, (line) => line.length <= max));

test('one-time text: keeps lines that fit, including inner spaces', () => {
  assert.deepEqual(wrap('ab  cd'), ['ab  cd']);
  assert.deepEqual(wrap('eins\n\nzwei'), ['eins', '', 'zwei']);
});

test('one-time text: breaks at spaces first', () => {
  assert.deepEqual(wrap('user: demo pass'), ['user: demo', 'pass']);
});

test('one-time text: no character of a long password gets lost', () => {
  const password = 'Il1O0|abcdefghijklmnopqrstuvwxyz';
  const lines = wrap(password);
  assert.equal(lines.join(''), password);
  assert.ok(lines.every((line) => line.length <= 10));
  assert.deepEqual(wrap(`pw ${password}`)[0], 'pw');
});

test('one-time text: an emoji is never cut in half', () => {
  const family = '👨‍👩‍👧';
  assert.deepEqual(wrap(family.repeat(2), family.length), [family, family]);
});
