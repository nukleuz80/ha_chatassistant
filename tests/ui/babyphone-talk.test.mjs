// Talking from the parent device to the nursery over real WebRTC connections in
// a browser. Home Assistant is a small stand-in that hands out the turn.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const source = await readFile(new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
let server;
let browser;
let page;

before(async () => {
  server = createServer((req, res) => {
    if (req.url === '/chatassistant-card.js') { res.setHeader('Content-Type', 'text/javascript'); res.end(source); return; }
    if (req.url === '/') { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><meta name="viewport" content="width=device-width"><body style="--primary-color:#0288d1;--card-background-color:#fff;--primary-text-color:#222">'); return; }
    res.statusCode = 404; res.end();
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
      ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  page = await browser.newPage();
  page.on('pageerror', (err) => { throw err; });
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const code = source.slice(0, source.indexOf('class ChatAssistantCard extends'))
    + source.slice(source.indexOf('function caEnTexts() {'));
  await page.evaluate((text) => {
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
  }, code);
});

after(async () => { await browser?.close(); server?.close(); });

const setup = (options) => page.evaluate(async ({ oldSender, oldViewer }) => {
  window.monitors?.forEach((m) => m.close(false));
  const card = (id) => ({ _stationId: id, _hass: { connection: new EventTarget(), states: {}, user: { id: 'u' } }, _stations: [{ station_id: 'cam', name: 'Kinderzimmer' }, { station_id: 'mum', name: 'Küche' }], _initialIceServers: [], _uiRoot: () => document.body });
  const [cam, mum] = window.monitors = [new window.Monitor(card('cam')), new window.Monitor(card('mum'))];
  const log = window.log = [];
  if (oldViewer) mum.canTalk = () => false;
  cam.send = async (action, data) => {
    log.push('cam ' + action);
    if (action === 'offer') void mum.event({ action, peer: 'cam', token: 'live', sdp: data.sdp, ...(data.talk && { talk: true }) });
    if (action === 'weights') return null;
    return true;
  };
  mum.send = async (action, data) => {
    log.push('mum ' + action);
    if (action === 'watch' || action === 'resume') {
      setTimeout(() => cam.event({ action: 'watch', peer: 'mum', token: 'live', video: data.video, ...(data.talk && !oldSender && { talk: true }) }), 0);
      return {};
    }
    if (action === 'answer') void cam.event({ action, peer: 'mum', token: 'live', sdp: data.sdp });
    if (action === 'talk') void cam.event({ action, peer: 'mum', token: 'live', seconds: 60, quiet: 2, volume: data.volume });
    if (action === 'talk_end') void cam.event({ action, token: 'live', quiet: 0.5 });
    return true;
  };
  await cam.start({ token: 'live', targets: ['mum'], detect: ['baby'], sensitivity: 90, duration: 1, cooldown: 1, cry_sensitivity: 'medium', cry_prefilter: 'auto' });
  await mum.watch('cam', 'live');
}, options);

// The parent device can be connected a moment before the nursery has applied the answer.
const connected = () => page.waitForFunction(() => window.monitors[1].views.get('cam')?.connected && window.monitors[1].views.get('cam').media.srcObject?.getAudioTracks().length
  && window.monitors[0].peers.get('mum')?.getTransceivers().every((t) => t.currentDirection));
// What really arrives in the nursery within 2.5 seconds, measured at the receiving end
const arriving = () => page.evaluate(async () => {
  const pc = window.monitors[0].peers.get('mum');
  const read = async () => {
    let result = { packets: 0, energy: 0 };
    (await pc.getStats()).forEach((r) => { if (r.type === 'inbound-rtp' && r.kind === 'audio') result = { packets: r.packetsReceived, energy: r.totalAudioEnergy }; });
    return result;
  };
  const start = await read();
  await new Promise((resolve) => setTimeout(resolve, 2500));
  const end = await read();
  return { packets: end.packets - start.packets, energy: end.energy - start.energy };
});
const SILENCE = { packets: 0, energy: 0 };

test('Gedrückt halten überträgt die Stimme ins Kinderzimmer, Loslassen gibt das Mikrofon frei', async () => {
  await setup({});
  await connected();
  assert.deepEqual(await arriving(), SILENCE, 'silent before');
  const button = await page.evaluateHandle(() => window.monitors[1].views.get('cam').talkButton);
  const box = await button.boundingBox();
  assert.ok(box.height >= 44 && box.width > 200);
  // The slider for the own voice sits below the button.
  const slider = await page.evaluate(() => {
    const [input] = window.monitors[1].views.get('cam').talkBox.querySelectorAll('[data-voice-level]');
    const before = input.value;
    input.value = '40';
    input.dispatchEvent(new Event('input'));
    const { width, height, right } = input.getBoundingClientRect();
    return { before, text: input.nextElementSibling.textContent, height, wide: width > 150, fits: right <= innerWidth };
  });
  assert.deepEqual(slider, { before: '70', text: '40 %', height: 44, wide: true, fits: true });
  const mine = () => page.evaluate(() => { const s = window.monitors[1].views.get('cam'); return { muted: s.media.muted, state: s.talkButton.dataset.state, live: s.voice?.track?.readyState }; });
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.waitForFunction(() => window.monitors[1].views.get('cam').talkButton.dataset.state === 'on');
  assert.deepEqual(await mine(), { muted: true, state: 'on', live: 'live' });
  const voice = await arriving();
  assert.ok(voice.packets > 50 && voice.energy > 0.001, `the voice arrives: ${JSON.stringify(voice)}`);
  assert.deepEqual(await page.evaluate(() => { const a = window.monitors[0].session.voiceOut; return [a.paused, a.muted, a.volume]; }), [false, false, 0.4]);
  assert.ok(await page.evaluate(() => performance.now() < window.monitors[0].session.talking));
  await page.waitForFunction(() => !window.monitors[1].views.get('cam').hearing.hidden);
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/baby-talk.png` });
  await page.evaluate(() => { window.track = window.monitors[1].views.get('cam').voice.track; });
  await page.mouse.up();
  await page.waitForFunction(() => window.monitors[1].views.get('cam').talkButton.dataset.state === 'off');
  assert.equal(await page.evaluate(() => window.track.readyState), 'ended');
  assert.equal((await mine()).muted, false);
  assert.equal(await page.evaluate(() => window.monitors[0].session.voiceOut), null);
  await new Promise((resolve) => setTimeout(resolve, 500));
  // Not one packet leaves the parent device any more. The receiver itself fades
  // the last sound out for about a second, without anything arriving.
  assert.equal((await arriving()).packets, 0, 'nothing is sent any more');
  assert.deepEqual(await arriving(), SILENCE, 'silent again');
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/baby-quiet.png` });
  // The monitor itself never reconnected for this
  assert.equal(await page.evaluate(() => window.log.filter((x) => x === 'cam offer').length), 1);
});

test('Auf iPhone und iPad regelt der Audiokontext, wie laut die Stimme ist', async () => {
  await setup({});
  await connected();
  // Those browsers ignore the volume of an element and always report 1.
  const out = await page.evaluate(async () => {
    const [cam, mum] = window.monitors;
    const audio = cam.session.panel.querySelector('[data-voice]');
    Object.defineProperty(audio, 'volume', { get: () => 1, set() {} });
    const peak = async (level) => {
      mum.views.get('cam').voiceLevel = level;
      await mum.startTalk(mum.views.get('cam'));
      const [, gain] = cam.session.voiceNodes;
      const analyser = cam.session.context.createAnalyser();
      gain.connect(analyser);
      const data = new Float32Array(analyser.fftSize);
      let max = 0;
      for (let i = 0; i < 60; i++) {
        await new Promise((resolve) => setTimeout(resolve, 50));
        analyser.getFloatTimeDomainData(data);
        max = Math.max(max, ...data.map(Math.abs));
      }
      const { muted } = audio;
      mum.stopTalk(mum.views.get('cam'));
      await new Promise((resolve) => setTimeout(resolve, 100));
      return { max, muted, nodes: cam.session.voiceNodes };
    };
    return [await peak(90), await peak(20)];
  });
  assert.ok(out.every((x) => x.muted && x.nodes === null), JSON.stringify(out));
  assert.ok(out[0].max > 0.01 && out[1].max > 0 && out[1].max < out[0].max / 2, JSON.stringify(out));
});

for (const [name, options] of [['alte Karte im Kinderzimmer', { oldSender: true }], ['alte Karte am Elterngerät', { oldViewer: true }]]) {
  test(`Mit ${name} läuft das Babyphone wie bisher, ohne Knopf`, async () => {
    await setup(options);
    await connected();
    const state = await page.evaluate(() => {
      const [cam, mum] = window.monitors;
      return { hidden: mum.views.get('cam').talkBox.hidden, way: cam.peers.get('mum').getTransceivers().map((t) => t.currentDirection) };
    });
    assert.deepEqual(state, { hidden: true, way: ['sendonly'] });
  });
}
