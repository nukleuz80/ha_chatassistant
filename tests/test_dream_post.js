// The dream jar post on the nursery device: when a jar opens, that the monitoring goes on, and that sound comes back.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const folder = new URL('../custom_components/chatassistant/cards/babyphone/', import.meta.url);
const source = readFileSync(new URL('dream-post.mjs', folder), 'utf8');
const { TEXTS, DREAM_ICONS, JarPlayer, level, nextJar, wav } = await import(new URL('dream-post.mjs', folder));
const { DREAM_NAMES } = await import(new URL('dreams.mjs', folder));

const jar = (id, extra = {}) => ({ id, dream: 'moon', released: true, opened_at: null, created: 1, ...extra });
const settle = () => new Promise(resolve => setTimeout(resolve, 5));

function nursery({ jars = [jar('a')], enabled = true, openError, ok = true, echo = true } = {}) {
  const calls = [], sources = [], quiet = [], errors = [];
  const node = () => ({ connect(to) { return to; }, disconnect() {} });
  const context = {
    currentTime: 0, destination: {},
    decodeAudioData: async () => ({ duration: 10 }),
    createGain: () => ({ ...node(), gain: { value: 1, setTargetAtTime(value) { this.value = value; } } }),
    createBufferSource() {
      const one = { ...node(), start(_, at) { this.at = at; }, stop() { this.stopped = true; } };
      sources.push(one);
      return one;
    },
  };
  const state = { music: false, volume: 0.25 }, session = { context };
  const player = new JarPlayer({
    german: true, session, volume: () => state.volume, echo: async () => echo, quiet: on => quiet.push(on),
    music: () => state.music, changed() {}, failed: text => errors.push(text),
    hass: () => ({
      fetchWithAuth: async path => { calls.push(path); return { ok, status: 404, arrayBuffer: async () => new ArrayBuffer(8) }; },
      callWS: async message => {
        calls.push(message);
        if (message.action === 'list') return { settings: { enabled }, jars: structuredClone(jars) };
        if (openError) throw openError;
        return { opened_at: 50 };
      },
    }),
  });
  return { player, calls, sources, quiet, errors, state, session, context, opens: () => calls.filter(c => c.action === 'open') };
}

test('texts exist in both languages and every dream has a name, an icon and a picture', () => {
  assert.deepEqual(Object.keys(TEXTS.de), Object.keys(TEXTS.en));
  assert.doesNotMatch(JSON.stringify(TEXTS.de), /\b(Sie|Ihre?)\b/);
  for (const key of source.matchAll(/\bt\.([a-zA-Z0-9]+)/g)) assert.ok(TEXTS.de[key[1]], key[1]);
  for (const names of [TEXTS.de.dreams, TEXTS.en.dreams, DREAM_ICONS]) assert.deepEqual(Object.keys(names), DREAM_NAMES);
  assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|outerHTML|document\.write/);
});

test('new jars open in the order they came, then the last one plays again', () => {
  const jars = [jar('b', { created: 2 }), jar('a'), jar('old', { opened_at: 10 }), jar('older', { opened_at: 5 })];
  assert.equal(nextJar(jars).id, 'a');
  const heard = jars.slice(2);
  assert.equal(nextJar(heard).id, 'old');
  assert.equal(nextJar(heard, 'old').id, 'older');
  assert.equal(nextJar(heard, 'older').id, 'old');
  assert.equal(nextJar([]), null);
});

test('recordings become one even channel, silence is refused, a minute fits into the upload', () => {
  const quiet = new Float32Array(100).fill(0.05);
  assert.equal(level([quiet], 60, 100).at(0).toFixed(2), '0.50', 'a whisper gets louder');
  assert.equal(level([new Float32Array(100).fill(1)], 60, 100).at(0).toFixed(2), '0.85');
  assert.equal(level([new Float32Array(100)], 60, 100), null);
  assert.equal(level([quiet.subarray(0, 50)], 60, 100), null, 'too short');
  assert.equal(level([], 60), null);
  assert.equal(level([new Float32Array(700).fill(0.5)], 6, 100).length, 600);
  assert.equal(level([new Float32Array(100).fill(1), new Float32Array(100)], 60, 100).at(0).toFixed(2), '0.85');
  const file = wav(Float32Array.of(0, 1, -2));
  assert.equal(Buffer.from(file).toString('latin1', 0, 4), 'RIFF');
  assert.deepEqual([...new Int16Array(file, 44)], [0, 32767, -32767]);
  assert.ok(wav(new Float32Array(60 * 24000)).byteLength < 3 * 1024 * 1024);
});

