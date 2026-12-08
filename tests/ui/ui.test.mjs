import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import puppeteer from 'puppeteer';
import { capture, compare, writeBaselines } from './screenshots.mjs';

const files = new Map([
  ['/', ['mock.html', 'text/html; charset=utf-8']],
  ['/mock.js', ['mock.js', 'text/javascript; charset=utf-8']],
  ['/assets/mdi.js', ['node_modules/@mdi/js/mdi.js', 'text/javascript; charset=utf-8']],
  ['/assets/roboto.woff2', ['node_modules/@fontsource-variable/roboto/files/roboto-latin-wght-normal.woff2', 'font/woff2']],
  ['/chatassistant_card/chatassistant-card.js', [
    '../../custom_components/chatassistant/cards/chatassistant-card.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/icon.svg', ['../../custom_components/chatassistant/cards/icon.svg', 'image/svg+xml']],
]);
const themes = ['light', 'dark'];
const viewports = {
  desktop: { width: 1200, height: 900, deviceScaleFactor: 1 },
  mobile: { width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true },
};
const card = 'home-assistant chatassistant-card';
const inCard = (selector) => `${card} >>> ${selector}`;
const inDock = (selector) => `chatassistant-dock >>> ${selector}`;
const peerChat = '[data-chat="ui_demo_workshop"]';
const peerActions = '[data-row-more="ui_demo_workshop"]';
const update = process.argv.includes('--update');
const screenshots = new Map();
let passed = 0;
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
  if (update && passed === scenarios.length * themes.length * Object.keys(viewports).length) {
    await writeBaselines(screenshots);
  }
});

async function openMock(page, theme, viewport) {
  page.setDefaultTimeout(5000);
  await page.setViewport(viewport);
  const cdp = await page.createCDPSession();
  await cdp.send('Emulation.setLocaleOverride', { locale: 'de_DE' });
  await page.emulateTimezone('Europe/Berlin');
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
  await page.evaluateOnNewDocument(() => {
    const timestamp = Date.UTC(2026, 0, 15, 9, 30);
    const NativeDate = Date;
    window.Date = class extends NativeDate {
      constructor(...args) {
        super(...(args.length ? args : [timestamp]));
      }

      static now() {
        return timestamp;
      }
    };
  });
  await page.setRequestInterception(true);
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.origin === origin || url.protocol === 'data:' || url.protocol === 'blob:') {
      return request.continue();
    }
    return request.abort();
  });
  await page.goto(`${origin}/?theme=${theme}`);
  await waitForStart(page);
}

async function waitForStart(page) {
  await page.waitForFunction(() => window.uiMock?.connected);
  await page.waitForSelector(inCard(`.ca-row:has(${peerActions})`), { visible: true });
}

async function assertSettingsTab(page, active, keyboard = false) {
  const state = await page.$eval(card, (el) => {
    const root = el.shadowRoot;
    return {
      tabs: [...root.querySelectorAll('[data-set-tab]')].map((tab) => ({
        id: tab.dataset.setTab,
        selected: tab.getAttribute('aria-selected'),
        tabIndex: tab.tabIndex,
        controls: tab.getAttribute('aria-controls'),
      })),
      visible: [...root.querySelectorAll('.ca-set-panel')]
        .filter((panel) => panel.getClientRects().length > 0)
        .map((panel) => [panel.id, panel.getAttribute('aria-labelledby')]),
      focus: root.activeElement?.id,
    };
  });
  const expected = ['device', 'calls', 'remote', 'privacy'];
  assert.deepEqual(state.tabs, expected.map((id) => ({
    id,
    selected: String(id === active),
    tabIndex: id === active ? 0 : -1,
    controls: `setPanel-${id}`,
  })));
  assert.deepEqual(state.visible, [[`setPanel-${active}`, `setTab-${active}`]]);
  if (keyboard) assert.equal(state.focus, `setTab-${active}`);
}

const scenarios = [
  ['start', async (page, shot) => {
    await page.waitForSelector(inCard('#tabStations[aria-selected="true"]'), { visible: true });
    await shot('start');
  }],
  ['einstellungen', async (page, shot) => {
    await page.click(inCard('#tabSettings'));
    await assertSettingsTab(page, 'device');
    await shot('einstellungen-geraet');

    await page.click(inCard('#setTab-calls'));
    await assertSettingsTab(page, 'calls');
    await shot('einstellungen-anrufe');

    await page.keyboard.press('ArrowRight');
    await assertSettingsTab(page, 'remote', true);
    await shot('einstellungen-freunde');
    await page.keyboard.press('ArrowLeft');
    await assertSettingsTab(page, 'calls', true);
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowRight');
    await assertSettingsTab(page, 'privacy', true);

    await page.reload();
    await waitForStart(page);
    await page.click(inCard('#tabSettings'));
    await assertSettingsTab(page, 'privacy');
    await shot('einstellungen-datenschutz');
  }],
  ['klingelkarte', async (page, shot) => {
    await page.evaluate(() => window.uiMock.ring());
    await page.waitForSelector(inDock('#dockRing .ring-panel'), { visible: true });
    const caller = await page.$eval(inDock('.ring-name'), (el) => el.textContent);
    assert.equal(caller, 'Demo-Werkstatt');
    await page.waitForSelector(inDock('#ringAudio'), { visible: true });
    await page.waitForSelector(inDock('#ringReject'), { visible: true });
    await shot('klingelkarte');
  }],
  ['chat', async (page, shot) => {
    if (page.viewport().isMobile) await page.click(inCard(peerActions));
    await page.click(inCard(`${peerChat}:enabled`));
    await page.waitForSelector(inCard('#chatDrawer.open'), { visible: true });
    await page.evaluate(() => window.uiMock.receiveChat('Ist das Modell fertig?', 'demochat01'));
    await page.locator(inCard('#chatInput')).fill('Ja, es steht im Regal.');
    await page.keyboard.press('Enter');
    // Typing presence and the chat message both reach the mock over signaling.
    await page.waitForFunction(() => window.uiMock.sentMessages === 2);
    await page.evaluate(() => window.uiMock.receiveChat('Danke! Ich hole es später ab.', 'demochat02'));
    const messages = await page.$$eval(inCard('#chatList .chat-bubble'), (bubbles) =>
      bubbles.map((bubble) => bubble.textContent.replace(/\s+/g, ' ')));
    assert.equal(messages.length, 3);
    assert.match(messages[0], /Ist das Modell fertig\?/);
    assert.match(messages[1], /Ja, es steht im Regal\./);
    assert.match(messages[2], /Danke! Ich hole es später ab\./);
    await shot('chat');
  }],
];

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of themes) {
    for (const [scene, run] of scenarios) {
      test(`${scene} / ${size} / ${theme}`, async (t) => {
        const context = await browser.createBrowserContext();
        t.after(() => context.close());
        const page = await context.newPage();
        const pageErrors = [];
        page.on('pageerror', (error) => pageErrors.push(error.message));

        await openMock(page, theme, viewport);
        const comparisons = [];
        await run(page, async (view) => {
          const name = `${view}-${size}-${theme}`;
          const screenshot = await capture(page);
          if (update) {
            screenshots.set(name, screenshot);
          } else {
            try {
              await compare(name, screenshot);
            } catch (error) {
              comparisons.push(error);
            }
          }
        });
        assert.deepEqual(pageErrors, [], 'Browserfehler auf der Mock-Seite');
        assert.equal(comparisons.length, 0, comparisons.map((error) => error.message).join('\n\n'));
        passed += 1;
      });
    }
  }
}
