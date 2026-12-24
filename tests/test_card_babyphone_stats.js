import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const cut = (from, to) => src.slice(src.indexOf(from), src.indexOf(to, src.indexOf(from)));

const toasts = [];
const dialogs = [];
let confirmed = true;
const context = vm.createContext({
  CA_STATS_PERIODS: [{ id: 'week', days: 7 }, { id: 'month', days: 30 }, { id: 'all', days: 0 }],
  CA_STATS_QUIET_DAYS: 14,
  caLocale: () => 'de-DE',
  caFmt: (options) => new Intl.DateTimeFormat('de-DE', options),
  caToast: (_root, text) => toasts.push(text),
  caDialog: async (_root, options) => { dialogs.push(options); return confirmed; },
  caT: (text, ...args) => args.reduce((out, arg, i) => out.replace(`{${i}}`, arg), text),
});
vm.runInContext(`
  ${cut('const caSoundNames', '\n\n')}
  ${cut('function caTalk(', '\n\nfunction')}
  ${cut('function caDayKey(', '\n\n//')}
  ${cut('const CA_STATS_SINCE_KEY', '\n\n// Baby monitor counter')}
  ${cut('function caBabyStats(', '\n\n// Everything')}
  ${cut('function caOverlap(', '\n}\n')}
}
  ${cut('function caCallView(', '\n}\n')}
}
  ${cut('function caCallStats(', '\n}\n')}
}
  class Card {
    _escape(text) { return String(text).replace(/</g, '&lt;'); }
    ${cut('  _statsBabyphoneHtml() {', '  _statsQuietHtml(')}
    ${cut('  _statsBackendOn() {', '  _callLogMe() {')}
    ${cut('  async _loadCallLog() {', '  // "Count from today"')}
    ${cut('  async _loadStatsSince() {', '  // Data that arrives')}
    ${cut('  _callLogKey() {', '  // The calls this browser')}
    _updatePhoneTab() {}
    _may() { return true; }
    _queueView() { this.drawn = (this.drawn || 0) + 1; }
  }
  this.api = { caBabyStats, caMsgStats, caCallStats, Card };
`, context);
const { caBabyStats, caMsgStats, caCallStats, Card } = context.api;

const now = new Date(2026, 11, 24, 7).getTime();
const row = (seconds, alarms = {}, extra = {}) => ({ name: 'Kinderzimmer', seconds, starts: 1, failures: 0, alarms, ...extra });
const days = {
  '2026-12-24': { cam: row(600, { baby: 2, dog: 1 }, { failures: 1 }), nursery: row(7200) },
  '2026-12-18': { cam: row(60, { baby: 1 }, { name: 'Alt' }) },
  '2026-12-17': { cam: row(5000, { cat: 4 }) },
};

test('sums days, stations and sounds within the period', () => {
  const week = caBabyStats(days, 'week', '', now);
  assert.deepEqual([week.seconds, week.starts, week.alarms, week.failures], [7860, 3, 4, 1]);
  assert.equal(JSON.stringify(week.sounds), '{"baby":3,"dog":1}');
  assert.deepEqual(Array.from(week.stations, (s) => [s.id, s.seconds, s.alarms]), [['nursery', 7200, 0], ['cam', 660, 4]]);
  assert.equal(week.stations[1].name, 'Kinderzimmer', 'latest name wins');
  assert.equal(caBabyStats(days, 'all', '', now).alarms, 8);
  assert.equal(caBabyStats(undefined, 'week', '', now).empty, true);
  assert.equal(caBabyStats({}, 'all', '', now).empty, true);
});

test('shows names escaped and nothing without data', () => {
  const card = new Card();
  card._statsPeriod = 'all';
  assert.equal(card._statsBabyphoneHtml(), '');
  card._babyStats = { '2026-12-24': { cam: row(90, { baby: 2, unknown: 1 }, { name: '<b>' }) } };
  const html = card._statsBabyphoneHtml();
  assert.match(html, /Baby <b>2<\/b>/);
  assert.match(html, /unknown <b>1<\/b>/);
  assert.match(html, /&lt;b>/);
  assert.match(html, /2 min · Alarme: 3 · Ausfälle: 0/);
});

test('tab appears without a call log and survives an older backend', async () => {
  const card = new Card();
  card._currentTab = 'stats';
  const answers = { 'chatassistant/call_log/list': { enabled: false, records: [] }, 'chatassistant/babyphone_stats/list': { days } };
  card._hass = { callWS: async ({ type }) => { if (!answers[type]) throw new Error(); return answers[type]; } };
  await card._loadCallLog();
  assert.equal(card._statsAvailable(), true);
  assert.equal(card._currentTab, 'stats');
  assert.equal(card.drawn, 1);
  await card._loadCallLog();
  assert.equal(card.drawn, 1, 'unchanged numbers are not drawn again');

  const old = new Card();
  old._currentTab = 'stats';
  delete answers['chatassistant/babyphone_stats/list'];
  old._hass = card._hass;
  await old._loadCallLog();
  assert.equal(old._statsAvailable(), false);
  assert.equal(old._currentTab, 'stations');
});