test('only released jars of a switched-on post appear', async t => {
  const room = nursery({ jars: [jar('secret', { released: false })] });
  t.after(() => room.player.end());
  await room.player.show();
  assert.equal(room.player.view(), null);
  await room.player.tap();
  assert.equal(room.sources.length, 0);
  const off = nursery({ enabled: false });
  t.after(() => off.player.end());
  await off.player.show();
  assert.equal(off.player.view(), null);
});

test('a tap plays the voice at the chosen volume and gives the music back', async t => {
  const room = nursery();
  t.after(() => room.player.end());
  await room.player.show();
  assert.deepEqual(room.player.view(), { dream: 'moon', fresh: true, open: false });
  await room.player.tap();
  assert.deepEqual(room.opens().map(c => c.trigger), ['tap']);
  assert.deepEqual(room.player.view(), { dream: 'moon', fresh: false, open: true });
  assert.equal(room.player.gain.gain.value, 0.25);
  room.state.volume = 0.1;
  room.player.setVolume();
  assert.equal(room.player.gain.gain.value, 0.1);
  assert.deepEqual(room.quiet, [true]);
  room.sources[0].onended();
  assert.deepEqual(room.quiet, [true, false]);
  assert.equal(room.player.active, false);
  await room.player.tap();
  assert.equal(room.sources.length, 2, 'once more');
  room.player.tap();
  assert.equal(room.sources[1].stopped, true, 'a second tap ends it');
  assert.deepEqual(room.quiet, [true, false, true, false]);
});

test('a listening check pauses the voice and loses no words', async t => {
  const room = nursery();
  t.after(() => room.player.end());
  await room.player.show();
  await room.player.tap();
  room.context.currentTime = 4;
  room.player.hush();
  assert.equal(room.sources[0].stopped, true);
  assert.equal(room.player.active, true, 'still counts as own sound');
  room.player.hush();
  room.player.release();
  room.player.release();
  assert.equal(room.sources.length, 2);
  assert.ok(Math.abs(room.sources[1].at - 3.6) < 1e-9);
  assert.deepEqual(room.quiet, [true]);
});

test('sleep music opens a new jar once, not at night and not an old one', async t => {
  const room = nursery();
  t.after(() => room.player.end());
  room.state.music = true;
  room.player.musicStarted(); // before the screensaver
  assert.equal(room.calls.length, 0);
  await room.player.show();
  assert.deepEqual(room.opens().map(c => c.trigger), ['music']);
  room.player.stop();
  await room.player.refresh();
  assert.equal(room.opens().length, 1);

  const night = nursery({ openError: { translation_key: 'dream_post_tap_only' } });
  t.after(() => night.player.end());
  night.state.music = true;
  night.player.musicStarted();
  await night.player.show();
  assert.equal(night.sources.length, 0);
  assert.deepEqual([night.player.busy, night.errors.filter(Boolean)], [false, []]);

  const old = nursery({ jars: [jar('a', { opened_at: 3 })] });
  t.after(() => old.player.end());
  old.state.music = true;
  old.player.musicStarted();
  await old.player.show();
  assert.equal(old.opens().length, 0);
});

test('failures leave the jar closed and the music as it was', async t => {
  t.mock.method(console, 'warn', () => {});
  for (const options of [{ ok: false }, { echo: false }, { openError: Error('gone') }]) {
    const room = nursery(options);
    t.after(() => room.player.end());
    await room.player.show();
    await room.player.tap();
    assert.equal(room.sources.length, 0);
    assert.equal(room.player.busy, false);
    assert.deepEqual(room.quiet, []);
    assert.match(room.errors.at(-1), /nicht abspielen/);
  }
});

test('a talking parent comes first, and leaving the scene ends the voice', async t => {
  const room = nursery();
  t.after(() => room.player.end());
  await room.player.show();
  room.session.talking = performance.now() + 5000;
  await room.player.tap();
  assert.equal(room.opens().length, 0);
  room.session.talking = 0;
  const started = room.player.tap();
  room.player.hide(); // while it still loads
  await started;
  await settle();
  assert.equal(room.sources.length, 0);
  await room.player.show();
  await room.player.tap();
  room.player.hide();
  assert.equal(room.sources[0].stopped, true);
  assert.deepEqual(room.quiet, [true, false]);
});
