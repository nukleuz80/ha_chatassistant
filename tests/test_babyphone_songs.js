'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const cards = path.join(__dirname, '../custom_components/chatassistant/cards');
const source = fs.readFileSync(path.join(cards, 'chatassistant-card.js'), 'utf8');
const code = source.slice(source.indexOf('class CaNoiseDetector'), source.indexOf('class ChatAssistantCard extends'));
const module_ = import('../custom_components/chatassistant/cards/babyphone/songs.mjs');

const context = { caT: String, CA_VERSION: 'test', setTimeout() { return 1; }, clearTimeout() {}, window: new EventTarget() };
vm.runInNewContext(code + '\nObject.assign(this, { CaSleepMusic, caNightSettings, CA_SLEEP_SONGS, CA_SLEEP_NOISES, CA_SLEEP_TONES });', context);
const plain = value => JSON.parse(JSON.stringify(value));

// A context that records which sources are scheduled and lets the test end them.
function audio() {
  const started = [];
  const param = () => ({ value: 1, setValueAtTime() {}, linearRampToValueAtTime() {}, cancelScheduledValues() {} });
  const node = () => ({ connect: target => target, disconnect() { this.gone = true; } });
  return {
    started, currentTime: 10, sampleRate: 48000, destination: node(),
    createGain: () => ({ ...node(), gain: param() }),
    createConvolver: () => ({ ...node(),
      set buffer(b) { assert.equal(b.rate, 48000, 'the impulse needs the rate of the context'); } }),
    createBuffer: (channels, size, rate) => {
      const samples = new Float32Array(size);
      return { rate, size, getChannelData: () => samples };
    },
    createBufferSource: () => ({ ...node(),
      start(at) { this.startAt = at; started.push(this); }, stop(at) { this.stopAt = at; } }),
  };
}
const verses = ctx => ctx.started.filter(s => s.loop && s !== ctx.started[0]);
function endVerse(ctx) {
  const end = verses(ctx).at(-1);
  ctx.currentTime = end.stopAt;
  end.onended();
}

test('every song has complete bars, chords, a title and proof of its origin', async () => {
  const { songs, arrange, tones, sounds } = await module_;
  const { CA_SLEEP_SONGS, CA_SLEEP_NOISES, CA_SLEEP_TONES } = context;
  const proof = fs.readFileSync(path.join(cards, 'babyphone/SONGS.md'), 'utf8');
  assert.deepEqual(Object.keys(songs), Object.keys(CA_SLEEP_SONGS).slice(1));
  assert.deepEqual(Object.keys(tones), Object.keys(CA_SLEEP_TONES));
  assert.deepEqual(['box', 'pink', 'ocean', ...sounds], Object.keys(CA_SLEEP_NOISES));
  for (const [id, song] of Object.entries(songs)) {
    const row = proof.split('\n').find(line => line.startsWith(`| \`${id}\` | ${CA_SLEEP_SONGS[id]}`));
    assert.match(row, /\b1[5-8]\d\d\b.*https:/, id);
    const bars = song.notes.split('|').map(b => b.match(/:\d+/g).reduce((sum, n) => sum + Number(n.slice(1)), 0));
    assert.equal(song.chords.split(' ').length, bars.length, id);
    assert.ok(bars.slice(1, -1).every(length => length === song.bar), id);
    const { events, length } = arrange(song);
    assert.equal(length, bars.reduce((a, b) => a + b));
    for (const { at, note, level } of events) {
      assert.ok(at < length && note >= 36 && note <= 84 && level > 0 && level <= 1, id);
    }
  }
});

test('nature sounds loop without a gap at an even, soft level', async () => {
  const { create, sounds } = await module_;
  for (const sound of sounds) {
    const made = create(audio(), { sound });
    assert.equal(made.loop, true);
    const samples = made.buffer.getChannelData(0);
    let peak = 0, energy = 0, step = 0;
    samples.forEach((x, i) => {
      peak = Math.max(peak, Math.abs(x));
      energy += x * x;
      if (i) step = Math.max(step, Math.abs(x - samples[i - 1]));
    });
    assert.ok(peak < 0.8, sound);
    assert.ok(Math.abs(Math.sqrt(energy / samples.length) - 0.074) < 0.01, sound);
    assert.ok(Math.abs(samples[0] - samples.at(-1)) <= step, sound);
  }
});

