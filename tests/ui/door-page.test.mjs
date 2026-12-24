// The public page behind a QR door sign in a real browser: CSP, texts, call
// with a station, message after an unanswered ring. Home Assistant is mocked.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const html = await readFile(new URL('../../custom_components/chatassistant/door_page/index.html', import.meta.url), 'utf8');
const module = await readFile(new URL('../../custom_components/chatassistant/cards/door-sign.mjs', import.meta.url), 'utf8');
const state = {};
let server;
let base;
let browser;

const read = async (req) => { const parts = []; for await (const part of req) parts.push(part); return Buffer.concat(parts); };

before(async () => {
  server = createServer(async (req, res) => {
    const body = await read(req);
    if (req.method === 'GET') {
      if (req.url === '/door-sign.mjs') { res.setHeader('Content-Type', 'text/javascript'); res.end(module); return; }
      if (req.url === '/station') { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><meta name="viewport" content="width=device-width">'); return; }
      res.setHeader('Content-Type', 'text/html; charset=utf-8');
      res.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'nonce-n'; style-src 'nonce-n'; connect-src 'self'; media-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'");
      res.end(html.replaceAll('{{nonce}}', 'n').replaceAll('{{name}}', 'Haustür'));
      return;
    }
    const action = req.url.split('/').pop();
    state.log.push(action);
    if (action !== 'ring') assert.equal(req.headers['x-visit'], 'token');
    let answer = {};
    if (action === 'ring') { state.media = JSON.parse(body).media; answer = { visit: 'token' }; }
    if (action === 'poll') answer = state.poll;
    if (action === 'answer') { state.answer = JSON.parse(body).sdp; state.poll = { state: 'talking' }; }
    if (action === 'text') state.text = JSON.parse(body).text;
    if (action === 'voice') state.voice = { type: req.headers['content-type'], body };
    if (state.limit && action === 'ring') res.statusCode = 429;
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify(answer));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  base = `http://127.0.0.1:${server.address().port}`;
  browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
      ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
});

after(async () => { await browser?.close(); server?.close(); });

async function open(lang = 'de-DE') {
  Object.assign(state, { log: [], poll: { state: 'ringing' }, answer: '', text: '', voice: null, limit: false });
  const page = await browser.newPage();
  page.problems = [];
  page.on('pageerror', (err) => page.problems.push(err.message));
  page.on('console', (msg) => { if (/Content Security Policy/i.test(msg.text())) page.problems.push(msg.text()); });
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.evaluateOnNewDocument((value) => { Object.defineProperty(navigator, 'language', { get: () => value }); }, lang);
  await page.goto(`${base}/api/chatassistant/door/code`);
  return page;
}
const status = (page, text) => page.waitForFunction((value) => document.getElementById('status').textContent.includes(value), { timeout: 15000 }, text);
const visible = (page, id) => page.$eval(`#${id}`, (el) => el.getClientRects().length > 0);

test('visitor talks to a station and hangs up', async () => {
  const page = await open();
  const station = await browser.newPage();
  await station.goto(`${base}/station`);
  await page.click('#ring');
  await status(page, 'Es klingelt');
  assert.equal(state.media, 'video');
  assert.equal(await visible(page, 'start'), false);
  const sdp = await station.evaluate(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: true });
    const pc = window.pc = new RTCPeerConnection();
    window.got = [];
    pc.ontrack = ({ track }) => window.got.push(track.kind);
    stream.getTracks().forEach((track) => pc.addTrack(track, stream));
    await pc.setLocalDescription();
    while (pc.iceGatheringState !== 'complete') await new Promise((r) => { setTimeout(r, 50); });
    return pc.localDescription.sdp;
  });
  state.poll = { state: 'offered', sdp, stun: [] };
  while (!state.answer) await new Promise((r) => { setTimeout(r, 100); });
  await station.evaluate((answer) => window.pc.setRemoteDescription({ type: 'answer', sdp: answer }), state.answer);
  await status(page, 'Verbunden');
  assert.deepEqual((await station.evaluate(() => window.got)).sort(), ['audio', 'video']);
  await page.waitForFunction(() => document.getElementById('remote').videoWidth > 0, { timeout: 10000 });
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/door-talk.png` });
  await page.click('#leave');
  await status(page, 'beendet');
  assert.ok(state.log.includes('leave'));
  assert.equal(await visible(page, 'start'), true);
  assert.deepEqual(page.problems, []);
  await station.close();
  await page.close();
});

test('nobody answers: written and spoken message', async () => {
  const page = await open('en-US');
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/door-start.png` });
  assert.equal(await page.$eval('#ring', (el) => el.textContent), 'Ring');
  for (const kind of ['text', 'voice']) {
    state.poll = { state: 'unavailable' };
    await page.click('#ring');
    await status(page, 'Nobody is available');
    if (kind === 'text') {
      if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/door-note.png` });
      await page.type('#text', 'Parcel next door');
      await page.click('#send');
    } else {
      await page.click('#voice');
      await new Promise((r) => { setTimeout(r, 1200); });
      await page.click('#voice');
    }
    await status(page, 'Thank you');
  }
  assert.equal(state.text, 'Parcel next door');
  assert.equal(state.voice.type, 'audio/webm');
  assert.equal(state.voice.body.subarray(0, 4).toString('hex'), '1a45dfa3');
  state.limit = true;
  await page.click('#ring');
  await status(page, 'not possible right now');
  assert.deepEqual(page.problems, []);
  await page.close();
});

test('without a microphone ringing still works', async () => {
  const page = await open();
  await page.evaluate(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('denied')); });
  await page.click('#ring');
  await status(page, 'Es klingelt');
  assert.equal(state.media, 'none');
  assert.match(await page.$eval('#hint', (el) => el.textContent), /Kein Mikrofon/);
  await page.close();
});

// The card's half of the call, with the real module and the real page
async function station(german = true) {
  const page = await browser.newPage();
  page.problems = [];
  page.on('pageerror', (err) => page.problems.push(err.message));
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.goto(`${base}/station`);
  await page.evaluate(async (de) => {
    const module = window.module = await import('/door-sign.mjs');
    window.sent = [];
    window.rings = [];
    window.answers = {};
    window.hass = {
      user: { is_admin: true }, locale: { language: 'en' },
      callWS: async (msg) => {
        window.sent.push(msg);
        const answer = window.answers[msg.action] || window.answers[msg.type.split('/').pop()];
        if (answer?.error) throw answer.error;
        return answer || {};
      },
    };
    window.door = new module.DoorSignCalls({
      hass: () => window.hass, stationId: () => 'tablet', german: () => de, blocked: () => false,
      ring: (on) => window.rings.push(on), media: (video) => navigator.mediaDevices.getUserMedia({ audio: true, video }),
    });
  }, german);
  return page;
}
const inside = (selector) => `body > div >>> ${selector}`;
const press = async (page, text) => {
  const buttons = await page.$$(inside('button'));
  for (const button of buttons) if (await button.evaluate((el) => el.textContent) === text) { await button.evaluate((el) => el.click()); return; }
  assert.fail(`no button ${text}`);
};
const says = (page, text) => page.waitForFunction((value) => [...document.querySelectorAll('body > div')].some((el) => el.shadowRoot?.textContent.includes(value)), { timeout: 15000 }, text);
const shot = async (page, name) => { if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/${name}.png` }); };

