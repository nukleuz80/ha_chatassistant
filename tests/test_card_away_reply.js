// Automatic reply while away (#698): marker, local time and the form value.
'use strict';
process.env.TZ = 'Europe/Berlin';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);
const start = source.indexOf('// Automatic reply while away (#698): flag');
const end = source.indexOf('function caTable(obj) {');
const h = new Function('caT', 'caEscape', 'document',
  `${source.slice(start, end)}; return { caIsAutoReply, caAutoBadge, caLocalInput, caLocalIso, caAwayFormValue };`,
)((text) => text, (v) => String(v), null);

test('a reply counts as automatic by flag or by its marker text', () => {
  assert.equal(h.caIsAutoReply({ auto: true, text: 'x' }), true);
  assert.equal(h.caIsAutoReply({ text: '🤖 Automatische Antwort: bin weg' }), true);
  assert.equal(h.caIsAutoReply({ text: '🤖 Automatic reply: away' }), true);
  assert.equal(h.caIsAutoReply({ text: '🤖 just a robot' }), false);
  assert.equal(h.caIsAutoReply(null), false);
  assert.match(h.caAutoBadge({ auto: true }), /automatisch/);
  assert.equal(h.caAutoBadge({ text: 'hi' }), '');
});

test('local time goes out with its offset and comes back', () => {
  assert.equal(h.caLocalIso('2027-01-02T08:30'), '2027-01-02T08:30:00+01:00');
  assert.equal(h.caLocalIso('2027-07-02T08:30'), '2027-07-02T08:30:00+02:00');
  assert.equal(h.caLocalInput('2027-01-02T07:30:00+00:00'), '2027-01-02T08:30');
  assert.equal(h.caLocalIso(''), null);
  assert.equal(h.caLocalInput('nonsense'), '');
});

function box(fields, contacts, mode) {
  return {
    querySelector(sel) {
      if (sel.startsWith('input[name="ca-away-mode"]')) return { value: mode };
      const m = sel.match(/data-away="(\w+)"/);
      return m ? fields[m[1]] || null : null;
    },
    querySelectorAll() {
      return contacts.map(([id, checked]) => ({ checked, dataset: { awayContact: id } }));
    },
  };
}

test('the form becomes the setting the backend takes', () => {
  const period = h.caAwayFormValue(box({
    enabled: { checked: true }, text: { value: '  Bin weg  ' }, everyone: { checked: false },
    groups: { checked: true }, start: { value: '2027-01-02T08:00' }, end: { value: '' },
  }, [['a', true], ['b', false]], 'period'), 'telegram');
  assert.deepEqual(period, {
    enabled: true, text: 'Bin weg', mode: 'period', contacts: ['a'], everyone: false, groups: true,
    start: '2027-01-02T08:00:00+01:00', end: null,
  });
  const chat = h.caAwayFormValue(box({ text: { value: 'x'.repeat(600) }, groups: { checked: true } }, [], 'away'), 'chat');
  assert.equal(chat.text.length, 500);
  assert.equal(chat.groups, false);
  assert.equal(chat.enabled, false);
  assert.equal('start' in chat, false);
});
