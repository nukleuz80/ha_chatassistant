// The noise filter for the parent devices with real audio in a browser.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const cards = new URL('../../custom_components/chatassistant/cards/', import.meta.url);
const source = await readFile(new URL('chatassistant-card.js', cards), 'utf8');
let server;
let browser;
let page;

before(async () => {
  server = createServer(async (req, res) => {
    const file = req.url.match(/^\/chatassistant_card\/babyphone\/(listen\.js|pcm\.js)/)?.[1];
    if (file) { res.setHeader('Content-Type', 'text/javascript'); res.end(await readFile(new URL(`babyphone/${file}`, cards))); return; }
    if (req.url === '/') { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><body>'); return; }
    res.statusCode = 404; res.end();
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--autoplay-policy=no-user-gesture-required', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  page = await browser.newPage();
  page.on('pageerror', (err) => { throw err; });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.evaluate((text) => {
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n window.Filter = CaListeningFilter; window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
  }, source.slice(0, source.indexOf('class ChatAssistantCard extends'))
    + source.slice(source.indexOf('function caEnTexts() {')));
});

after(async () => { await browser?.close(); server?.close(); });

test('noise gets quieter, and a stopped filter hands back the microphone', async () => {
  const result = await page.evaluate(async () => {
    const ctx = new AudioContext();
    const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
    const buffer = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = 0.01 * (2 * Math.random() - 1);
    const noise = ctx.createBufferSource();
    noise.buffer = buffer;
    noise.loop = true;
    const room = ctx.createMediaStreamDestination();
    noise.connect(room);
    noise.start();
    const level = async (track) => {
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 32768;
      ctx.createMediaStreamSource(new MediaStream([track])).connect(analyser);
      await wait(1200);
      const samples = new Float32Array(analyser.fftSize);
      analyser.getFloatTimeDomainData(samples);
      return 10 * Math.log10(samples.reduce((sum, v) => sum + v * v, 0) / samples.length);
    };
    const mic = room.stream.getAudioTracks()[0];
    const changes = [];
    const filter = new window.Filter('light', () => changes.push(Boolean(filter.track)));
    await filter.start(mic);
    while (!filter.track) await wait(100);
    await wait(1500);
    const [before, after] = await Promise.all([level(mic), level(filter.track)]);
    await filter.context.suspend();
    while (filter.track) await wait(100);
    await filter.context.resume();
    while (!filter.track) await wait(100);
    const { context } = filter;
    filter.close();
    return { before, after, changes, live: mic.readyState, state: context.state };
  });
  assert.ok(result.before - result.after > 7, JSON.stringify(result));
  assert.deepEqual(result.changes, [true, false, true, false]);
  assert.equal(result.live, 'live');
  assert.equal(result.state, 'closed');
});

test('a parent device switches the filter while the connection stays', async () => {
  const result = await page.evaluate(async () => {
    const until = async (check) => { while (!check()) await new Promise((resolve) => { setTimeout(resolve, 50); }); };
    const ctx = new AudioContext();
    const tone = ctx.createOscillator();
    const room = ctx.createMediaStreamDestination();
    tone.connect(room);
    tone.start();
    const mic = room.stream.getAudioTracks()[0];
    const monitor = Object.create(window.Monitor.prototype);
    const sender = { track: mic, replaceTrack: async (track) => { sender.track = track; } };
    const states = [];
    const session = {
      token: 'live', stream: room.stream, saver: { changed: () => states.push(session.filterOn) },
      panel: { querySelector: () => ({}) },
    };
    Object.assign(monitor, {
      session, nightKey: 'night', night: { denoise: 'strong' }, trackLive() {},
      peers: new Map([['mum', { getSenders: () => [sender] }]]),
    });
    const press = (on) => monitor.event({ action: 'music_command', token: 'live', command: 'filter', on });
    monitor.filterSound(session);
    await until(() => sender.track !== mic);
    await press(false);
    const off = [sender.track === mic, monitor.night.denoise, session.filter];
    await press(false);
    await press(true);
    await until(() => sender.track !== mic);
    const on = [session.filter.level, JSON.parse(localStorage.getItem('night')).denoise];
    session.filter.close();
    return { off, on, states, back: sender.track === mic, live: mic.readyState };
  });
  assert.deepEqual(result, { off: [true, 'off', null], on: ['strong', 'strong'], states: [false, true], back: true, live: 'live' });
});

test('the live view shows the switch only when the sender can filter', async () => {
  const result = await page.evaluate(async () => {
    const sent = [];
    let ok = true;
    const monitor = Object.create(window.Monitor.prototype);
    const root = document.createElement('div');
    root.innerHTML = '<label data-filter-row hidden><input data-filter type="checkbox"></label>';
    const row = root.firstChild;
    const box = row.firstChild;
    const session = { token: 'live', source: 'cam', remote: { show() {} }, filterRow: row };
    Object.assign(monitor, { views: new Map([['cam', session]]), trackLive() {}, error: () => sent.push('error'), send: async (action, data) => { sent.push(data); return ok; } });
    monitor.bindFilter(session, root);
    const state = (filter) => monitor.event({ action: 'music_state', token: 'live', source: 'cam', state: { filter } });
    await state(undefined);
    const old = row.hidden;
    await state(true);
    const shown = [row.hidden, box.checked];
    box.checked = false;
    await box.onchange();
    ok = false;
    box.checked = true;
    await box.onchange();
    return { old, shown, sent, checked: box.checked };
  });
  const data = { source: 'cam', token: 'live', command: 'filter' };
  assert.deepEqual(result, { old: true, shown: [false, true], sent: [{ ...data, on: false }, { ...data, on: true }, 'error'], checked: false });
});
