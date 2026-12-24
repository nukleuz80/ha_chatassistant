import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const cut = (from, to) => src.slice(src.indexOf(from), src.indexOf(to, src.indexOf(from)));

const context = vm.createContext({
  CA_STATS_PERIODS: [{ id: 'week', days: 7 }, { id: 'month', days: 30 }, { id: 'all', days: 0 }],
  caT: (text, ...args) => args.reduce((out, arg, i) => out.replace(`{${i}}`, arg), text),
});
vm.runInContext(`
  ${cut('const caSoundNames', '\n\n')}
  ${cut('function caTalk(', '\n\nfunction')}
  ${cut('function caDayKey(', '\n\n//')}
  ${cut('function caBabyStats(', '\n\n// Everything')}
  class Card {
    _escape(text) { return String(text).replace(/</g, '&lt;'); }
    ${cut('  _statsBabyphoneHtml() {', '  _statsQuietHtml(')}
    ${cut('  _statsBackendOn() {', '  _callLogMe() {')}
    ${cut('  async _loadCallLog() {', '  // Data that arrives')}
    ${cut('  _callLogKey() {', '  // The calls this browser')}
    _updatePhoneTab() {}
    _queueView() { this.drawn = (this.drawn || 0) + 1; }
  }
  this.api = { caBabyStats, Card };
`, context);
const { caBabyStats, Card } = context.api;

const now = new Date(2026, 11, 24, 7).getTime();
const row = (seconds, alarms = {}, extra = {}) => ({ name: 'Kinderzimmer', seconds, starts: 1, failures: 0, alarms, ...extra });
const days = {
  '2026-12-24': { cam: row(600, { baby: 2, dog: 1 }, { failures: 1 }), nursery: row(7200) },
  '2026-12-18': { cam: row(60, { baby: 1 }, { name: 'Alt' }) },
  '2026-12-17': { cam: row(5000, { cat: 4 }) },
};

test('sums days, stations and sounds within the period', () => {
  const week = caBabyStats(days, 'week', now);
  assert.deepEqual([week.seconds, week.starts, week.alarms, week.failures], [7860, 3, 4, 1]);
  assert.equal(JSON.stringify(week.sounds), '{"baby":3,"dog":1}');
  assert.deepEqual(Array.from(week.stations, (s) => [s.id, s.seconds, s.alarms]), [['nursery', 7200, 0], ['cam', 660, 4]]);
  assert.equal(week.stations[1].name, 'Kinderzimmer', 'latest name wins');
  assert.equal(caBabyStats(days, 'all', now).alarms, 8);
  assert.equal(caBabyStats(undefined, 'week', now).empty, true);
  assert.equal(caBabyStats({}, 'all', now).empty, true);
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
