// The public page behind a QR door sign in a real browser: CSP, texts, call
// with a station, message after an unanswered ring. Home Assistant is mocked.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const html = await readFile(new URL('../../custom_components/chatassistant/door_page/index.html', import.meta.url), 'utf8');
const state = {};
let server;
let base;
let browser;

const read = async (req) => { const parts = []; for await (const part of req) parts.push(part); return Buffer.concat(parts); };

before(async () => {
  server = createServer(async (req, res) => {
    const body = await read(req);
    if (req.method === 'GET') {
      if (req.url === '/station') { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html>'); return; }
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
