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
  browser = await puppeteer.launch({
    headless: 'shell', args, executablePath: process.env.CA_UI_CHROMIUM || undefined,
  });
});

after(async () => {
  try {
    await browser?.close();
  } finally {
    if (server?.listening) await new Promise((resolve) => server.close(resolve));
  }
});

const inMessenger = (selector) => inCard(`chatassistant-messenger >>> ${selector}`);

async function chooseWallpaper(page, selector, color, type = 'image/png') {
  await page.$eval(selector, async (input, fill, mime) => {
    const canvas = document.createElement('canvas');
    canvas.width = 2100;
    canvas.height = 190;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = fill;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, mime));
    const transfer = new DataTransfer();
    transfer.items.add(new File([blob], 'local-source-image.png', { type: mime }));
    input.files = transfer.files;
    input.dispatchEvent(new Event('change'));
  }, color, type);
}

for (const [name, viewport] of Object.entries(viewports)) {
  const dark = name === 'mobile';
  test(`chat wallpapers inherit, preview, and reset in a real browser (${name}, ${dark ? 'dark' : 'light'})`, async () => {
    const page = await browser.newPage();
    page.setDefaultTimeout(6000);
    try {
      await page.setViewport(viewport);
      await page.setRequestInterception(true);
      page.on('request', (request) => {
        const url = new URL(request.url());
        return url.origin === origin || url.protocol === 'data:' || url.protocol === 'blob:'
          ? request.continue() : request.abort();
      });
      await page.goto(`${origin}/?theme=${dark ? 'dark&en' : 'light'}&messengers`);
      await page.waitForFunction(() => window.uiMock?.connected);
      await page.evaluate(() => {
        const host = document.querySelector('home-assistant');
        const items = new Map();
        window.backgroundWrites = [];
        window.backgroundOldBackend = false;
        const hass = host.hass;
        hass.fetchWithAuth = async (path, { headers, method = 'GET', body } = {}) => {
          if (path !== '/api/chatassistant/chat_background' || window.backgroundOldBackend) {
            return new Response(null, { status: 404 });
          }
          const scope = new URLSearchParams(headers['X-ChatAssistant-Background']);
          const kind = scope.get('kind');
          const key = `${kind}:${scope.get('module')}:${scope.get('chat')}`;
          const def = 'default:null:null';
          if (method === 'DELETE') {
            items.delete(key);
          } else if (method === 'PUT') {
            const opacity = headers['X-ChatAssistant-Opacity'];
            if (body) {
              const bitmap = await createImageBitmap(body);
              window.backgroundWrites.push([kind, bitmap.width, body.type, body.size, body instanceof File]);
              bitmap.close();
            }
            items.set(key, { blob: body || items.get(key)?.blob, opacity });
          } else {
            const item = items.get(key) || items.get(def);
            if (item) return new Response(item.blob, {
              headers: {
                'X-ChatAssistant-Opacity': item.opacity,
                'X-ChatAssistant-Inherited': String(!items.has(key)),
              },
            });
          }
          return new Response(null, { status: 204 });
        };
      });
      await page.locator(inCard('#tabSettings')).click();
      await page.locator(inCard('#setTab-chats')).click();
      await page.locator(inCard('#btnDefaultBackground')).click();
      const editor = '.ca-wallpaper-editor';
      await page.waitForSelector(inCard(`${editor} input[type=file]`), { visible: true });
      await chooseWallpaper(page, inCard(`${editor} input[type=file]`), 'red');
      await page.waitForSelector(inCard(`${editor} .ca-wallpaper-preview[data-wallpaper]`));
      await page.$eval(inCard(`${editor} input[type=range]`), (slider) => {
        slider.value = '58';
        slider.dispatchEvent(new Event('input'));
      });
      assert.equal(await page.$eval(inCard(`${editor} output`), (node) => node.textContent), '58%');
      const original = await page.$(inCard('#btnDefaultBackground'));
      await page.evaluate(() => window.uiMock.setChatNotificationFilters({ quiet: true }));
      await page.waitForFunction((button) => !button.isConnected, {}, original);
      await page.locator(inCard('.ca-dialog [data-act=ok]:enabled')).click();
      await page.waitForFunction((selector) => !document.querySelector(selector)._backgroundEditor, {}, cardSelector);
      assert.equal(await page.evaluate(() => window.backgroundWrites.length), 1);
      await page.waitForFunction(() => window.backgroundWrites.length === 1);
      const [write] = await page.evaluate(() => window.backgroundWrites);
      assert.deepEqual(write.slice(0, 3), ['default', 1920, 'image/jpeg']);
      assert.ok(write[3] <= 500_000 && !write[4]);

      await page.locator(inCard('#tabStations')).click();
      const more = inCard('[data-row-more="ui_demo_workshop"]');
      if (await page.$eval(more, (el) => el.getClientRects().length > 0)) await page.click(more);
      await page.locator(inCard('[data-chat="ui_demo_workshop"]')).click();
      await page.waitForSelector(inCard('#chatList[data-wallpaper]'));
      const directStyle = await page.$eval(inCard('#chatList'), (list) => {
        const drawer = list.closest('.chat-drawer');
        const header = drawer.querySelector('.chat-top');
        return {
          fits: header.scrollWidth === header.clientWidth && list.scrollWidth <= list.clientWidth,
          composerImage: getComputedStyle(drawer.querySelector('#chatBottom')).backgroundImage,
          historyImage: getComputedStyle(list).backgroundImage,
        };
      });
      assert.equal(directStyle.fits, true);
      assert.equal(directStyle.composerImage, 'none');
      assert.match(directStyle.historyImage, /blob:/);
      await page.locator(inCard('#btnDirectBackground')).click();
      await page.waitForSelector(inCard(`${editor} input[type=file]`));
      await chooseWallpaper(page, inCard(`${editor} input[type=file]`), 'blue');
      await page.locator(inCard('.ca-dialog [data-act=ok]:enabled')).click();
      await page.waitForFunction(() => window.backgroundWrites.length === 2);
      await page.locator(inCard('#btnDirectBackground')).click();
      await page.waitForSelector(inCard(`${editor} [data-reset]:not([hidden])`));
      await page.locator(inCard(`${editor} [data-reset]`)).click();
      await page.locator(inCard('#btnDirectBackground')).click();
      await page.waitForFunction((selector) => {
        const root = document.querySelector(selector).shadowRoot;
        return root.querySelector('.ca-wallpaper-editor output')?.value === '58%'
          && root.querySelector('.ca-wallpaper-editor [data-reset]')?.hidden;
      }, {}, cardSelector);
      await page.keyboard.press('Escape');
      await page.locator(inCard('#btnCloseChat')).click();

      await page.locator(inCard('#tabChat_telegram')).click();
      await page.locator(inMessenger('.chat[data-module="telegram"][data-id="demo-chat"]')).click();
      await page.waitForSelector(inMessenger('.msgs[data-wallpaper]'));
      await page.locator(inMessenger('.info-toggle')).click();
      await page.locator(inMessenger('[data-g="background"]')).click();
      await page.waitForSelector(inMessenger(`${editor} input[type=file]`));
      await chooseWallpaper(page, inMessenger(`${editor} input[type=file]`), 'green');
      await page.locator(inMessenger('.ca-dialog [data-act=ok]:enabled')).click();
      await page.waitForFunction(() => window.backgroundWrites.length === 3);
      assert.equal(await page.evaluate(() => window.backgroundWrites.at(-1)[0]), 'messenger');
      await page.locator(inMessenger('[data-g=close]')).click();
      await page.evaluate(() => {
        window.backgroundOldBackend = true;
        document.querySelector('home-assistant').hass.connection.dispatchEvent(new Event('ready'));
      });
      await page.waitForSelector(inMessenger('.msgs:not([data-wallpaper])'));
      assert.ok(await page.$eval(inMessenger('.composer'), (composer) => composer.getClientRects().length));
    } finally {
      await page.close();
    }
  });
}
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