test('counting anew hides older numbers and never compares with a cut period', () => {
  assert.deepEqual([caBabyStats(days, 'all', '2026-12-18', now).alarms, caBabyStats(days, 'all', '2026-12-24', now).alarms], [4, 3]);

  const chats = (n) => ({ 'signal|a': { module: 'signal', chat: 'a', name: 'A', in: n, out: 0 } });
  const messages = { '2026-12-24': chats(6), '2026-12-14': chats(3) };
  assert.deepEqual([caMsgStats(messages, 'week', '', now).delta, caMsgStats(messages, 'week', '2026-12-01', now).delta], [100, 100]);
  const recent = caMsgStats(messages, 'week', '2026-12-14', now);
  assert.deepEqual([recent.total, recent.delta], [6, null]);
  assert.equal(caMsgStats(messages, 'all', '2026-12-24', now).total, 6);

  const call = (id, date, seconds) => {
    const started = date.getTime() / 1000;
    const person = (station) => ({ id: station, name: station, answered: true, joined: started, left: started + seconds });
    return {
      id, kind: 'direct', status: 'connected', mode: 'video', started, answered: started, ended: started + seconds,
      caller: 'me', participants: [person('me'), person('you')],
    };
  };
  const midnight = new Date(2026, 11, 24);
  const records = [call('a', new Date(+midnight + 1000), 60), call('b', new Date(+midnight - 1000), 600), call('c', new Date(2026, 11, 13), 30)];
  const me = { stationId: 'me', userId: null, everything: false };
  assert.equal(caCallStats(records, me, 'week', 'me', '', now).calls, 2);
  const today = caCallStats(records, me, 'week', 'me', '2026-12-24', now);
  assert.deepEqual([today.calls, today.total, today.longest.duration, today.delta], [1, 60, 60, null]);
  assert.equal(caCallStats(records, me, 'all', 'house', '2026-12-24', now).calls, 1);
});

test('the start day belongs to the person, needs a confirmation and can be undone', async () => {
  const card = new Card();
  card._updateView = () => { card.updates = (card.updates || 0) + 1; };
  const profile = {};
  const sent = [];
  card._hass = { callWS: async (msg) => {
    sent.push(msg.type);
    if (msg.type === 'frontend/set_user_data') profile[msg.key] = msg.value;
    return { value: profile[msg.key] ?? null };
  } };
  const day = '2026-12-20';
  card._statsSince = '';
  assert.match(card._statsSinceHtml(), /Neu zählen ab heute/);
  assert.doesNotMatch(card._statsSinceHtml(), /Alles wieder zeigen/);

  confirmed = false;
  await card._setStatsSince(day);
  assert.deepEqual([sent.length, card._statsSince], [0, '']);
  assert.match(dialogs[0].message, /Gelöscht wird nichts/);

  confirmed = true;
  await card._setStatsSince(day);
  assert.deepEqual([profile.chatassistant_stats_since, card._statsSince, card.updates], [day, day, 1]);
  assert.match(card._statsSinceHtml(), /Gezählt seit 20\.12\.2026[^]*Alles wieder zeigen[^]*Neu zählen ab heute/);

  const other = new Card();
  other._statsSince = '';
  other._hass = card._hass;
  await other._loadStatsSince();
  assert.equal(other._statsSince, day, 'another device of the same person');

  await card._setStatsSince('');
  assert.deepEqual([profile.chatassistant_stats_since, card._statsSince, dialogs.length], ['', '', 2]);
  profile.chatassistant_stats_since = '<img src=x>';
  await other._loadStatsSince();
  assert.equal(other._statsSince, '', 'anything but a day is ignored');

  card._hass = { callWS: async () => { throw new Error(); } };
  await card._setStatsSince(day);
  assert.deepEqual([card._statsSince, toasts.length], ['', 1]);
});

test('a late answer does not undo a change made in the meantime', async () => {
  const card = new Card();
  card._updateView = () => {};
  let answer;
  card._hass = { callWS: ({ type }) => (type === 'frontend/get_user_data' ? new Promise((resolve) => { answer = resolve; }) : Promise.resolve()) };
  const loading = card._loadStatsSince();
  await card._setStatsSince('2026-12-24');
  answer({ value: '' });
  await loading;
  assert.equal(card._statsSince, '2026-12-24');
});