test('card and visitor page talk to each other', async () => {
  const page = await open();
  const card = await station();
  await page.click('#ring');
  await status(page, 'Es klingelt');
  await card.evaluate(() => {
    window.answers.accept = { media: 'video', relay_only: false, ice_servers: [] };
    window.door.handle({ action: 'ringing', visit_id: 'v', name: '<b>Haustür</b>', media: 'video' });
  });
  await says(card, '<b>Haustür</b>');
  await shot(card, 'card-ring');
  await press(card, 'Annehmen');
  await card.waitForFunction(() => window.sent.some((msg) => msg.action === 'offer'), { timeout: 15000 });
  state.poll = { state: 'offered', stun: [], sdp: await card.evaluate(() => window.sent.find((msg) => msg.action === 'offer').sdp) };
  while (!state.answer) await new Promise((r) => { setTimeout(r, 100); });
  await card.evaluate((sdp) => window.door.handle({ action: 'answer', visit_id: 'v', sdp }), state.answer);
  await says(card, 'Verbunden');
  await status(page, 'Verbunden');
  await card.waitForFunction(() => window.door.visit.video.videoWidth > 0 && !window.door.visit.video.hidden, { timeout: 10000 });
  await shot(card, 'card-talk');
  await press(card, 'Mikrofon aus');
  assert.equal(await card.evaluate(() => window.door.visit.stream.getAudioTracks()[0].enabled), false);
  assert.equal(await card.evaluate(() => window.door.visit.video.srcObject.active), true);
  await card.evaluate(() => window.door.handle({ action: 'ended', visit_id: 'v' }));
  await says(card, 'nicht mehr da');
  assert.deepEqual(await card.evaluate(() => window.rings), [true, false, false]);
  assert.deepEqual([...card.problems, ...page.problems], []);
  await card.close();
  await page.close();
});

