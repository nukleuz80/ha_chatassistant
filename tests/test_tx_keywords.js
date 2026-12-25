// Own keywords for a transcript stay with their author and vanish with the transcript.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { after, beforeEach, test } = require('node:test');
const { pathToFileURL } = require('node:url');

// The module remembers moved keywords, so every test loads it anew
const url = pathToFileURL(join(__dirname, '../frontend/src/core/storage.js'));
let loads = 0;
const load = async () => (await import(`${url}?load=${loads++}`)).caKeywords;
const realNow = Date.now;
after(() => { Date.now = realNow; delete globalThis.window; });
const HOUR = 3600 * 1000;
const DAY = 24 * HOUR;

let now;
let blocked;
let stored;
let words;

beforeEach(async () => {
  now = 1e12;
  blocked = false;
  stored = {};
  const localStorage = new Proxy({
    getItem: (key) => stored[key] ?? null,
    setItem: (key, value) => { if (blocked) throw new Error('quota'); stored[key] = value; },
    removeItem: (key) => { delete stored[key]; },
  }, { ownKeys: () => Object.keys(stored), getOwnPropertyDescriptor: () => ({ enumerable: true, configurable: true }) });
  globalThis.window = { localStorage };
  Date.now = () => now;
  words = await load();
});

test('each Home Assistant user sees only the own keywords', () => {
  assert.equal(words.set('anna', 'a.txt', 'Angebot'), true);
  assert.equal(words.get('ben', 'a.txt'), '');
  words.set('ben', 'a.txt', 'Urlaub');
  assert.equal(words.get('anna', 'a.txt'), 'Angebot');
  words.set('ben', 'a.txt', '  ');
  assert.equal(words.get('anna', 'a.txt'), 'Angebot');
  assert.deepEqual(Object.keys(stored), ['chatassistant_tx_keywords_anna']);
  // Without a known user nothing is kept that someone else could find
  assert.equal(words.set(undefined, 'a.txt', 'x'), false);
  assert.equal(words.get(undefined, 'a.txt'), '');
  words.attach(undefined, 'a.txt');
  words.startCall(undefined, 'live:1');
  assert.deepEqual(Object.keys(stored), ['chatassistant_tx_keywords_anna']);
});

test('keywords of a call move to its transcript, also while still typing', () => {
  words.set('anna', 'live:1', 'Angebot');
  words.attach('anna', 'part.txt');
  assert.equal(words.get('anna', 'part.txt'), 'Angebot');
  words.set('anna', 'live:1', 'Angebot bis Freitag');
  assert.equal(words.get('anna', 'part.txt'), 'Angebot bis Freitag');
  assert.equal(words.get('anna', 'live:1'), 'Angebot bis Freitag');
  assert.deepEqual(Object.keys(words.load('anna')), ['part.txt']);
  // Left the conference early, came back, now the whole transcript
  words.set('anna', 'live:2', 'Termin');
  words.attach('anna', 'all.txt', 'part.txt');
  assert.equal(words.get('anna', 'all.txt'), 'Angebot bis Freitag\nTermin');
  words.attach('anna', 'other.txt');
  assert.equal(words.get('anna', 'other.txt'), '');
});

test('keywords of a call without a transcript do not reach the next call', () => {
  words.set('anna', 'live:1', 'Alt');
  words.set('anna', 'live:2', 'Neu');
  words.startCall('anna', 'live:2');
  words.startCall('anna', 'live:2');
  words.attach('anna', 'b.txt');
  assert.equal(words.get('anna', 'b.txt'), 'Neu');
});

test('keywords go with their transcript, others after 30 days', () => {
  words.set('anna', 'kept.txt', 'a');
  words.set('anna', 'gone.txt', 'b');
  words.set('ben', 'ben.txt', 'c');
  words.sweep('anna', ['kept.txt']);
  assert.equal(words.get('anna', 'gone.txt'), 'b', 'the list may be older than a new transcript');
  now += 2 * HOUR;
  words.sweep('anna', ['kept.txt']);
  assert.equal(words.get('anna', 'gone.txt'), '');
  assert.equal(words.get('ben', 'ben.txt'), 'c');
  for (let day = 0; day < 40; day += 1) {
    now += DAY;
    words.sweep('anna', ['kept.txt']);
  }
  assert.equal(words.get('anna', 'kept.txt'), 'a');
  assert.deepEqual(Object.keys(stored), ['chatassistant_tx_keywords_anna']);
  now += 31 * DAY;
  words.sweep('ben', []);
  assert.deepEqual(stored, {});
});

test('damaged or blocked browser storage does not break the call', async () => {
  for (const bad of ['{', '[]', '7', 'null', '{"a.txt":null}']) {
    stored.chatassistant_tx_keywords_anna = bad;
    assert.equal(words.get('anna', 'a.txt'), '');
    words.attach('anna', 'b.txt');
    words.sweep('anna', ['a.txt']);
  }
  blocked = true;
  assert.equal(words.set('anna', 'a.txt', 'x'), false);
  globalThis.window = {};
  const none = await load();
  assert.equal(none.set('anna', 'a.txt', 'x'), false);
  none.sweep('anna', []);
});

test('the length is limited like on the server', () => {
  words.set('anna', 'a.txt', 'x'.repeat(2000));
  assert.equal(words.get('anna', 'a.txt').length, 1000);
  const server = readFileSync(join(__dirname, '../custom_components/chatassistant/ws/transcripts.py'), 'utf8');
  assert.match(server, /vol\.Optional\("keywords", default=""\): vol\.All\(str, vol\.Length\(max=1000\)\)/);
});