test('all songs play one after the other, twice each, and can be skipped', async () => {
  const { create, songs } = await module_;
  const ids = Object.keys(songs);
  const ctx = audio(), titles = [];
  const made = create(ctx, { sound: 'songs', tone: 'harp', title: id => titles.push(id) });
  made.start(10);
  assert.deepEqual(titles, [ids[0]]);
  assert.ok(verses(ctx)[0].stopAt < 80, 'only one verse is scheduled ahead');
  endVerse(ctx);
  assert.equal(titles.length, 1);
  endVerse(ctx);
  assert.deepEqual(titles, ids.slice(0, 2));
  const old = verses(ctx).at(-1);
  made.skip(-1);
  assert.equal(old.onended, null);
  assert.equal(old.stopAt, ctx.currentTime + 0.5);
  made.skip(-1);
  made.skip(1);
  assert.deepEqual(titles, [ids[0], ids[1], ids[0], ids.at(-1), ids[0]]);
  const count = ctx.started.length;
  made.disconnect();
  made.skip(1);
  assert.equal(ctx.started.length, count, 'nothing starts after the end');
});

test('shuffle plays every song once per round and a single song repeats', async () => {
  const { create, songs } = await module_;
  const total = Object.keys(songs).length;
  const titles = [];
  const made = create(audio(), { sound: 'songs', shuffle: true, title: id => titles.push(id) });
  made.start(10);
  for (let i = 1; i < 4 * total; i++) made.skip(1);
  for (let i = 0; i < 4; i++) assert.equal(new Set(titles.slice(i * total, (i + 1) * total)).size, total);
  assert.ok(titles.every((id, i) => id !== titles[i - 1]));
  const ctx = audio(), one = [];
  create(ctx, { sound: 'moon', title: id => one.push(id) }).start(10);
  for (let i = 0; i < 3; i++) endVerse(ctx);
  assert.deepEqual(one, ['moon']);
  assert.equal(verses(ctx).length, 4);
});

test('the player loads the module on demand, reports the title and never starts after close', async () => {
  const songs = await module_;
  let loads = 0;
  context.caSleepSongs = async () => { loads++; return songs; };
  const session = { context: audio(), stream: { getAudioTracks: () => [{ getSettings: () => ({ echoCancellation: true }) }] } };
  const run = raw => new context.CaSleepMusic(session, context.caNightSettings(raw), () => {});
  const old = run({ sound: 'pink' });
  await old.play();
  assert.equal(loads, 0);
  old.close();
  const music = run({ sound: 'songs', tone: 'piano', minutes: 15 });
  let changes = 0;
  music.changed = () => changes++;
  await music.play();
  assert.equal(loads, 1);
  assert.equal(music.title, 'Guten Abend, gut’ Nacht');
  music.skip(1);
  assert.equal(music.title, 'Weißt du, wie viel Sternlein stehen');
  assert.equal(changes, 2);
  assert.equal(music.source.clock.stopAt, 910);
  music.close();
  assert.equal(music.active, false);
  const late = run({ sound: 'moon' });
  const count = session.context.started.length;
  const pending = late.play();
  late.close();
  await pending;
  assert.equal(session.context.started.length, count);
  context.caSleepSongs = async () => { throw Error(); };
  const messages = [];
  const failed = new context.CaSleepMusic(session, context.caNightSettings({ sound: 'rain' }), (on, text) => messages.push([on, text]));
  await failed.play();
  assert.equal(messages[0][0], false);
  assert.match(messages[0][1], /Musik nicht verfügbar/);
});

test('unknown sounds and instruments fall back to the music box', () => {
  const pick = raw => { const { sound, tone } = context.caNightSettings(raw); return plain([sound, tone]); };
  assert.deepEqual(pick({}), ['box', 'box']);
  assert.deepEqual(pick({ sound: 'moon', tone: 'harp' }), ['moon', 'harp']);
  assert.deepEqual(pick({ sound: 'toString', tone: 'drum' }), ['box', 'box']);
});
