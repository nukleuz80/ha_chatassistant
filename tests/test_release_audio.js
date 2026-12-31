const { test } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8');
const code = source.match(/^class AudioSynthesizer \{[\s\S]*?^\}/m)[0];

function setup() {
  let now = 0;
  const contexts = [];
  class AudioContext extends EventTarget {
    constructor() { super(); this.state = 'suspended'; this.destination = {}; contexts.push(this); }
    set(state) { this.state = state; this.dispatchEvent(new Event('statechange')); }
    async resume() { this.set('running'); }
    async suspend() { this.set('suspended'); }
    async close() { this.set('closed'); }
    createGain() { return { gain: {}, connect() {}, disconnect() {} }; }
  }
  const window = Object.assign(new EventTarget(), { AudioContext });
  let played = 0;
  const Synth = vm.runInNewContext(`${code}\nAudioSynthesizer`, {
    window, navigator: { userActivation: { isActive: true } }, AbortController, performance: { now: () => now },
    setInterval: () => 1, clearInterval() {}, console,
    CA_RING_PATTERNS: { classic: { every: 1000, play: () => { played++; } } },
  });
  const synth = new Synth();
  synth.armUnlock();
  return {
    synth, ctx: contexts[0], played: () => played, wait: ms => { now += ms; },
    tap: () => { const e = new Event('pointerdown'); Object.defineProperty(e, 'isTrusted', { value: true }); window.dispatchEvent(e); },
    release: () => window.dispatchEvent(new Event('chatassistant-release-audio')),
  };
}

test('a page that opens the microphone gets the idle audio clock released', () => {
  const { synth, ctx, release, played } = setup();
  assert.equal(ctx.state, 'running');
  release();
  assert.equal(ctx.state, 'suspended');
  // The next alarm starts the clock again.
  synth.playRingChime('classic');
  assert.equal(ctx.state, 'running');
  assert.equal(played(), 1);
});

test('a tap makes the alarm audible again if the browser wants one', () => {
  const { ctx, release, tap } = setup();
  release();
  assert.equal(ctx.state, 'suspended', 'the tap on the microphone itself does not count');
  tap();
  assert.equal(ctx.state, 'running');
  release();
  release();
  assert.equal(ctx.state, 'suspended');
});

test('a ringing tone is never cut off', () => {
  const { synth, ctx, release, wait } = setup();
  synth.playRingChime('classic');
  wait(60000);
  release();
  assert.equal(ctx.state, 'running');
  synth.playRingChime('classic', true);
  release();
  assert.equal(ctx.state, 'running', 'a single warning tone plays to its end');
  wait(8000);
  release();
  assert.equal(ctx.state, 'suspended');
});

test('nothing listens after the card is gone', () => {
  const { synth, ctx, release } = setup();
  synth.dispose();
  ctx.state = 'running';
  release();
  assert.equal(ctx.state, 'running');
});
