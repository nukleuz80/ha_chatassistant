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
  `${source.slice(start, end)}; return { caIsAutoReply, caAutoBadge, caLocalInput, caLocalIso, caAwayFormValue, caAwayChats, caAwayPick, caAwayMissing };`,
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
      return contacts.map(([id, checked, group]) => ({ checked, dataset: { awayContact: id, awayGroup: group } }));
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

// Kinds as each module lists its chats (messenger/chats) or describes one (chat info)
const MODULE_CHATS = {
  telegram: [{ id: 1, kind: 'user', name: 'A' }, { id: 2, kind: 'bot' }, { id: 3, kind: 'channel' }, { id: 4, kind: 'group', name: 'G' }],
  whatsapp: [{ id: 'a@c.us', kind: 'user' }, { id: 'g@g.us', kind: 'group' }, { id: 'n@newsletter', kind: 'channel' }],
  signal: [{ id: '+1', kind: 'user' }, { id: '+2', kind: 'direct' }, { id: 'g:x', kind: 'group' }],
  matrix: [{ id: '!a', kind: 'user' }, { id: '!b', kind: 'direct' }, { id: '!c', kind: 'group' }, { id: '!d', kind: 'user', invite: true }],
  discord: [{ id: '10', kind: 'user' }, { id: '11', kind: 'direct' }, { id: '12', kind: 'group' }, { id: '13', kind: 'channel' }, { id: '14', kind: 'group', server_channel: true }],
};

test('every module offers its single chats and groups, never bots or channels', () => {
  const want = {
    telegram: [['1'], ['4']],
    whatsapp: [['a@c.us'], ['g@g.us']],
    signal: [['+1', '+2'], ['g:x']],
    matrix: [['!a', '!b'], ['!c']],
    discord: [['10', '11'], ['12']],
  };
  for (const [module, chats] of Object.entries(MODULE_CHATS)) {
    const got = h.caAwayChats(chats);
    assert.deepEqual([got.people.map((c) => c.id), got.groups.map((c) => c.id)], want[module], module);
  }
  assert.deepEqual(h.caAwayChats(undefined), { people: [], groups: [] });
  assert.deepEqual(h.caAwayChats([{ id: 5 }, { id: 6, kind: 'unknown' }]).people, []);
});

test('switching off sends back only stored fields', () => {
  assert.deepEqual(h.caAwayPick({ enabled: true, text: 'x', mode: 'away', active: true, start: null, contacts: [] }),
    { enabled: true, text: 'x', mode: 'away', contacts: [] });
  assert.deepEqual(h.caAwayPick(undefined), {});
});

test('saved contacts the list does not show are kept', () => {
  const contacts = { people: [{ id: '1' }], groups: [{ id: 'g' }] };
  assert.deepEqual(h.caAwayMissing({ contacts: ['1', 'g', 'far', 7] }, contacts), ['far', '7']);
  assert.deepEqual(h.caAwayMissing({}, { people: [], groups: [], failed: true }), []);
});

test('Matrix keeps group consent separate when saving or disabling replies', () => {
  const setting = h.caAwayFormValue(box({ groups: { checked: true } },
    [['one', true], ['team', true, 'true'], ['club', false, 'true']], 'away'), 'matrix');
  assert.deepEqual(setting.contacts, ['one', 'team']);
  assert.deepEqual(setting.group_contacts, ['team']);
  assert.deepEqual(h.caAwayPick(setting).group_contacts, ['team']);
});
