import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import puppeteer from 'puppeteer';

const files = new Map([
  ['/', ['mock.html', 'text/html; charset=utf-8']],
  ['/mock.js', ['mock.js', 'text/javascript; charset=utf-8']],
  ['/assets/mdi.js', ['node_modules/@mdi/js/mdi.js', 'text/javascript; charset=utf-8']],
  ['/assets/roboto.woff2', ['node_modules/@fontsource-variable/roboto/files/roboto-latin-wght-normal.woff2', 'font/woff2']],
  ['/assets/camera-poster.png', ['camera-poster.png', 'image/png']],
  ['/chatassistant_card/chatassistant-card.js', [
    '../../custom_components/chatassistant/cards/chatassistant-card.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/xplora-chat.js', [
    '../../custom_components/chatassistant/cards/xplora-chat.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/icon.svg', ['../../custom_components/chatassistant/cards/icon.svg', 'image/svg+xml']],
]);

const viewports = {
  desktop: { width: 1200, height: 900, deviceScaleFactor: 1 },
  mobile: { width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true },
};

const cardSelector = 'home-assistant chatassistant-card';
const inCard = (selector) => `${cardSelector} >>> ${selector}`;

let browser;
let server;
let origin;

before(async () => {
  const assets = new Map();
  for (const [url, [path, contentType]] of files) {
    assets.set(url, { contentType, data: await readFile(join(import.meta.dirname, path)) });
  }
  server = createServer((request, response) => {
    const asset = assets.get(new URL(request.url, 'http://localhost').pathname);
    if (!asset) {
      response.writeHead(404).end();
      return;
    }
    response.writeHead(200, {
      'Content-Type': asset.contentType,
      'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:",
    }).end(asset.data);
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  origin = `http://127.0.0.1:${server.address().port}`;
  const args = ['--force-color-profile=srgb'];
  if (process.env.CA_UI_NO_SANDBOX === '1') args.push('--no-sandbox');
  browser = await puppeteer.launch({ headless: 'shell', args });
});

after(async () => {
  try {
    await browser?.close();
  } finally {
    if (server?.listening) await new Promise((resolve) => server.close(resolve));
  }
});

for (const [name, viewport] of Object.entries(viewports)) {
  test(`direct chat keeps unsent draft and avoids duplicate messages across WebSocket reconnect (${name})`, async () => {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    try {
      await page.setViewport(viewport);
      await page.setRequestInterception(true);
      page.on('request', (request) => {
        const url = new URL(request.url());
        if (url.origin === origin || url.protocol === 'data:' || url.protocol === 'blob:') {
          return request.continue();
        }
        return request.abort();
      });

      await page.goto(`${origin}/?theme=light`);
      await page.waitForFunction(() => window.uiMock?.connected);
      await page.waitForSelector(inCard('.ca-row:has([data-row-more="ui_demo_workshop"])'), { visible: true });

      const moreVisible = await page.$eval(
        inCard('[data-row-more="ui_demo_workshop"]'),
        (el) => el.getClientRects().length > 0,
      );
      if (moreVisible) {
        await page.click(inCard('[data-row-more="ui_demo_workshop"]'));
      }
      await page.waitForSelector(inCard('[data-chat="ui_demo_workshop"]'), { visible: true });
      await page.click(inCard('[data-chat="ui_demo_workshop"]'));

      await page.waitForSelector(inCard('#chatInput'), { visible: true });
      const titleBefore = await page.$eval(inCard('.chat-top-name'), (el) => el.textContent.trim());
      assert.equal(titleBefore, 'Demo-Werkstatt');

      const draft = 'Entwurf vor Verbindungsabbruch';
      await page.type(inCard('#chatInput'), draft);
      await page.$eval(inCard('#chatInput'), (input) => input.setSelectionRange(2, 7));

      // Wrap subscribeMessage on the active connection so we can deterministically await re-subscribe.
      await page.evaluate(() => {
        const conn = document.querySelector('home-assistant').hass.connection;
        window.__caResubCount = 0;
        const origSubscribe = conn.subscribeMessage.bind(conn);
        conn.subscribeMessage = async (cb, msg, opts) => {
          const unsub = await origSubscribe(cb, msg, opts);
          if (msg && msg.type === 'chatassistant/subscribe_events') {
            window.__caResubCount += 1;
          }
          return unsub;
        };
        conn.dispatchEvent(new Event('disconnected'));
      });

      await page.evaluate(() => {
        document.querySelector('home-assistant').hass.connection.dispatchEvent(new Event('ready'));
      });

      await page.waitForFunction(() => window.__caResubCount >= 1 && window.uiMock?.connected);

      // User stays in the same direct chat and keeps the unsent draft.
      await page.waitForSelector(inCard('#chatInput'), { visible: true });
      const titleAfter = await page.$eval(inCard('.chat-top-name'), (el) => el.textContent.trim());
      assert.equal(titleAfter, 'Demo-Werkstatt');
      const draftAfter = await page.$eval(inCard('#chatInput'), (el) => el.value);
      assert.equal(draftAfter, draft);
      assert.deepEqual(await page.$eval(inCard('#chatInput'), (input) => ({
        selection: [input.selectionStart, input.selectionEnd],
        focused: input.getRootNode().activeElement === input,
      })), { selection: [2, 7], focused: true });

      // Incoming message after reconnect must appear exactly once.
      const incomingText = 'Hallo nach Reconnect';
      await page.evaluate((text) => window.uiMock.receiveChat(text, 'reconnect-msg-1'), incomingText);
      await page.waitForFunction(
        (host, text) => {
          const list = document.querySelector(host)?.shadowRoot?.querySelector('#chatList');
          return list && list.textContent.includes(text);
        },
        {},
        cardSelector,
        incomingText,
      );

      const occurrences = await page.$eval(
        inCard('#chatList'),
        (list, text) => [...list.querySelectorAll('.chat-bubble, .chat-msg, li, div')]
          .filter((el) => el.children.length === 0 && el.textContent.includes(text))
          .length,
        incomingText,
      );
      assert.equal(occurrences, 1, `Expected '${incomingText}' exactly once, got ${occurrences}`);
      assert.equal(await page.$eval(inCard('#chatInput'), (el) => el.value), draft);
    } finally {
      await page.close();
    }
  });
}