test('without a reachable relay nothing is revealed', async () => {
  const card = await station();
  await card.evaluate(() => {
    window.answers.accept = { media: 'audio', relay_only: true, ice_servers: [{ urls: 'turn:127.0.0.1:9', username: 'u', credential: 'c' }] };
    window.answers.offer = { error: { code: 'relay_unreachable' } };
    window.door.handle({ action: 'ringing', visit_id: 'v', name: 'Haustür', media: 'audio' });
  });
  await press(card, 'Annehmen');
  await says(card, 'TURN-Server ist nicht erreichbar');
  assert.doesNotMatch(await card.evaluate(() => window.sent.find((msg) => msg.action === 'offer').sdp), /a=candidate/);
  await card.close();
});

test('administrator creates a sign and reads messages', async () => {
  const card = await station(false);
  await card.evaluate(() => {
    const qr = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="90" height="90"><path d="M10 10h30v30h-30zM50 50h30v30h-30z"/></svg>')}`;
    window.sign = { id: 's', name: 'Front door', stations: [], paused: false, url: 'https://home.example/api/chatassistant/door/x', qr };
    window.answers.list = { signs: [], relay_only: false };
    window.answers.sign_path = { path: '/voice' };
    window.answers.messages = { messages: [{ id: 'm', sign_name: 'Front door', created: 1798127192, text: '<img src=x>', voice: false }, { id: 'n', sign_name: 'Front door', created: 1798127100, text: '', voice: true }] };
    return window.module.openSigns({ hass: () => window.hass, german: false, stations: () => [{ station_id: 'tablet', name: 'Hall' }] });
  });
  await press(card, 'New sign');
  await says(card, 'two-factor authentication');
  const disabled = () => card.$$eval(inside('button.main'), (buttons) => buttons.map((button) => button.disabled));
  await card.type(inside('input[type=text]'), 'Front door');
  assert.deepEqual(await disabled(), [true]);
  await shot(card, 'card-setup');
  await card.click(inside('input[type=checkbox]:not([hidden] *)'));
  assert.deepEqual(await disabled(), [false]);
  await card.evaluate(() => { window.answers.list.signs = [window.sign]; });
  await press(card, 'Create sign');
  await says(card, 'Print');
  const saved = await card.evaluate(() => window.sent.find((msg) => msg.type.endsWith('/save')));
  assert.deepEqual([saved.accept_public, saved.name, saved.stations], [true, 'Front door', []]);
  await shot(card, 'card-sign');
  assert.ok(await card.evaluate(async () => (await window.module.signPng(window.sign, window.module.TEXTS.en)).size) > 1000);
  await press(card, 'New code');
  await says(card, 'All printed signs stop working');
  assert.ok(!await card.evaluate(() => window.sent.some((msg) => msg.type.endsWith('/change'))));
  await press(card, 'Yes');
  await card.waitForFunction(() => window.sent.some((msg) => msg.action === 'new_code'));
  await card.evaluate(() => {
    const frame = window.module.printSign(window.sign, window.module.TEXTS.en);
    frame.contentWindow.print = () => { window.printed = frame.contentDocument.body.textContent; };
  });
  await card.waitForFunction(() => window.printed);
  await press(card, 'Messages at the door');
  await says(card, '<img src=x>');
  await shot(card, 'card-messages');
  assert.deepEqual(card.problems, []);
  await card.close();
});
