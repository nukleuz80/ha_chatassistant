// Guards for the card performance fixes (D9, v2.61.12).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);
const code = source.slice(0, source.indexOf('function caEnTexts() {'));

test('dates go through cached formatters', () => {
  assert.match(code, /const caFmtCache = new Map\(\);/);
  // A date method with options builds a new formatter each time
  assert.doesNotMatch(code, /\b\w+\.toLocale(Date|Time)?String\((caLocale\(\)|\[\]|undefined), \{/);
});

test('the call list is shown in steps', () => {
  assert.match(code, /const shown = Math\.min\(this\._historyShown \|\| 50, 1000\);/);
  assert.match(code, /id="btnHistoryMore"/);
});

test('presence changes redraw only when needed', () => {
  assert.match(code, /const stationsChanged = stationsKey !== this\._stationsKey;/);
  assert.match(code, /if \(!this\._call && stationsChanged && !\['history', 'stats', 'transcripts'\]\.includes\(this\._currentTab\)\) this\._queueView\(\);/);
  assert.match(code, /const changed = this\._callLogKey\(\) !== before;/);
});

test('new chat messages are appended, read ticks updated in place', () => {
  const append = code.slice(code.indexOf('  _appendMessage(msg) {'), code.indexOf('  // ---- read aloud (v2.57.0) ----'));
  assert.match(append, /box\.insertAdjacentHTML\('beforeend', html\);/);
  assert.match(code, /if \(meta\) meta\.innerHTML = `\$\{caEscape\(caMsgTime\(m\.ts, false\)\)\} <span class="read">✓✓<\/span>`;/);
});

test('the chat list keeps unchanged rows', () => {
  const list = code.slice(code.indexOf('  _renderList() {'), code.indexOf('  _renderHeader() {'));
  assert.match(list, /const kept = old\.get\(key\);/);
  assert.match(list, /else list\.insertBefore\(el, cur\);/);
  assert.doesNotMatch(list, /list\.innerHTML = chats\.map/);
  assert.match(code, /const caMsgTimeCache = \{ day: '', map: new Map\(\) \};/);
});
