// The waiting call in the real card: the row, the question, and the call only after a tap.
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { test } from 'node:test';
import puppeteer from 'puppeteer';

const local = { '/': 'mock.html', '/mock.js': 'mock.js', '/assets/mdi.js': 'node_modules/@mdi/js/mdi.js' };
const types = { html: 'text/html', js: 'text/javascript', mjs: 'text/javascript' };

test('wartender Anruf in der Karte', async () => {
  const server = createServer(async (request, response) => {
    const { pathname } = new URL(request.url, 'http://localhost');
    const path = local[pathname] ?? (/^\/chatassistant_card\/[\w.-]+$/.test(pathname)
      ? `../../custom_components/chatassistant/cards/${pathname.split('/').pop()}` : '');
    try {
      const data = await readFile(join(import.meta.dirname, path));
      response.writeHead(200, { 'Content-Type': `${types[path.split('.').pop()] ?? 'application/octet-stream'}; charset=utf-8` }).end(data);
    } catch { response.writeHead(404).end(); }
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const browser = await puppeteer.launch({ headless: 'shell', args: process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [] });
  try {
    for (const [name, viewport] of [['mobile', { width: 360, height: 740 }], ['desktop', { width: 1200, height: 900 }]]) {
      const page = await browser.newPage();
      await page.setViewport(viewport);
      const cdp = await page.createCDPSession();
      await cdp.send('Emulation.setLocaleOverride', { locale: 'de_DE' });
      await page.evaluateOnNewDocument(() => Object.defineProperty(navigator, 'language', { value: 'de-DE' }));
      await page.goto(`http://127.0.0.1:${server.address().port}/`);
      const card = 'home-assistant chatassistant-card >>> ';
      const wish = `${card}[data-call-wish="ui_demo_studio"]`;
      await page.waitForSelector(wish);
      assert.equal(await page.$(`${card}[data-call-wish="ui_demo_workshop"]`), null, 'a free station has its normal buttons');
      await page.evaluate(() => {
        const engine = window.__caRuntime.engine;
        const { _hass: hass } = engine;
        const callWS = hass.callWS.bind(hass);
        window.sent = [];
        window.called = [];
        hass.callWS = async (message) => {
          if (!message.type.includes('/call_wish/')) return callWS(message);
          window.sent.push(message);
          return message.answer === 'now' ? { call: { target_id: 'ui_demo_workshop', call_mode: 'audio' } } : { call: null };
        };
        engine._startCall = (...args) => window.called.push(args);
        window.emitWish = (event) => engine._onSignalingEvent({ event_type: 'call_wish', ...event });
      });
      await page.$eval(wish, (button) => button.click());
      await page.waitForFunction(() => window.sent.length === 1);
      assert.deepEqual(await page.evaluate(() => [window.sent[0].type, window.sent[0].target_id, Boolean(window.sent[0].station_id)]),
        ['chatassistant/call_wish/add', 'ui_demo_studio', true]);

      await page.evaluate(() => window.emitWish({ action: 'list', wishes: [
        { wish_id: 'w1', target_id: 'ui_demo_studio', target_name: 'Demo-Atelier', call_mode: 'audio' }] }));
      await page.waitForSelector(`${card}[data-wish="w1"]`);
      assert.match(await page.$eval(wish, (button) => button.closest('.ca-row').textContent), /Anruf wartet/);

      await page.evaluate(() => window.emitWish({ action: 'ask', wish_id: 'w2', caller_id: 'x', caller_name: '<i>Kinderzimmer</i>', call_mode: 'audio' }));
      const bar = await page.waitForSelector(`${card}.ca-wish`);
      if (process.env.CA_WISH_SHOTS) await page.screenshot({ path: join(process.env.CA_WISH_SHOTS, `wish-${name}.png`) });
      assert.deepEqual(await bar.$$eval('button', (buttons) => buttons.map((b) => b.textContent)),
        ['Jetzt anrufen', 'In 10 Minuten', 'Heute nicht']);
      assert.equal(await bar.$('i'), null, 'names stay text');
      const boxes = await bar.$$eval('button', (buttons) => buttons.map((b) => b.getBoundingClientRect().toJSON()));
      for (const box of boxes) {
        assert.ok(box.height >= 44 && box.left >= 0 && box.right <= viewport.width && box.bottom <= viewport.height, JSON.stringify(box));
      }
      const rect = (selector) => page.$eval(card + selector, (element) => element.getBoundingClientRect().toJSON());
      assert.ok((await rect('.ca-toast')).bottom < (await rect('.ca-wish')).top, 'the notice does not cover the question');
      assert.deepEqual(await page.evaluate(() => window.called), []);
      await bar.$eval('button', (button) => button.click());
      await page.waitForFunction(() => window.called.length === 1);
      assert.deepEqual(await page.evaluate(() => window.called[0]), ['ui_demo_workshop', '<i>Kinderzimmer</i>', 'audio']);
      await page.close();
    }
  } finally {
    await browser.close();
    server.close();
  }
});
