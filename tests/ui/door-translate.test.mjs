// Interpreting at the door: choose a language, read, answer, speak and leave.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const root = new URL('../../custom_components/chatassistant/cards/', import.meta.url);
const module = await readFile(new URL('door-translate.mjs', root), 'utf8');
const card = await readFile(new URL('chatassistant-card.js', root), 'utf8');
const css = card.match(/const CA_CAMERA_CSS = `([^]*?)`;/)[1];

test('Übersetzen an der Tür', async (t) => {
  const server = createServer((req, res) => {
    if (req.url === '/door-translate.mjs') { res.setHeader('Content-Type', 'text/javascript'); res.end(module); return; }
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    res.end(`<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><style>
      :root { --ca-border: #cfd6df; --ca-r-sm: 10px; --ca-r-md: 14px; --ca-surface-1: #f3f5f8; --ca-fs-sm: 14px; --ca-fs-md: 16px;
        --card-background-color: #fff; --primary-text-color: #1c2430; --secondary-text-color: #5b6675; --ca-primary-fill: #1565c0; --ca-on-accent: #fff; }
      body { margin: 0; padding: 12px; font: 16px system-ui; background: #fff; color: var(--primary-text-color); } ${css}</style>
      <div class="ca-camera-actions"><section id="host"></section></div>`);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
      ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  t.after(async () => { await browser.close(); server.close(); });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', (err) => errors.push(err));
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.evaluate(async () => {
    const { openTranslate } = await import('/door-translate.mjs');
    const connection = Object.assign(new EventTarget(), {
      async subscribeMessage(callback, message, options) {
        Object.assign(window, { started: message, options, push: callback });
        if (window.refuse) throw { code: window.refuse };
        return async () => { window.stopped = (window.stopped || 0) + 1; };
      },
    });
    Object.assign(window, { sent: [], toasts: [], active: [], mutes: [], connection });
    const hass = { connection, async callWS(message) { window.sent.push(message); if (window.fail) throw new Error('no'); } };
    window.view = openTranslate(document.getElementById('host'), {
      hass: () => hass, stationId: 'st', lang: 'de',
      capture: (wanted) => navigator.mediaDevices.getUserMedia(wanted),
      base64: (bytes) => { window.bytes = bytes.length; return 'pcm'; },
      toast: (text) => window.toasts.push(text), onActive: (on) => window.active.push(on), onMute: (on) => window.mutes.push(on),
      camera: { id: 'front', translate: {
        home: 'de', text: true, voice: true,
        languages: ['en', 'pl', 'tr', 'ro', 'uk', 'ru', 'fr', 'es'].map((code) => ({ code, hear: code !== 'ru' })),
        phrases: [['leave', 'Bitte legen Sie das Paket vor die Tür.'], ['coming', 'Ich komme gleich.'], ['wait', 'Bitte warten Sie einen Moment.']]
          .map(([key, text]) => ({ key, text })),
      } },
    });
  });
  const text = (selector) => page.$eval(selector, (el) => el.innerText);
  const state = (phase, lines = [], language = 'pl') => page.evaluate((data) => window.push(data), { event_id: 'e1', phase, language, lines });
  assert.equal(await page.$eval('[data-language=pl]', (el) => el.innerText), 'Polnisch');
  assert.match(await text('[data-language=ru]'), /nur Ansagen/);
  assert.equal(await page.$$eval('select option', (list) => list.length), 3);
  assert.equal(await page.$eval('form', (el) => el.checkVisibility()), false);

  await page.click('[data-language=pl]');
  assert.deepEqual(await page.evaluate(() => [window.started.action, window.started.value, window.started.profile_id, window.options.resubscribe, window.active]),
    ['start', 'pl', 'front', false, [true]]);
  await state('listening', [
    { who: 'guest', text: 'Ich habe ein Paket <b>für</b> Ihren Nachbarn.', other: 'Mam paczkę dla sąsiada.', state: 'done' },
    { who: 'home', text: 'Bitte legen Sie das Paket vor die Tür.', other: 'Proszę zostawić paczkę pod drzwiami.', state: 'spoken' },
    { who: 'guest', text: '', other: 'Do widzenia', state: 'untranslated' },
  ]);
  const log = await text('.ca-translate-log');
  assert.match(log, /<b>für<\/b>/, 'Fremder Text darf nie HTML werden');
  assert.match(log, /✓ gesprochen/);
  assert.match(log, /Do widzenia[^]*Übersetzung nicht möglich/);
  const layout = await page.evaluate(() => ({
    wide: document.documentElement.scrollWidth > innerWidth,
    small: [...document.querySelectorAll('button, input, select')].filter((el) => el.checkVisibility() && el.offsetHeight < 44).length,
  }));
  assert.deepEqual(layout, { wide: false, small: 0 });
  if (process.env.CA_SHOTS) {
    await mkdir(process.env.CA_SHOTS, { recursive: true });
    await page.screenshot({ path: `${process.env.CA_SHOTS}/door-translate.png`, fullPage: true });
  }

  await page.click('[data-phrase=leave]');
  await page.type('input', 'Danke');
  await page.click('[type=submit]');
  await page.waitForFunction(() => document.querySelector('input').value === '');
  // A refused answer stays in the field.
  await page.evaluate(() => { window.fail = true; });
  await page.type('input', 'Moment');
  await page.click('[type=submit]');
  await page.waitForFunction(() => window.toasts.length === 1);
  assert.equal(await page.$eval('input', (el) => el.value), 'Moment');
  await page.evaluate(() => { window.fail = false; });

  const speak = 'form [type=button]';
  assert.equal(await text(speak), 'Deutsch sprechen');
  await page.click(speak);
  await new Promise((resolve) => setTimeout(resolve, 700));
  await page.click(speak);
  await page.waitForFunction(() => window.sent.at(-1).action === 'audio');
  assert.ok(await page.evaluate(() => window.bytes > 4000 && window.bytes % 2 === 0));
  assert.deepEqual(await page.evaluate(() => window.mutes), [true, false]);

  await state('paused');
  await page.evaluate(() => [...document.querySelectorAll('button')].find((el) => el.textContent === 'Weiter zuhören').click());
  await page.click('[data-language=tr]');
  await page.waitForFunction(() => window.sent.at(-1).action === 'language');
  assert.deepEqual(await page.evaluate(() => window.sent.map((m) => [m.action, m.value, m.event_id])), [
    ['phrase', 'leave', 'e1'], ['text', 'Danke', 'e1'], ['text', 'Moment', 'e1'], ['audio', 'pcm', 'e1'], ['listen', '', 'e1'], ['language', 'tr', 'e1'],
  ]);

  // The end keeps the last words readable and offers a new start.
  await state('ended', [{ who: 'guest', text: 'Tschüss', other: 'Pa', state: 'done' }]);
  assert.match(await text('.ca-translate-log'), /Tschüss/);
  assert.deepEqual(await page.evaluate(() => [window.stopped, window.active]), [1, [true, false]]);
  assert.equal(await page.$eval('[data-language]', (el) => el.dataset.language), 'tr', 'Zuletzt benutzte Sprache steht vorn');

  await page.evaluate(() => { window.refuse = 'busy'; });
  await page.click('[data-language=pl]');
  await page.waitForFunction(() => window.toasts.at(-1).includes('spricht schon jemand'));
  await page.evaluate(() => { window.refuse = ''; });
  await page.click('[data-language=pl]');
  await state('listening');
  await page.evaluate(() => window.connection.dispatchEvent(new Event('disconnected')));
  assert.match(await page.evaluate(() => window.toasts.at(-1)), /unterbrochen/);
  await page.click('[data-language=pl]');
  await state('listening');
  await page.evaluate(() => window.view.dispose());
  assert.deepEqual(await page.evaluate(() => [window.stopped, window.active.at(-1), document.getElementById('host').childElementCount]), [3, false, 0]);
  assert.deepEqual(errors, []);
});
