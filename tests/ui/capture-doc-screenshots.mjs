import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import puppeteer from 'puppeteer';
import { capture } from './screenshots.mjs';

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
const outDir = join(import.meta.dirname, '..', '..', 'images');

const server = createServer(async (request, response) => {
  const pathname = new URL(request.url, 'http://localhost').pathname;
  const entry = files.get(pathname);
  if (!entry) {
    response.writeHead(404).end();
    return;
  }
  const [rel, contentType] = entry;
  const data = await readFile(join(import.meta.dirname, rel));
  response.writeHead(200, {
    'Content-Type': contentType,
    'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:",
  }).end(data);
});

await mkdir(outDir, { recursive: true });
server.listen(0, '127.0.0.1');
await once(server, 'listening');
const origin = `http://127.0.0.1:${server.address().port}`;
const args = ['--force-color-profile=srgb', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'];
if (process.env.CA_UI_NO_SANDBOX === '1') args.push('--no-sandbox');
const browser = await puppeteer.launch({ headless: 'shell', args });

async function openDemo(page, viewport) {
  page.setDefaultTimeout(5000);
  await page.setViewport(viewport);
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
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
}

async function assertFitsViewport(page, label) {
  const fit = await page.evaluate((host) => {
    const el = document.querySelector(host);
    const rect = el.getBoundingClientRect();
    return {
      docOverflow: document.documentElement.scrollWidth > window.innerWidth,
      leftOk: rect.left >= -1,
      rightOk: rect.right <= window.innerWidth + 1,
      width: rect.width,
      innerWidth: window.innerWidth,
    };
  }, cardSelector);
  assert.equal(fit.docOverflow, false, `${label}: horizontal overflow detected`);
  assert.ok(fit.leftOk && fit.rightOk, `${label}: card clipped (${fit.width} > ${fit.innerWidth})`);
}

async function saveShot(page, name, viewportName) {
  if (viewportName === 'mobile') await assertFitsViewport(page, name);
  const png = await capture(page);
  const target = join(outDir, `${name}.png`);
  await writeFile(target, png);
  console.log('Saved', target);
}

try {
  for (const [vpName, vp] of Object.entries(viewports)) {
    // 1. Start view
    {
      const page = await browser.newPage();
      await openDemo(page, vp);
      await saveShot(page, `doc_start_${vpName}`, vpName);
      await page.close();
    }

    // 2. Direct chat view with fictional message
    {
      const page = await browser.newPage();
      await openDemo(page, vp);
      const moreVisible = await page.$eval(
        inCard('[data-row-more="ui_demo_workshop"]'),
        (el) => el.getClientRects().length > 0,
      );
      if (moreVisible) await page.click(inCard('[data-row-more="ui_demo_workshop"]'));
      await page.waitForSelector(inCard('[data-chat="ui_demo_workshop"]'), { visible: true });
      await page.click(inCard('[data-chat="ui_demo_workshop"]'));
      await page.waitForSelector(inCard('#chatInput'), { visible: true });
      await page.evaluate(() => window.uiMock.receiveChat('Hallo! Das Essen ist gleich fertig.', 'doc-demo-1'));
      await page.waitForFunction(
        (host) => document.querySelector(host)?.shadowRoot?.querySelector('#chatList')?.textContent.includes('Essen'),
        {},
        cardSelector,
      );
      await saveShot(page, `doc_direct_chat_${vpName}`, vpName);
      await page.close();
    }

    // 3. Active call / house conference view
    {
      const page = await browser.newPage();
      await openDemo(page, vp);
      await page.waitForSelector(inCard('#btnJoinHauskonferenz'), { visible: true });
      await page.click(inCard('#btnJoinHauskonferenz'));
      await page.waitForSelector(inCard('#btnHangup'), { visible: true });
      await saveShot(page, `doc_call_${vpName}`, vpName);
      await page.close();
    }
  }
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
