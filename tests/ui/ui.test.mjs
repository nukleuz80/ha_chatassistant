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
  ['/assets/camera-poster.png', ['camera-poster.png', 'image/png']],
  ['/assets/friend-qr.png', ['friend-qr.png', 'image/png']],
  ['/assets/mock-sticker.webp', ['mock-sticker.webp', 'image/webp']],
  ['/assets/mock-animation.gif', ['mock-animation.gif', 'image/gif']],
  ['/assets/mock-animation.webm', ['mock-animation.webm', 'video/webm']],
  ['/chatassistant_card/chatassistant-card.js', [
    '../../custom_components/chatassistant/cards/chatassistant-card.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/xplora-chat.js', [
    '../../custom_components/chatassistant/cards/xplora-chat.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/jsqr.min.js', ['../../custom_components/chatassistant/cards/jsqr.min.js', 'text/javascript; charset=utf-8']],
  ['/chatassistant_card/door-sign.mjs', ['../../custom_components/chatassistant/cards/door-sign.mjs', 'text/javascript; charset=utf-8']],
  ['/chatassistant_card/door-translate.mjs', ['../../custom_components/chatassistant/cards/door-translate.mjs', 'text/javascript; charset=utf-8']],
  ['/chatassistant_card/doorbell-setup.mjs', ['../../custom_components/chatassistant/cards/doorbell-setup.mjs', 'text/javascript; charset=utf-8']],
  ['/chatassistant_card/system-check.mjs', ['../../custom_components/chatassistant/cards/system-check.mjs', 'text/javascript; charset=utf-8']],
  ['/chatassistant_card/icon.svg', ['../../custom_components/chatassistant/cards/icon.svg', 'image/svg+xml']],
  ['/chatassistant_card/babyphone/pcm.js', [
    '../../custom_components/chatassistant/cards/babyphone/pcm.js', 'text/javascript; charset=utf-8',
  ]],
]);
const themes = ['light', 'dark'];
const viewports = {
  desktop: { width: 1200, height: 900, deviceScaleFactor: 1 },
  mobile: { width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true },
};
const card = 'home-assistant chatassistant-card';
const inCard = (selector) => `${card} >>> ${selector}`;
const inDock = (selector) => `chatassistant-dock >>> ${selector}`;
const inMessenger = (selector) => inCard(`chatassistant-messenger >>> ${selector}`);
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
    if (request.url === '/matrix-avatar-test') {
      response.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      response.end('<!doctype html><main></main>');
      return;
    }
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
  // Pretend a mouse is attached: without one, `hover: none` changes the desktop pictures
  // depending on the machine. Touch viewports still override this.
  const args = ['--force-color-profile=srgb',
    '--blink-settings=primaryHoverType=2,availableHoverTypes=2,primaryPointerType=4,availablePointerTypes=4'];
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

async function openMock(page, theme, viewport, scene, { linkToXplora = false, transcriptLink = '' } = {}) {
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
        return timestamp + (window.uiClockOffset || 0);
      }
    };
    const setTimeout = window.setTimeout.bind(window);
    window.setTimeout = (callback, delay, ...args) => {
      if (delay === 120000 && new URLSearchParams(location.search).has('cameras')) {
        window.uiStopCamera = () => callback(...args);
      }
      return setTimeout(callback, delay, ...args);
    };
    const setInterval = window.setInterval.bind(window);
    window.setInterval = (callback, delay, ...args) => {
      if (delay === 20000 && new URLSearchParams(location.search).has('reaction_poll')) {
        window.uiReactionPoll = () => callback(...args);
      }
      return setInterval(callback, delay, ...args);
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
  const sceneQuery = {
    'report-logs': '&cameras&phone',
    'chat-tiles': '&shared_sensors&xplora_viewer&areas=chat,calls',
    'reload-stations': '&shared_sensors',
    'chat-only': '&shared_sensors=few&xplora_viewer&areas=chat&en',
    bereiche: '&cameras&phone&messengers&xplora&xplora_viewer&xplora_shared&areas=chat,xplora',
    kameras: '&cameras', 'klingel-einrichten': '&cameras', 'tuerklingel-dock': '&doorbell', uebersetzen: '&cameras&doorbell&translate',
    facebook: '&messengers&facebook',
    messenger: '&messengers', reactions: '&messengers&reactions',
    'reaction-poll': '&messengers&reaction_poll', activity: '&messengers&activity',
    edits: '&messengers&edits',
    deletions: '&messengers&deletions', 'messenger-sprachnachricht': '&messengers&deletions',
    forwards: '&messengers&forwards',
    batch: '&messengers&batch',
    parity: '&messengers&parity',
    tags: '&messengers&batch&search_info&en',
    'link-preview': '&messengers&link_previews=success',
    'link-preview-error': '&messengers&link_previews=error',
    'link-preview-disabled': '&messengers&link_previews=disabled',
    'link-preview-queue': '&messengers&link_previews=queue',
    'messenger-suche-info': '&messengers&search_info',
    'messenger-suche-info-en': '&messengers&search_info&en',
    'messenger-gruppen': '&messengers&search_info&group_contacts',
    'messenger-gruppe-anlegen': '&messengers&search_info&group_contacts&group_create',
    'messenger-gruppe-anlegen-en': '&messengers&search_info&group_contacts&group_create&en',
    'messenger-anhaenge': '&messengers&rich_attachments',
    'messenger-anhaenge-festnetz': '&messengers&rich_attachments&phone',
    'messenger-anhaenge-en': '&messengers&rich_attachments&en',
    xplora: '&xplora', 'xplora-choice': '&xplora&xplora_multiple',
    'xplora-viewer': '&xplora&xplora_viewer',
    'xplora-shared': '&xplora&xplora_viewer&xplora_shared',
    'transcript-suggestions': '&transcript_suggestions',
  };
  const tab = linkToXplora ? '&ca_tab=xplora'
    : transcriptLink ? `&ca_tab=transcripts&ca_transcript=${encodeURIComponent(transcriptLink)}` : '';
  await page.goto(`${origin}/?theme=${theme}${sceneQuery[scene] || ''}${tab}`);
  if (!linkToXplora && !transcriptLink) await waitForStart(page);
}

async function waitForCard(page, selector) {
  await page.waitForFunction((host, target) => document.querySelector(host).shadowRoot.querySelector(target), {}, card, selector);
}

async function waitForStart(page) {
  await page.waitForFunction(() => window.uiMock?.connected);
  await page.waitForSelector(inCard(`.ca-row:has(${peerActions})`), { visible: true });
}

async function assertSettingsTab(page, active, keyboard = false) {
  const state = await page.$eval(card, (el) => {
    const root = el.shadowRoot;
    return {
      isAdmin: el._hass.user.is_admin,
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
  if (state.isAdmin) expected.push('door');
  expected.push('help');
  assert.deepEqual(state.tabs, expected.map((id) => ({
    id,
    selected: String(id === active),
    tabIndex: id === active ? 0 : -1,
    controls: `setPanel-${id}`,
  })));
  assert.deepEqual(state.visible, [[`setPanel-${active}`, `setTab-${active}`]]);
  if (keyboard) assert.equal(state.focus, `setTab-${active}`);
}

async function scrollSettingsTabIntoView(page, active) {
  const fullyVisible = await page.$eval(inCard(`#setTab-${active}`), (tab) => {
    tab.scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'instant' });
    const bounds = tab.getBoundingClientRect();
    const strip = tab.closest('[role="tablist"]').getBoundingClientRect();
    return bounds.left >= strip.left && bounds.right <= strip.right;
  });
  assert.ok(fullyVisible, `Einstellungsreiter ${active} muss vollständig sichtbar sein`);
}

async function checkRingLayout(page, selector) {
  const layout = await page.$eval(selector, (panel) => {
    const buttons = [...panel.querySelectorAll('button')].filter((button) => button.checkVisibility());
    const rect = panel.getBoundingClientRect();
    return {
      fits: rect.left >= 0 && rect.right <= innerWidth && panel.scrollWidth <= panel.clientWidth,
      small: buttons.filter((button) => button.offsetWidth < 44 || button.offsetHeight < 44)
        .map((button) => button.id || button.className),
      blur: getComputedStyle(panel).backdropFilter,
    };
  });
  assert.deepEqual(layout, { fits: true, small: [], blur: 'none' });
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
    assert.equal(await page.$eval(inCard('#globalRingSummary'), el => el.textContent), 'Aus');
    await shot('einstellungen-anrufe');
    await page.focus(inCard('#btnOpenGlobalRing'));
    await page.keyboard.press('Enter');
    await page.waitForSelector(inCard('#globalRingDialog[open]'), { visible: true });
    const close = inCard('#btnCloseGlobalRing');
    assert.deepEqual(await page.$eval(close, el => {
      const css = getComputedStyle(el);
      return [el.offsetWidth, el.offsetHeight, css.borderRadius, css.padding, css.flexShrink,
        el.matches(':focus-visible'), css.boxShadow !== 'none'];
    }), [44, 44, '50%', '0px', '0', true, true]);
    await shot('einstellungen-alle-seiten');
    await page.keyboard.press('Escape');
    await page.waitForSelector(inCard('#btnOpenGlobalRing:focus'));
    await page.focus(inCard('#setTab-calls'));

    await page.keyboard.press('ArrowRight');
    await assertSettingsTab(page, 'remote', true);
    await scrollSettingsTabIntoView(page, 'remote');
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
    await scrollSettingsTabIntoView(page, 'privacy');
    await shot('einstellungen-datenschutz');
    await page.focus(inCard('#setTab-privacy'));
    await page.keyboard.press('ArrowRight');
    await assertSettingsTab(page, 'door', true);
    const link = inCard('#doorStatus a');
    await page.waitForSelector(link, { visible: true });
    assert.equal(await page.$eval(link, el => el.getAttribute('href')),
      '/config/integrations/integration/chatassistant');
    assert.equal(await page.$eval(link, el => el.offsetHeight >= 44), true);
    await scrollSettingsTabIntoView(page, 'door');
    await shot('einstellungen-tuerassistent');
    await page.focus(inCard('#setTab-door'));
    await page.keyboard.press('ArrowRight');
    await assertSettingsTab(page, 'help', true);
    await scrollSettingsTabIntoView(page, 'help');
    assert.deepEqual(await page.$$eval(inCard('#setPanel-help a'), links =>
      links.map(a => [a.href, a.target, a.rel])), [
      ['https://github.com/nukleuz80/ha_chatassistant/issues/new/choose', '_blank', 'noopener noreferrer'],
      ['https://matrix.to/#/#chatassistant:matrix.org', '_blank', 'noopener noreferrer'],
    ]);
    await shot('einstellungen-hilfe');
    await page.evaluate(() => {
      window.uiMock.doorStatus = [
        { name: 'Haustür', mode: 'autonomous', missing: 'speech', missing_all: ['serial', 'speech'] },
        { name: 'Hintertür', mode: 'assisted', missing: '', missing_all: [] },
      ];
    });
    await page.click(inCard('#setTab-door'));
    await page.waitForSelector(inCard('#doorStatus .ca-set-text'), { visible: true });
    // The device settings scenario also checks the door tab. Show one repair at a time.
    const doorStatus = () => page.$eval(inCard('#doorStatus'), el => el.textContent);
    const repairLinks = () => page.$$eval(inCard('#doorStatus a'), links =>
      links.map(a => [a.getAttribute('href'), a.offsetHeight >= 44]));
    assert.match(await doorStatus(), /Autonom[^]*Haustür[^]*Seriennummer[^]*Klassische KI[^]*Hintertür/);
    assert.doesNotMatch(await doorStatus(), /Spracherkennung/);
    assert.deepEqual(await repairLinks(), [['/config/integrations/integration/chatassistant', true]]);
    assert.equal(await page.$eval(inCard('#doorStatus'), el => el.scrollWidth <= el.clientWidth), true);
    assert.equal(await page.$(inCard('#doorStatus input, #doorStatus button')), null);
    await scrollSettingsTabIntoView(page, 'door');
    await shot('einstellungen-tuerassistent-offen');
    await page.click(inCard('#setTab-help'));
    await page.evaluate(() => { window.uiMock.doorStatus[0].missing_all = ['speech']; });
    await page.click(inCard('#setTab-door'));
    await page.waitForSelector(inCard('#doorStatus .ca-set-text'), { visible: true });
    assert.match(await doorStatus(), /Spracherkennung/);
    assert.doesNotMatch(await doorStatus(), /Seriennummer/);
    assert.deepEqual(await repairLinks(), [['/config/voice-assistants/assistants', true]]);
  }],
  ['klingel-einrichten', async (page, shot) => {
    const setup = (selector) => `dialog[open] ${selector}`;
    const inSetup = (fn, ...args) => page.evaluate(`(${fn})(${['[...document.body.children].at(-1).shadowRoot', ...args.map((arg) => JSON.stringify(arg))].join(', ')})`);
    const click = (selector) => inSetup('(root, target) => root.querySelector(target).click()', selector);
    const step = async (number) => {
      await page.waitForFunction((n) => [...document.body.children].at(-1).shadowRoot
        ?.querySelector('dialog[open] header span')?.textContent === `${n} von 4`, {}, number);
      const layout = await inSetup(`(root) => {
        const main = root.querySelector('main');
        const small = [...root.querySelectorAll('button, select, .option')]
          .filter((item) => item.offsetHeight && item.offsetHeight < 44).length;
        return { wide: main.scrollWidth > main.clientWidth, small };
      }`);
      assert.deepEqual(layout, { wide: false, small: 0 });
    };
    await page.click(inCard('#tabSettings'));
    await page.click(inCard('#setTab-door'));
    await page.click(inCard('#btnDoorbellSetup'));
    await step(1);
    assert.equal(await inSetup("(root) => root.querySelector('input:checked').closest('label').querySelector('b').textContent"), 'Einfahrt');
    await click(setup('footer .main'));
    await step(2);
    // An entity with several kinds of events asks for the right one.
    const kinds = () => inSetup("(root) => [...root.querySelectorAll('main label.field select')].map((item) => [item.value, item.length])");
    await click(setup('.option:nth-child(2) input'));
    assert.deepEqual(await kinds(), []);
    await inSetup(`(root) => {
      const select = root.querySelector('.picker select');
      select.value = 'event.demo_door';
      select.dispatchEvent(new Event('change'));
    }`);
    assert.deepEqual(await kinds(), [['ring', 3]]);
    await step(2);
    await shot('klingel-einrichten-ereignisart');
    await click(setup('.option:nth-child(1) input'));
    assert.deepEqual(await kinds(), []);
    await click(setup('footer .main'));
    await step(3);
    assert.equal(await inSetup("(root) => root.querySelector('.option b').textContent"), 'Schloss <b>Haustür</b>');
    await click(setup('.option input'));
    await shot('klingel-einrichten-tueroeffner');
    await click(setup('footer .main'));
    await step(4);
    await click(setup('main button.wide'));
    await page.waitForFunction(() => [...document.body.children].at(-1).shadowRoot
      .querySelector('.status').textContent === 'Auf 2 Geräten angezeigt');
    await click(setup('footer .main'));
    await page.waitForFunction(() => window.uiMock.cameraCommands
      .some((message) => message.type === 'chatassistant/doorbell_setup/save'));
    const saved = await page.evaluate(() => window.uiMock.cameraCommands.at(-1));
    assert.equal(saved.opener, 'lock.demo_front');
    assert.equal(saved.lock_action, 'unlock');
    assert.equal(saved.trigger_entity, 'binary_sensor.demo_visitor');
    assert.equal(saved.card_button, false);

    await page.evaluate(() => window.uiMock.useCardButton());
    await page.click(inCard('[id="cam:demo_front"]'));
    await page.waitForSelector(inCard('#cameraRing'), { visible: true });
    assert.equal(await page.$eval(inCard('.ca-camera-view'), (view) => Boolean(view.querySelector('#cameraUnlock:not([hidden])'))), false);
    await page.click(inCard('#cameraRing'));
    await page.waitForFunction(() => window.uiMock.cameraCommands.at(-1).type === 'chatassistant/camera_ring');
  }],
  ['systemcheck', async (page, shot) => {
    const inCheck = (fn, ...args) => page.evaluate(`(${fn})(${['[...document.body.children].at(-1).shadowRoot', ...args.map((arg) => JSON.stringify(arg))].join(', ')})`);
    const click = (selector) => inCheck('(root, target) => root.querySelector(target).click()', selector);
    const suggestions = () => inCheck("(root) => [...root.querySelectorAll('section[data-check]')].map((item) => item.dataset.check)");
    await page.evaluate(() => {
      const call = { seconds: 300, saver: false, cpu: 41, bandwidth: 2, dropped: 1, loss: 4.8, rtt: 40, relay: false, width: 1280, height: 720, fps: 30 };
      localStorage.setItem('chatassistant_system_check', JSON.stringify({
        calls: [3, 2, 1].map((days) => ({ ...call, at: Date.now() - days * 86400000 })), hidden: {}, open: { calls: true },
      }));
      Object.defineProperty(navigator, 'permissions', { configurable: true, value: { query: async () => ({ state: 'granted' }) } });
      window.Notification = undefined;
    });
    await page.click(inCard('#tabSettings'));
    await page.click(inCard('#setTab-device'));
    await page.waitForSelector(inCard('.ca-check-dot'));
    await page.click(inCard('#btnSystemCheck'));
    await page.waitForFunction(() => [...document.body.children].at(-1).shadowRoot?.querySelectorAll('section[data-check]').length === 2);
    assert.deepEqual(await suggestions(), ['cpu', 'loss']);
    const layout = await inCheck(`(root) => ({
      wide: root.querySelector('main').scrollWidth > root.querySelector('main').clientWidth,
      small: [...root.querySelectorAll('button, summary')].filter((item) => item.offsetHeight && item.offsetHeight < 44).length,
    })`);
    assert.deepEqual(layout, { wide: false, small: 0 });
    await shot('systemcheck');

    await click('[data-check=cpu] .main');
    await page.waitForFunction(() => [...document.body.children].at(-1).shadowRoot.activeElement?.textContent === 'Rückgängig');
    assert.equal(await page.evaluate(() => localStorage.getItem('chatassistant_camera_saver')), '1');
    assert.match(await inCheck("(root) => root.querySelector('[data-camera]').textContent"), /Sparsam.*nach dem nächsten Videoanruf/);
    await click('[data-undo]');
    await page.waitForFunction(() => [...document.body.children].at(-1).shadowRoot.querySelector('[data-check=cpu] .main'));
    assert.equal(await page.evaluate(() => localStorage.getItem('chatassistant_camera_saver')), '0');

    for (const id of ['cpu', 'loss']) {
      await click(`section[data-check=${id}] button:last-child`);
      await page.waitForFunction((gone) => !([...document.body.children].at(-1).shadowRoot.querySelector(`section[data-check=${gone}]`)), {}, id);
    }
    assert.ok(await inCheck("(root) => root.querySelector('[data-none]')"));
    await click('.close');
    await page.waitForFunction((selector) => document.querySelector('home-assistant') && !document.querySelector(selector), {}, 'dialog[open]');
    assert.equal(await page.$(inCard('.ca-check-dot')), null);
  }],
  ['eingehender-anruf', async (page, shot) => {
    await page.evaluate(() => window.uiMock.ring());
    await page.waitForSelector(inCard('#btnAcceptVideo'), { visible: true });
    await checkRingLayout(page, inCard('.call-modal'));
    await shot('eingehender-anruf');
  }],
  ...['klingelkarte', 'klingelvollbild'].map((scene) => [scene, async (page, shot) => {
    await page.evaluate((style) => localStorage.setItem('chatassistant_ring_style', style),
      scene === 'klingelvollbild' ? 'full' : 'card');
    await page.evaluate(() => {
      localStorage.setItem('chatassistant_global_doorbell_ui_demo_tablet', '1');
      window.uiMock.leaveCard();
      window.uiMock.ring();
    });
    await page.waitForSelector(inDock('#dockRing .ring-panel'), { visible: true });
    const caller = await page.$eval(inDock('.ring-name'), (el) => el.textContent);
    assert.equal(caller, 'Demo-Werkstatt');
    await page.waitForSelector(inDock('#ringAudio'), { visible: true });
    await page.waitForSelector(inDock('#ringReject'), { visible: true });
    assert.equal(await page.$eval(inDock('#dockRing'), (el) => el.classList.contains('full')),
      scene === 'klingelvollbild');
    await checkRingLayout(page, inDock('.ring-panel'));
    await shot(scene);
    await page.click(inDock('#ringMin'));
    await page.waitForSelector(inDock('#dockReject'), { visible: true });
    await checkRingLayout(page, inDock('#dockPip'));
  }]),
  ['tuerklingel-dock', async (page, shot) => {
    await page.evaluate(() => window.uiMock.ringDoorbell());
    await page.waitForSelector(inDock('#dockDoorbell .doorbell-panel'), { visible: true });
    await page.waitForFunction(() => document.querySelector('chatassistant-dock').shadowRoot
      .querySelector('.doorbell-poster')?.naturalWidth > 0);
    assert.equal(await page.$eval(inDock('.doorbell-title'), (el) => el.textContent), 'Haustür');
    assert.equal(await page.$eval(inDock('#doorbellClose'), (el) => getComputedStyle(el).backgroundColor),
      'rgba(0, 0, 0, 0)');
    await checkRingLayout(page, inDock('.doorbell-panel'));
    await shot('tuerklingel-dock');
    const player = inDock('.doorbell-player webrtc-camera');
    await page.$eval(player, (el) => el.video.mock.playing());
    assert.equal(await page.$eval(inDock('.doorbell-status-text'), (el) => el.textContent), 'Live');
    await page.$eval(player, (el) => el.video.dispatchEvent(new Event('waiting')));
    assert.equal(await page.$eval(inDock('.doorbell-status-text'), (el) => el.textContent), 'Verbindet …');
    await page.$eval(player, (el) => el.video.mock.pause());
    await page.waitForSelector(inDock('.doorbell-play'), { visible: true });
    await page.click(inDock('.doorbell-play'));
    assert.equal(await page.$eval(inDock('.doorbell-status-text'), (el) => el.textContent), 'Live');
  }],
  ['kameras', async (page, shot) => {
    const doorbell = '[id="cam:demo_front"]';
    const camera = '[id="cam:demo_yard"]';
    await page.waitForSelector(inCard(camera), { visible: true });
    assert.deepEqual(await page.$$eval(inCard('[data-camera-tab]'), (tabs) => tabs.map((tab) => [
      tab.title, tab.getAttribute('aria-label'), tab.querySelector('ha-icon').getAttribute('icon'),
      tab.offsetWidth >= 44 && tab.offsetHeight >= 44,
    ])), [['Haustür', 'Haustür', 'mdi:doorbell-video', true], ['Hof', 'Hof', 'mdi:cctv', true]]);

    await page.click(inCard(doorbell));
    assert.equal(await page.$eval(inCard(doorbell), (tab) => tab.getAttribute('aria-controls')), 'caHomePanel');
    assert.equal(await page.$eval(inCard('#caHomePanel'), (pane) => pane.getAttribute('aria-labelledby')), 'cam:demo_front');
    const history = inCard('#cameraHistoryTitle');
    await waitForCard(page, '.ca-camera-events time');
    assert.equal(await page.$eval(history, el => el.textContent), 'Letzte Klingel-Ereignisse (2)');
    assert.equal(await page.$eval(inCard('.ca-camera-history'), el => el.open), false);
    await page.click(history);
    assert.deepEqual(await page.$$eval(inCard('.ca-camera-events tbody tr:has(td)'), rows =>
      rows.map(row => [...row.cells].map(cell => cell.textContent))), [
      ['00:24', 'Klingeln', 'Übergeben', '0'], ['18:24', 'Klingeln', 'Push fehlgeschlagen', '2'],
    ]);
    assert.deepEqual(await page.$$eval(inCard('th[scope=rowgroup]'), rows => rows.map(row => row.textContent)),
      ['Heute', '14.01.26']);
    assert.ok(await page.$eval(inCard('.ca-camera-history'), el => el.scrollWidth <= el.clientWidth));
    await page.click(inCard(camera));
    assert.equal(await page.$(inCard('#cameraTalk')), null);
    await page.click(inCard(doorbell));
    await page.waitForSelector(inCard('.ca-camera-history[open] td'), { visible: true });
    await page.click(history);
    const talk = inCard('#cameraTalk');
    assert.equal(await page.$eval(talk, el => el.textContent.trim()), 'Sprechen');
    await page.evaluate(() => {
      navigator.mediaDevices.getUserMedia = async () => {
        const stream = new AudioContext().createMediaStreamDestination().stream;
        window.uiMic = stream.getAudioTracks()[0];
        return stream;
      };
    });
    await page.click(talk);
    await waitForCard(page, '#cameraTalk[aria-pressed="true"]');
    assert.equal(await page.evaluate(() => window.uiLiveProfile), 'demo_front');
    await page.waitForFunction(() => window.uiRelay);
    assert.deepEqual(await page.evaluate(() => window.uiRelay), { id: 'demo', size: 4096 });
    await page.click(talk);
    assert.equal(await page.evaluate(() => window.uiMic.readyState), 'ended');
    await page.waitForFunction(() => document.querySelector('chatassistant-card').shadowRoot
      .querySelector('.doorbell-poster')?.naturalWidth > 0);
    await waitForCard(page, '.doorbell-media[data-phase="poster"] webrtc-camera');
    await shot('kamera-haustuer');
    assert.equal(await page.evaluate(() => window.uiMock.cameraCommands[0]?.type), 'chatassistant/camera_prepare');

    await page.evaluate(() => window.uiMock.ringDoorbell());
    await page.waitForSelector(inCard(`${doorbell}.ca-camera-ringing`));
    await page.waitForSelector(inDock('#dockDoorbell[hidden]'));
    await page.click(inCard('#cameraUnlock'));
    await page.waitForSelector(inCard('.ca-dialog [data-act="cancel"]'), { visible: true });
    await page.click(inCard('.ca-dialog [data-act="cancel"]'));
    assert.equal(await page.evaluate(() => window.uiMock.cameraCommands.length), 2);

    const first = await page.$(inCard('.doorbell-player webrtc-camera'));
    await page.evaluate(() => { window.uiClockOffset = 16000; });
    await waitForCard(page, '.doorbell-player ha-camera-stream');
    await page.$eval(inCard('.doorbell-player ha-camera-stream'), (player) => player.dispatchEvent(new Event('load')));
    assert.ok(await page.$(inCard('.doorbell-media[data-phase="poster"]')));
    const nativeVideo = inCard('.doorbell-player ha-camera-stream >>> video');
    await page.$eval(nativeVideo, (video) => video.mock.playing());
    await waitForCard(page, '.doorbell-media[data-phase="live"]');
    assert.ok(await first.evaluate((el) => !el.isConnected && el.closed));
    await page.$eval(nativeVideo, (video) => video.mock.pause());
    await page.waitForSelector(inCard('.doorbell-play'), { visible: true });
    await page.$eval(inCard('.doorbell-media'), (media) => media.dispatchEvent(new Event('fullscreenchange')));
    assert.deepEqual(await page.$eval(nativeVideo, (video) => video.mock.playCalls), [true, true]);
    assert.equal(await page.$eval(inCard('.doorbell-status-text'), (el) => el.textContent), 'Live');
    await page.click(inCard('#cameraSound'));
    await waitForCard(page, '#cameraSound[aria-pressed="true"]');
    await page.$eval(nativeVideo, (video) => {
      video.webkitDisplayingFullscreen = true;
      video.webkitExitFullscreen = () => { throw new DOMException('Fullscreen already ending'); };
    });
    await page.evaluate(() => window.uiStopCamera());
    await page.waitForSelector(inCard('#cameraResume'), { visible: true });
    await page.waitForSelector(inCard('.doorbell-player ha-camera-stream'), { hidden: true });
    await page.click(inCard('#cameraResume'));
    await waitForCard(page, '.doorbell-player webrtc-camera');

    const second = await page.$(inCard('.doorbell-player webrtc-camera'));
    await second.evaluate((player) => player.video.mock.playing());
    assert.deepEqual(await second.evaluate((player) => ({
      overlays: [...player.shadowRoot.querySelectorAll('.status, .mode, .controls, .live-indicator')]
        .filter((el) => el.getClientRects().length > 0).length,
      nativeControls: player.video.controls,
      inline: player.video.playsInline,
      muted: player.video.muted,
    })), { overlays: 0, nativeControls: false, inline: true, muted: true });
    assert.equal(await page.$eval(inCard('.doorbell-status-text'), (el) => el.textContent), 'Live');

    await second.evaluate((player) => player.video.mock.tick(1));
    await second.evaluate((player) => {
      player.video.dispatchEvent(new Event('stalled'));
      player.video.mock.tick(0);
    });
    assert.equal(await page.$eval(inCard('.doorbell-status-text'), (el) => el.textContent), 'Verbindet …');
    await second.evaluate((player) => player.video.mock.tick(0.5));
    assert.equal(await page.$eval(inCard('.doorbell-status-text'), (el) => el.textContent), 'Live');

    await page.click(inCard('#cameraSound'));
    await page.$eval(inCard('.doorbell-media'), (media) => {
      media.requestFullscreen = async () => { throw new DOMException('Use native video fullscreen'); };
    });
    await second.evaluate((player) => {
      player.video.webkitEnterFullscreen = () => { player.video.mock.enteredFullscreen = true; };
    });
    await page.click(inCard('#cameraFullscreen'));
    assert.equal(await second.evaluate((player) => player.video.mock.enteredFullscreen), true);
    await second.evaluate(async (player) => {
      const { video } = player;
      video.mock.block = 'unmuted';
      video.dispatchEvent(new Event('webkitendfullscreen'));
      await new Promise((resolve) => setTimeout(resolve, 50));
      video.mock.pause();
    });
    assert.deepEqual(await second.evaluate((player) => player.video.mock.playCalls), [true, false, true]);
    await waitForCard(page, '#cameraSound[aria-pressed="false"]');
    assert.equal(await page.$eval(inCard('.doorbell-status-text'), (el) => el.textContent), 'Live');
    const play = inCard('.doorbell-play');
    assert.equal(await page.$eval(play, (el) => el.getClientRects().length), 0);
    if (page.viewport().isMobile) await shot('kamera-haustuer-live');

    await second.evaluate(async (player) => {
      const { video } = player;
      video.mock.block = 'all';
      video.dispatchEvent(new Event('webkitendfullscreen'));
      await new Promise((resolve) => setTimeout(resolve, 50));
      video.mock.pause();
      video.mock.tick(1);
    });
    await page.waitForSelector(play, { visible: true });
    assert.equal(await page.$eval(play, (el) => el.textContent), 'Pausiert – tippen zum Fortsetzen');
    await page.waitForSelector(inCard('.doorbell-status-text'), { hidden: true });
    if (page.viewport().isMobile) await shot('kamera-haustuer-pausiert');
    await second.evaluate((player) => { player.video.mock.block = undefined; });
    await page.focus(play);
    await page.keyboard.press('Enter');
    assert.deepEqual(await second.evaluate((player) => player.video.mock.playCalls), [true, false, true, true, true]);
    assert.equal(await page.$eval(inCard('.doorbell-status-text'), (el) => el.textContent), 'Live');

    await page.$eval(inCard(doorbell), (tab) => tab.focus());
    await page.keyboard.press('ArrowRight');
    await page.waitForSelector(inCard(`${camera}[aria-selected="true"]`), { visible: true });
    assert.ok(await second.evaluate((el) => !el.isConnected && el.closed));
    assert.equal(await page.$eval(card, (el) => el.shadowRoot.activeElement?.id), 'cam:demo_yard');
    await page.waitForFunction(() => document.querySelector('chatassistant-card').shadowRoot
      .querySelector('.doorbell-poster')?.naturalWidth > 0);
    await shot('kamera-hof');

    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', { value: true, configurable: true });
      document.dispatchEvent(new Event('visibilitychange'));
      Reflect.deleteProperty(document, 'hidden');
    });
    await page.waitForSelector(inCard('#cameraResume'), { visible: true });
    await page.waitForSelector(inCard('.doorbell-player ha-camera-stream'), { hidden: true });
    await page.click(inCard('#cameraResume'));
    const yardPlayer = await page.waitForSelector(inCard('.doorbell-player ha-camera-stream'));
    await page.focus(inCard(camera));
    await page.evaluate(() => window.uiMock.updateCameras(['demo_front']));
    await page.waitForSelector(inCard('#tabStations[aria-selected="true"]'), { visible: true });
    await page.waitForSelector(inCard(camera), { hidden: true });
    assert.ok(await yardPlayer.evaluate((player) => !player.isConnected));
    assert.equal(await page.$eval(card, (el) => el.shadowRoot.activeElement?.id), 'tabStations');
    await page.evaluate(() => window.uiMock.updateCameras(['demo_front', 'demo_yard'], true));
    await page.waitForSelector(inCard(camera), { visible: true });

    await page.click(inCard('#tabSettings'));
    assert.equal(await page.$(inCard('.ca-nav-list')), null);
    await page.click(inCard('#btnNavSettings'));
    assert.ok(await page.$eval(inCard('.ca-nav-editor'), editor => {
      const dialog = editor.closest('[role="dialog"]');
      const buttons = [editor.getRootNode().getElementById('btnNavSettings'), ...dialog.querySelectorAll('button')];
      return editor.scrollWidth <= editor.clientWidth && dialog.scrollWidth <= dialog.clientWidth
        && buttons.every(button => button.offsetHeight >= 44 && button.offsetWidth >= 44);
    }));
    const toggle = '[data-camera-setting="demo_yard"]';
    await page.click(inCard(`${toggle}[aria-checked="true"]`));
    await page.waitForSelector(inCard(`${toggle}[aria-checked="false"]`), { visible: true });
    await page.reload();
    await waitForStart(page);
    await page.waitForSelector(inCard(doorbell), { visible: true });
    assert.equal(await page.$(inCard(camera)), null);
    await page.click(inCard('#tabSettings'));
    await page.click(inCard('#btnNavSettings'));
    await page.click(inCard(`${toggle}[aria-checked="false"]`));
    await page.keyboard.press('Escape');
    assert.ok(await page.$eval(inCard('#btnNavSettings'), el => el.matches(':focus')));
    await page.waitForSelector(inCard(camera), { visible: true });

    await page.evaluate(() => window.uiMock.ringDoorbell());
    const dockPlayer = await page.waitForSelector(inDock('#dockDoorbell webrtc-camera'));
    await page.focus(inCard(doorbell));
    await page.keyboard.press('Enter');
    await page.waitForSelector(inCard(`${doorbell}.ca-camera-ringing`));
    await page.waitForSelector(inDock('#dockDoorbell[hidden]'));
    assert.ok(await dockPlayer.evaluate((player) => !player.isConnected && player.closed));
    await page.waitForSelector(inCard('#cameraTalk'));
    await page.evaluate(() => window.uiMock.disableTalk());
    await page.waitForSelector(inCard('#cameraTalk'), { hidden: true });
    const tabPlayer = await page.waitForSelector(inCard('.doorbell-player webrtc-camera'));
    await page.$eval(card, (el) => el.remove());
    assert.ok(await tabPlayer.evaluate((player) => !player.isConnected && player.closed));
  }],
  ['chat', async (page, shot) => {
    if (page.viewport().isMobile) await page.click(inCard(peerActions));
    await page.click(inCard(`${peerChat}:enabled`));
    await page.waitForSelector(inCard('#chatDrawer.open'), { visible: true });
    const question = 'Ist das Modell fertig?';
    const reply = 'Ja, es steht im Regal.';
    const followUp = 'Danke! Ich hole es später ab.';
    await page.evaluate((text) => window.uiMock.receiveChat(text, 'demochat01'), question);
    await page.locator(inCard('#chatInput')).fill(reply);
    await page.keyboard.press('Enter');
    await page.waitForFunction((text) => window.uiMock.hasReceivedChat(text), {}, reply);
    await page.evaluate((text) => window.uiMock.receiveChat(text, 'demochat02'), followUp);
    const messages = await page.$$eval(inCard('#chatList .chat-bubble'), (bubbles) =>
      bubbles.map((bubble) => ({
        text: bubble.querySelector('.chat-text')?.textContent,
        outgoing: bubble.classList.contains('outgoing'),
      })));
    assert.deepEqual(messages, [
      { text: question, outgoing: false },
      { text: reply, outgoing: true },
      { text: followUp, outgoing: false },
    ]);
    await shot('chat');
  }],
  ['messenger-suche-info', async (page, shot) => {
    await page.click(inCard('#tabChat_discord'));
    await page.locator(inMessenger('.global-input')).fill('Werkstatt');
    await page.waitForSelector(inMessenger('.global-hit[data-hit="1"]'), { visible: true });
    await shot('messenger-suche');
    await page.click(inMessenger('.global-hit[data-hit="0"]'));
    await page.waitForSelector(inMessenger('.msg[data-id="text-hit"].flash'), { visible: true });
    await page.click(inMessenger('.info-toggle'));
    await page.waitForSelector(inMessenger('.g-info [data-g="group-name"]'), { visible: true });
    await shot('messenger-chat-info');
  }],
  ['messenger-gruppe-anlegen', async (page, shot) => {
    const dialog = await openNewGroup(page, 'telegram');
    await page.locator(`${dialog} input[name="name"]`).fill('Ausflugsgruppe');
    await page.locator(`${dialog} textarea`).fill('Termine und Ideen für gemeinsame Ausflüge.');
    await page.click(`${dialog} .group-create-contact:has([value="demo-contact"])`);
    await shot('messenger-gruppe-anlegen');
  }],
  ['messenger-sprachnachricht', async (page, shot) => {
    await page.locator(inCard('#tabChat_telegram')).click();
    await page.locator(inMessenger('.chat[data-module="telegram"]')).click();
    await mockVoiceMessage(page);
    await shot('messenger-sprachnachricht');
    await page.click(inMessenger('.msg.out .msg-actions'));
    await page.waitForSelector(inMessenger('.msg-menu [data-act="arrival"]'), { visible: true });
    await shot('messenger-nachrichtenmenue');
  }],
  ['messenger-anhaenge', async (page, shot) => {
    await page.locator(inCard('#tabChat_telegram')).click();
    await page.locator(inMessenger('.chat[data-module="telegram"]')).click();
    await page.waitForSelector(inMessenger('.msg-gif[src$=".webm"]'), { visible: true });
    await page.waitForFunction((host) => {
      const root = document.querySelector(host).shadowRoot.querySelector('chatassistant-messenger').shadowRoot;
      return [...root.querySelectorAll('.msgs img.photo')].every((img) => img.naturalWidth > 0)
        && root.querySelector('video.msg-gif')?.readyState >= 2;
    }, {}, card);
    // Freeze the looping clip and its fading playback controls for the screenshots.
    await page.$eval(inMessenger('video.msg-gif'), async (video) => {
      video.pause();
      const ready = new Promise((resolve) => video.addEventListener('seeked', resolve, { once: true }));
      video.currentTime = 0;
      await ready;
    });
    await page.$eval(inMessenger('.msgs'), (box) => { box.scrollTop = 0; });
    assert.ok(await page.$$eval(inMessenger('.msgs .msg'), (rows) =>
      rows.every((row) => row.scrollHeight <= row.clientHeight + 1)), 'Inhalte müssen in die Blase passen');
    await shot('messenger-anhaenge-nachrichten');
    await page.click(inMessenger('.attach'));
    await page.click(inMessenger('[data-loc="contact"]'));
    await page.waitForSelector(inMessenger('.contact-book select'), { visible: true });
    await shot('messenger-anhang-kontakt');
    await page.keyboard.press('Escape');
    await page.click(inMessenger('.attach'));
    await page.click(inMessenger('[data-loc="poll"]'));
    await shot('messenger-anhang-umfrage');
  }],
];

const globalRing = (kind) => inCard(`[data-global-ring="${kind}"]`);

test('Navigation sortieren lässt den Kamerastream verbunden und speichert das Benutzerprofil', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.desktop, 'kameras');
  const camera = '[data-home-tab="cam:demo_yard"]';
  await page.click(inCard(camera));
  const player = await page.waitForSelector(inCard('.doorbell-player ha-camera-stream'));
  const box = (selector) => page.$eval(inCard(selector), (el) => {
    const { x, y, width, height } = el.getBoundingClientRect();
    return { x: x + width / 2, y: y + height / 2 };
  });
  const start = await box('#tabStations');
  const end = await box('#tabHistory');
  await page.mouse.move(start.x, start.y);
  await page.mouse.down();
  await page.mouse.move(end.x + 10, end.y, { steps: 6 });
  await waitForCard(page, '.ca-insert');
  await page.mouse.up();
  const order = () => page.$$eval(inCard('[data-home-tab]'), tabs => tabs.map(tab => tab.dataset.homeTab));
  const moved = await order();
  assert.equal(moved.indexOf('stations'), moved.indexOf('history') + 1);
  assert.equal(moved.at(-1), 'settings');
  assert.ok(await player.evaluate(el => el.isConnected));
  assert.ok(await page.$(inCard(camera + '[aria-selected="true"]')));

  await page.click(inCard('#tabSettings'));
  await page.click(inCard('#btnNavSettings'));
  const up = '[data-nav-id="stations"] [data-nav="up"]';
  await page.focus(inCard(up));
  await page.keyboard.press('ArrowUp');
  assert.equal((await order()).indexOf('stations'), moved.indexOf('stations') - 1);
  assert.ok(await page.$eval(inCard(up), el => el.matches(':focus')));
  assert.match(await page.$eval(inCard('.ca-nav-editor [aria-live]'), el => el.textContent), /Position/);
  await page.click(inCard('[data-camera-setting="demo_front"]'));
  const saved = await order();
  assert.ok(!saved.includes('cam:demo_front'));
  await page.reload();
  await waitForStart(page);
  await waitForCard(page, camera);
  assert.deepEqual(await order(), saved);
  await page.evaluate(() => window.uiMock.ringDoorbell());
  await waitForCard(page, '[data-home-tab="cam:demo_front"].ca-temporary');
  await page.focus(inCard('[data-home-tab="cam:demo_front"]'));
  await page.keyboard.press('Enter');
  await waitForCard(page, '.ca-camera-ringing.active');
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('#btnNavSettings'));
  await page.click(inCard('[data-nav="reset"]'));
  assert.equal((await order())[0], 'stations');
  assert.ok(await page.$(inCard('[data-camera-setting="demo_front"][aria-checked="true"]')));
});

test('Erlaubte Bereiche: nur erlaubte Reiter und Knöpfe, Änderungen sofort, kein Aufblitzen', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  // Record every tab that was ever drawn, also for a moment.
  await page.evaluateOnNewDocument(() => {
    window.uiSeenTabs = new Set();
    const look = () => {
      document.querySelector('home-assistant chatassistant-card')?.shadowRoot
        ?.querySelectorAll('[data-home-tab]').forEach((tab) => window.uiSeenTabs.add(tab.dataset.homeTab));
      requestAnimationFrame(look);
    };
    look();
  });
  await openMock(page, 'light', viewports.mobile, 'bereiche');
  await waitForCard(page, '[data-home-tab="xplora"]');
  const tabs = () => page.$$eval(inCard('[data-home-tab]'), (all) => all.map((tab) => tab.dataset.homeTab));
  const count = (selector) => page.$$(inCard(selector)).then((all) => all.length);
  const wait = (ids) => page.waitForFunction((host, expected) => [...document.querySelector(host).shadowRoot
    .querySelectorAll('[data-home-tab]')].map((tab) => tab.dataset.homeTab).join() === expected, {}, card, ids.join());
  const shot = async (name) => process.env.CA_UI_SHOTS
    && page.screenshot({ path: join(process.env.CA_UI_SHOTS, `bereiche-${name}.png`) });
  assert.deepEqual(await tabs(), ['stations', 'xplora', 'settings']);
  assert.deepEqual((await page.evaluate(() => [...window.uiSeenTabs])).sort(), ['settings', 'stations', 'xplora']);
  assert.ok(await count('[data-chat]'));
  assert.equal(await count('[data-audio], [data-video], #btnBabyphone, #btnJoinHauskonferenz, #btnBroadcastCall'), 0);
  await shot('chat-xplora');

  await page.evaluate(() => window.uiMock.setAreas(['babyphone']));
  await wait(['stations', 'settings']);
  assert.equal(await count('#btnBabyphone'), 1);
  assert.equal(await count('[data-chat], [data-audio]'), 0);
  await shot('babyphone');

  await page.evaluate(() => window.uiMock.setAreas([]));
  await wait(['settings']);
  await waitForCard(page, '#tabSettings.active');
  await shot('nichts');

  await page.evaluate(() => window.uiMock.setAreas(null));
  await page.waitForFunction((host) => ['stations', 'phone', 'history', 'xplora', 'cam:demo_front', 'settings']
    .every((id) => document.querySelector(host).shadowRoot.querySelector(`[data-home-tab="${id}"]`)), {}, card);
  await shot('alles');
  assert.deepEqual(errors, []);
});

test('System check asks only without a call, brings hidden hints back and deletes its values', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await openMock(page, 'light', viewports.mobile);
  await page.evaluate(async () => {
    const call = { seconds: 300, saver: true, cpu: 60, bandwidth: 45, dropped: 9, loss: 1, rtt: 420, relay: true, width: 1280, height: 720, fps: 30 };
    localStorage.setItem('chatassistant_camera_saver', '1');
    localStorage.setItem('chatassistant_system_check', JSON.stringify({ calls: [2, 1].map((days) => ({ ...call, at: Date.now() - days * 86400000 })), hidden: { battery: 70 } }));
    window.state = { microphone: 'prompt', camera: 'denied' };
    Object.defineProperty(navigator, 'permissions', { configurable: true, value: { query: async ({ name }) => ({ state: window.state[name] }) } });
    window.Notification = undefined;
    window.log = { asked: [], inCall: true, saver: true, changed: 0 };
    const { openCheck } = await import('/chatassistant_card/system-check.mjs');
    void openCheck({
      german: false,
      saver: { get: () => window.log.saver, set: (on) => { window.log.saver = on; } },
      battery: async () => ({ level: 24, charging: false }),
      inCall: () => window.log.inCall,
      ask: async (kind) => { window.log.asked.push(kind); return false; },
      changed: () => { window.log.changed += 1; },
    });
  });
  const root = (fn, ...args) => page.evaluate(`(${fn})(${['[...document.body.children].at(-1).shadowRoot', ...args.map((arg) => JSON.stringify(arg))].join(', ')})`);
  const until = (fn, ...args) => page.waitForFunction(`(${fn})(${['[...document.body.children].at(-1).shadowRoot', ...args.map((arg) => JSON.stringify(arg))].join(', ')})`);
  const click = (selector) => root('(host, target) => host.querySelector(target).click()', selector);
  await until("(host) => host?.querySelector('[data-camera]')");
  // The battery was hidden at 30 % and is only slightly worse now.
  assert.deepEqual(await root("(host) => [...host.querySelectorAll('section[data-check]')].map((item) => item.dataset.check)"),
    ['cpu', 'bandwidth', 'dropped', 'rtt', 'cameraAccess']);
  assert.equal(await root("(host) => host.querySelector('[data-check=cpu] .main')"), null, 'already economical: nothing to apply');
  assert.match(await root("(host) => host.querySelector('[data-check=rtt]').textContent"), /relay server/);
  assert.match(await root("(host) => host.querySelector('[data-camera]').textContent"), /1280 × 720 at 30.*delivers more than requested/);
  const microphone = "(host) => host.querySelector('[data-group=unknown] [data-check=microphone]').textContent";
  assert.match(await root(microphone), /only after the current call/);

  await page.evaluate(() => { window.log.inCall = false; });
  await click('[data-again]');
  await until("(host) => host.querySelector('[data-group=unknown] [data-check=microphone] button')");
  await click('[data-check=microphone] button');
  await until("(host) => host.querySelector('[role=status]')?.textContent === 'Access was not granted.'");
  assert.deepEqual(await page.evaluate(() => window.log.asked), ['audio']);

  await click('[data-group=hidden] button');
  await until("(host) => host.querySelector('section[data-check=battery]')");
  assert.match(await root("(host) => host.querySelector('section[data-check=battery]').textContent"), /24%, not charging/);

  await click('[data-clear]');
  await until("(host) => !host.querySelector('[data-clear]')");
  assert.deepEqual(await page.evaluate(() => JSON.parse(localStorage.getItem('chatassistant_system_check')).calls), []);
  assert.equal(await page.evaluate(() => window.log.saver), true, 'deleting values keeps the setting');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => window.log.changed === 1);
  assert.deepEqual(errors, []);
});

test('Navigation sortieren per Long-Press lässt kurzes Wischen und Tippen zu', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', { ...viewports.mobile, width: 320 }, 'kameras');
  await waitForCard(page, '[data-home-tab="cam:demo_yard"]');
  const bar = inCard('.ca-tabs');
  const order = () => page.$$eval(inCard('[data-home-tab]'), tabs => tabs.map(tab => tab.dataset.homeTab));
  const before = await order();
  const { x, y, edge } = await page.$eval(bar, el => {
    const first = el.firstElementChild.getBoundingClientRect();
    return { x: first.x + first.width / 2, y: first.y + first.height / 2, edge: el.getBoundingClientRect().right - 6 };
  });
  const touch = page.touchscreen;
  await touch.touchStart(x, y);
  await waitForCard(page, '.ca-dragging');
  await touch.touchMove(edge, y);
  await page.waitForFunction(host => document.querySelector(host).shadowRoot.querySelector('.ca-tabs').scrollLeft > 0, {}, card);
  await touch.touchEnd();
  const moved = await order();
  assert.notDeepEqual(moved, before);
  assert.equal(moved.at(-1), 'settings');
  assert.ok(await page.$(inCard('#tabStations.active')));

  await page.$eval(bar, el => { el.scrollLeft = 0; });
  await touch.touchStart(x + 170, y);
  await touch.touchMove(x + 80, y);
  await touch.touchMove(x, y);
  await touch.touchEnd();
  assert.ok(await page.$eval(bar, el => el.scrollLeft > 0));
  assert.deepEqual(await order(), moved);
  await page.tap(inCard('#tabHistory'));
  await waitForCard(page, '#tabHistory.active');
});

test('G1 klingelt nach Ansichtswechsel bei ausgeschalteter Erreichbarkeit weiter', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  page.setDefaultTimeout(5000);
  await page.evaluateOnNewDocument(() => {
    localStorage.setItem('chatassistant_global_reachability', JSON.stringify({
      enabled: false, call: false, doorbell: false, phone: false,
    }));
  });
  await page.goto(`${origin}/?doorbell&phone`);
  await waitForStart(page);
  await page.evaluate(() => window.uiMock.leaveCard());
  assert.equal(await page.$(card), null);
  assert.equal(await page.evaluate(() => window.uiMock.connected), true);

  await page.evaluate(() => window.uiMock.ring());
  await page.waitForSelector(inDock('#dockRing .ring-panel'), { visible: true });
  assert.equal(await page.$eval(inDock('.ring-name'), (el) => el.textContent), 'Demo-Werkstatt');
  await page.evaluate(() => window.uiMock.endCall());
  await page.waitForSelector(inDock('#dockRing[hidden]'));

  await page.waitForFunction(() => window.__caRuntime.state._phone?.config?.enabled);
  assert.equal(await page.evaluate(() => window.uiMock.ringPhone()), undefined);
  await page.waitForSelector(inDock('#dockRing .ring-panel'), { visible: true });
  await page.click(inDock('#ringReject'));
  await page.waitForSelector(inDock('#dockRing[hidden]'));

  await page.evaluate(() => window.uiMock.ringDoorbell());
  await page.waitForSelector(inDock('#dockDoorbell .doorbell-panel'), { visible: true });
});

test('G1 übernimmt die Türklingel und prüft Anrufe und Rundrufe getrennt', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const settings = await context.newPage();
  await settings.evaluateOnNewDocument(() => {
    localStorage.setItem('chatassistant_global_doorbell_ui_demo_tablet', '1');
  });
  await openMock(settings, 'dark', viewports.mobile, '');
  await settings.click(inCard('#tabSettings'));
  await settings.click(inCard('#setTab-calls'));
  await settings.click(inCard('#btnOpenGlobalRing'));
  const choices = await settings.$$eval(inCard('[data-global-ring]'), (inputs) =>
    inputs.map((el) => [el.dataset.globalRing, el.checked, el.matches(':disabled'), el.labels[0].offsetHeight]));
  assert.deepEqual(choices.map(([kind, checked, disabled]) => [kind, checked, disabled]), [
    ['enabled', true, false], ['doorbell', true, false], ['call', true, false],
    ['phone', false, true], ['conference', true, false], ['messages', false, false],
  ]);
  assert.ok(choices.every(([, , , height]) => height >= 48));
  await settings.focus(globalRing('call'));
  await settings.keyboard.press('Space');
  assert.equal(await settings.$eval(globalRing('call'), (el) => el.checked), false);

  const dashboard = await context.newPage();
  await dashboard.evaluateOnNewDocument(() => Object.defineProperty(navigator, 'locks', { value: undefined }));
  await dashboard.goto(`${origin}/?no_card&doorbell`);
  await dashboard.waitForFunction(() => window.uiMock?.connected);
  assert.equal(await dashboard.$(card), null);
  await dashboard.evaluate(() => {
    window.uiMock.ring();
    window.uiMock.ringRoom();
    window.uiMock.ring({ caller_id: 'remote_f_demo' });
  });
  assert.equal(await dashboard.evaluate(() => window.__caRuntime.state._call), null);
  await dashboard.waitForSelector(inDock('#dockRing[hidden]'));
  assert.deepEqual(await dashboard.evaluate(() => window.uiMock.declineCommands), [{
    type: 'chatassistant/call_reject', callee_id: 'ui_demo_tablet', target_id: 'ui_demo_workshop', reason: 'busy',
  }]);
  assert.deepEqual(await dashboard.evaluate(() => window.uiMock.roomSignals), [{ type: 'REJECT', reason: 'busy' }]);

  await dashboard.evaluate(() => window.uiMock.ring({ is_broadcast: true }));
  await dashboard.waitForSelector(inDock('#dockRing .ring-panel'), { visible: true });
  await dashboard.evaluate(() => window.uiMock.endCall());
  await dashboard.waitForSelector(inDock('#dockRing[hidden]'));
  await dashboard.evaluate(() => window.uiMock.ringDoorbell());
  await dashboard.waitForSelector(inDock('#dockDoorbell .doorbell-panel'), { visible: true });

  await settings.evaluate(() => window.uiMock.ring());
  await settings.waitForSelector(inCard('#btnAcceptAudio'), { visible: true });
});

test('G1 registriert eine neue Station auf einer Seite ohne Karte erst nach Zustimmung', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  const dashboardUrl = `${origin}/?no_card`;
  await page.goto(dashboardUrl);
  await page.waitForFunction(() => window.uiMock);
  assert.equal(await page.$('chatassistant-dock'), null);
  assert.deepEqual(await page.evaluate(() => window.uiMock.registrations), []);

  await page.goto(`${dashboardUrl}&ca_tab=reachability`);
  await page.waitForSelector(inDock('.ca-dialog [data-act="ok"]'), { visible: true });
  assert.equal(await page.$(card), null);
  assert.equal(await page.evaluate(() => localStorage.getItem('chatassistant_station_id')), null);
  assert.deepEqual(await page.evaluate(() => window.uiMock.registrations), []);
  await page.click(inDock('.ca-dialog [data-act="cancel"]'));
  assert.deepEqual(await page.evaluate(() => window.uiMock.registrations), []);
  assert.equal(await page.evaluate(() => localStorage.getItem('chatassistant_station_id')), null);

  await page.reload();
  await page.waitForSelector(inDock('.ca-dialog [data-act="ok"]'), { visible: true });
  await page.click(inDock('.ca-dialog [data-act="ok"]'));
  await page.waitForFunction(() => window.uiMock.connected);
  const [registered] = await page.evaluate(() => window.uiMock.registrations);
  assert.match(registered.id, /^station_[a-z0-9]{6}$/);
  assert.equal(registered.label, `${registered.name} (Demo-Nutzer)`);
  assert.equal(registered.id, await page.evaluate(() => localStorage.getItem('chatassistant_station_id')));

  await page.goto(dashboardUrl);
  await page.waitForFunction(() => window.uiMock.connected);
  assert.deepEqual(await page.evaluate(() => window.uiMock.registrations), [registered]);
  assert.equal(await page.$(card), null);
  await page.evaluate(() => window.uiMock.ring());
  await page.waitForSelector(inDock('#dockRing .ring-panel'), { visible: true });
});

test('On all HA pages keeps device choices and ring style after reload', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.setViewport(viewports.mobile);
  await page.goto(`${origin}/?en`);
  await waitForStart(page);
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('#setTab-calls'));
  const label = id => page.$eval(inCard('#' + id), el => el.textContent.trim());
  assert.equal(await label('globalRingLabel'), 'On all HA pages');
  assert.equal(await label('globalRingSummary'), 'Off');
  await page.tap(inCard('#btnOpenGlobalRing'));
  assert.equal(await page.$eval(inCard('#btnCloseGlobalRing'), el => getComputedStyle(el).boxShadow), 'none');
  await page.click(globalRing('enabled'));
  await page.locator(globalRing('doorbell')).click();
  await page.click(inCard('#btnRingStyle'));
  await page.locator(inCard('#btnCloseGlobalRing')).click();
  const summary = 'On – Doorbell, Calls, House conference';
  assert.equal(await label('globalRingSummary'), summary);
  await page.reload();
  await waitForStart(page);
  await page.click(inCard('#tabSettings'));
  assert.equal(await label('globalRingSummary'), summary);
  await page.click(inCard('#btnOpenGlobalRing'));
  assert.equal(await label('btnRingStyle'), 'Small card');
  await page.click(globalRing('enabled'));
  assert.equal(await page.$eval(globalRing('doorbell'), el => el.checked && el.matches(':disabled')), true);
  await page.locator(inCard('#btnCloseGlobalRing')).click();
  assert.equal(await label('globalRingSummary'), 'Off');
  await page.locator(inCard('#setTab-help')).click();
  assert.equal(await label('setTab-help'), 'Help & contact');
  assert.equal(await label('btnErrorReport'), 'Report a bug');
});

test('G1 filtert Festnetz und Konferenzeinladungen getrennt', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const settings = await context.newPage();
  await settings.goto(`${origin}/?phone`);
  await waitForStart(settings);
  await settings.click(inCard('#tabSettings'));
  await settings.click(inCard('#setTab-calls'));
  await settings.click(inCard('#btnOpenGlobalRing'));
  assert.equal(await settings.$eval(globalRing('enabled'), (el) => el.checked), false);
  assert.equal(await settings.$eval(globalRing('doorbell'), (el) => el.checked), false);
  await settings.click(globalRing('enabled'));
  assert.equal(await settings.$eval(globalRing('phone'), (el) => el.checked && !el.matches(':disabled')), true);
  await settings.locator(globalRing('conference')).click();

  const dashboard = await context.newPage();
  await dashboard.evaluateOnNewDocument(() => Object.defineProperty(navigator, 'locks', { value: undefined }));
  await dashboard.goto(`${origin}/?no_card&phone`);
  await dashboard.waitForFunction(() => window.uiMock?.connected && window.__caRuntime.state._phone?.config?.enabled);
  await dashboard.evaluate(() => window.uiMock.inviteToConference());
  assert.equal(await dashboard.$(inDock('.ca-dialog')), null);
  await dashboard.evaluate(() => window.uiMock.ring({ is_broadcast: true }));
  assert.equal(await dashboard.evaluate(() => window.__caRuntime.state._call), null);
  await dashboard.waitForSelector(inDock('#dockRing[hidden]'));
  assert.deepEqual(await dashboard.evaluate(() => window.uiMock.declineCommands), []);
  await dashboard.evaluate(() => window.uiMock.ringPhone());
  assert.match(await dashboard.$eval(inDock('.ring-sub'), (el) => el.textContent), /Festnetz/);
  await dashboard.click(inDock('#ringReject'));
  await dashboard.waitForSelector(inDock('#dockRing[hidden]'));

  await settings.click(globalRing('phone'));
  assert.equal(await dashboard.evaluate(() => window.uiMock.ringPhone()), 486);
  await dashboard.waitForSelector(inDock('#dockRing[hidden]'));
  await settings.locator(globalRing('conference')).click();
  await dashboard.evaluate(() => window.uiMock.inviteToConference());
  await dashboard.waitForSelector(inDock('.ca-dialog [data-act="ok"]'), { visible: true });
  await dashboard.click(inDock('.ca-dialog [data-act="cancel"]'));
  assert.deepEqual(await dashboard.evaluate(() => window.uiMock.declineCommands), [{
    type: 'chatassistant/conference/decline_friend', station_id: 'ui_demo_tablet', friend_id: 'friend_demo',
  }]);
});

test('G1 zeigt bei gesperrtem Autoplay den Hinweis und spielt nach einem Klick auf die HA-Seite', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    localStorage.setItem('chatassistant_global_reachability', JSON.stringify({ enabled: true }));
  });
  await page.goto(`${origin}/?no_card`);
  const session = await page.createCDPSession();
  // Puppeteer evaluiert standardmäßig mit userGesture. Hier kommt das Ereignis ohne Eingabe an.
  const { result, exceptionDetails } = await session.send('Runtime.evaluate', {
    expression: `new Promise((resolve) => {
      const timer = setInterval(() => {
        if (!window.uiMock?.connected) return;
        clearInterval(timer);
        window.uiMock.ring();
        const audio = window.__caRuntime.state._audioSynth;
        const hint = document.querySelector('chatassistant-dock').shadowRoot.querySelector('.ring-audio-hint');
        resolve([navigator.userActivation.hasBeenActive, audio._audioCtx.state, hint.hidden, hint.textContent]);
      }, 20);
      setTimeout(() => { clearInterval(timer); resolve(null); }, 5000);
    })`,
    awaitPromise: true,
    returnByValue: true,
    userGesture: false,
  });
  assert.equal(exceptionDetails, undefined);
  assert.deepEqual(result.value, [false, 'suspended', false, '🔇 Tippen für Klingelton']);
  await page.mouse.click(15, 15);
  await page.waitForSelector(inDock('.ring-audio-hint[hidden]'));
  await page.waitForFunction(() => {
    const audio = window.__caRuntime.state._audioSynth;
    return audio._audioCtx.state === 'running' && audio._ringNodes.length > 0;
  });
});

const ringPanel = inDock('#dockRing .ring-panel');

test('G4 lädt ohne Karte und ohne Nachrichten nur Signalisierung und Dock', async (t) => {
  const [page] = await openStationTabs(t, { count: 1, locks: false });
  assert.equal(await page.$(card), null);
  assert.deepEqual(await page.evaluate(() => {
    const state = window.__caRuntime.state;
    return [state._messengerEl, state._webrtc, state._transcription, state._phoneTranscriber, state._phone];
  }), [null, null, null, null, null]);
  assert.equal(await page.evaluate(() => window.uiMock.wsCommands.some((type) =>
    /messenger\/|\/stt\/|\/transcript\/|xplora\/|\/phone\//.test(type))), false);
  await page.evaluate(() => window.uiMock.receiveChat('Verborgener Text', 'demo-hidden'));
  await page.waitForFunction(() => window.__caRuntime.state._chat.unread('ui_demo_workshop') > 0);
  assert.equal(await page.$eval(inDock('#dockMessage'), (el) => el.textContent.trim()), '');

  await page.evaluate(() => window.uiMock.ring());
  await page.waitForSelector(ringPanel, { visible: true });
  assert.equal(await page.evaluate(() => Boolean(window.__caRuntime.state._webrtc)), true);
});

test('G4-Admin-Schalter unterbindet den Start und beendet den Betrieb nach Kartenwechsel', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    localStorage.setItem('chatassistant_global_reachability', JSON.stringify({ enabled: true, messages: true }));
  });
  await page.goto(`${origin}/?no_card&no_global_reachability&messengers`);
  await page.waitForFunction(() => window.uiMock?.wsCommands.includes('chatassistant/privacy/overview'));
  assert.equal(await page.$('chatassistant-dock'), null);
  assert.deepEqual(await page.evaluate(() => window.uiMock.registrations), []);
  await page.goto(`${origin}/?no_global_reachability`);
  await waitForStart(page);
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('#setTab-calls'));
  await page.click(inCard('#btnOpenGlobalRing'));
  await page.waitForSelector(inCard('[data-global-ring="enabled"]:disabled'));
  await page.evaluate(() => window.uiMock.leaveCard());
  await page.waitForSelector('chatassistant-dock', { hidden: true });
  assert.equal(await page.evaluate(() => window.uiMock.connected), false);
  await page.goto(`${origin}/?no_card`);
  await page.waitForFunction(() => window.uiMock?.connected);
  await page.evaluate(() => window.uiMock.setGlobalReachability(false));
  await page.waitForSelector('chatassistant-dock', { hidden: true });
  assert.equal(await page.evaluate(() => window.uiMock.connected), false);
});

test('G4 zeigt bei aktivierten Nachrichten nur die erste Zeile und öffnet den Direktchat per Tastatur', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.setViewport(viewports.mobile);
  await page.goto(origin);
  await waitForStart(page);
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('#setTab-calls'));
  await page.click(inCard('#btnOpenGlobalRing'));
  await page.click(globalRing('enabled'));
  await page.locator(globalRing('messages')).click();
  assert.equal(await page.$eval(globalRing('messages'), (el) => el.checked), true);

  await page.goto(`${origin}/?no_card`);
  await page.waitForFunction(() => window.uiMock?.connected);
  await page.evaluate(() => {
    window.__caRuntime.engine._setDnd(true);
    window.uiMock.receiveChat('Nicht stören', 'demo-dnd');
    window.__caRuntime.engine._setDnd(false);
    window.uiMock.setChatNotificationFilters({ contact: true });
    window.uiMock.receiveChat('Stummgeschaltet', 'demo-muted');
    window.uiMock.setChatNotificationFilters({ quiet: true });
    window.uiMock.receiveChat('Lautlos', 'demo-quiet');
  });
  const button = inDock('#dockMessage button');
  assert.deepEqual(await page.$eval(button, (el) => [el.hidden, el.textContent.trim()]), [true, '']);
  await page.evaluate(() => {
    window.uiMock.setChatNotificationFilters();
    window.uiMock.receiveChat('Erste Zeile\nGeheime zweite Zeile', 'demo-toast');
  });
  await page.waitForSelector(button, { visible: true });
  assert.deepEqual(await page.$eval(button, (el) =>
    [el.querySelector('strong').textContent, el.querySelector('span').textContent, el.offsetHeight >= 48]),
  ['Demo-Werkstatt', 'Erste Zeile', true]);
  await page.focus(button);
  await page.keyboard.press('Enter');
  await page.waitForSelector(inDock('#dockExpanded chatassistant-card >>> #chatInput'), { visible: true });
  await page.waitForSelector(button, { hidden: true });
});

test('G4 öffnet die Messenger-Unterhaltung aus dem Toast und respektiert die Chat-Stummschaltung', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    localStorage.setItem('chatassistant_global_reachability', JSON.stringify({ enabled: true, messages: true }));
  });
  await page.goto(`${origin}/?no_card&messengers`);
  await page.waitForFunction(() => window.uiMock?.connected && window.uiMock.messengerSubscribed);
  await page.evaluate(() => {
    window.uiMock.setChatNotificationFilters({ chat: true });
    window.uiMock.receiveMessenger('Stummgeschaltet');
  });
  const button = inDock('#dockMessage button');
  assert.equal(await page.$eval(button, (el) => el.hidden), true);
  await page.evaluate(() => {
    window.uiMock.setChatNotificationFilters();
    window.uiMock.receiveMessenger('Kurze Vorschau\nWeitere Zeile');
  });
  await page.waitForSelector(button, { visible: true });
  assert.equal(await page.$eval(inDock('#dockMessagePreview'), (el) => el.textContent), 'Kurze Vorschau');
  await page.click(button);
  await page.waitForFunction(() => window.__caRuntime.state._messengerEl._open?.id === 'demo-chat');
  await page.waitForSelector(inDock('#dockExpanded chatassistant-card >>> chatassistant-messenger'), { visible: true });
});

async function openStationTabs(t, { count = 2, enabled = true, locks = true, prepare } = {}) {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const tabs = [];
  for (let i = 0; i < count; i++) {
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    await page.evaluateOnNewDocument(({ enabled, locks }) => {
      localStorage.setItem('chatassistant_station_id', 'ui_demo_tablet');
      localStorage.setItem('chatassistant_global_reachability', JSON.stringify({ enabled }));
      if (!locks) Object.defineProperty(navigator, 'locks', { value: undefined });
    }, { enabled, locks });
    if (prepare) await page.evaluateOnNewDocument(prepare);
    await page.goto(`${origin}/?${enabled ? 'no_card' : ''}`);
    if (i === 0 || !enabled || !locks) await page.waitForFunction(() => window.uiMock?.connected);
    else await page.waitForFunction(() => window.__caRuntime?.tabs?.mirrorLeader);
    await page.evaluate(() => {
      const synth = window.__caRuntime.state._audioSynth;
      const ring = synth.playRingChime.bind(synth);
      window.ringCount = 0;
      synth.playRingChime = (...args) => { window.ringCount++; return ring(...args); };
    });
    tabs.push(page);
  }
  return tabs;
}

test('G2 hält eine Anmeldung, ein Abo und einen Klingelton für zwei Tabs und wählt nach Schließen neu', async (t) => {
  const [leader, other] = await openStationTabs(t);
  await leader.evaluate(() => window.uiMock.ring());
  for (const page of [leader, other]) {
    await page.waitForSelector(ringPanel, { visible: true });
    assert.equal(await page.$eval(inDock('.ring-name'), (el) => el.textContent), 'Demo-Werkstatt');
  }
  const stats = (page) => page.evaluate(() => [
    window.uiMock.registrations.length, window.uiMock.connected, window.ringCount,
  ]);
  assert.deepEqual(await stats(leader), [1, true, 1]);
  assert.deepEqual(await stats(other), [0, false, 0]);
  await leader.evaluate(() => window.uiMock.claimCallOnPhone());
  for (const page of [leader, other]) await page.waitForSelector(ringPanel, { hidden: true });

  await leader.close();
  await other.waitForFunction(() => window.uiMock?.connected);
  await other.evaluate(() => window.uiMock.ring());
  await other.waitForSelector(ringPanel, { visible: true });
  assert.deepEqual(await stats(other), [1, true, 1]);
});

test('G2 verbindet WebRTC im annehmenden Tab, auch mit einem weiteren wartenden Tab', async (t) => {
  const [leader, waiting, accepting] = await openStationTabs(t, { count: 3 });
  await leader.evaluate(async () => {
    const pc = new RTCPeerConnection({ iceServers: [] });
    pc.addTransceiver('audio');
    window.caller = pc;
    pc.onicecandidate = ({ candidate }) => {
      if (candidate) window.uiMock.iceCandidate(candidate.toJSON());
    };
    await pc.setLocalDescription(await pc.createOffer());
    window.uiMock.ring({ call_mode: 'audio', sdp: pc.localDescription.toJSON() });
  });
  await leader.waitForFunction(() => window.caller.iceGatheringState === 'complete');
  await accepting.waitForSelector(inDock('#ringAudio'), { visible: true });
  await accepting.click(inDock('#ringAudio'));
  await accepting.waitForFunction(() => window.uiMock.answerCommands.length === 1);
  const answer = await accepting.evaluate(() => window.uiMock.answerCommands[0]);
  assert.equal(answer.accepted_mode, 'audio');
  await leader.evaluate((sdp) => window.caller.setRemoteDescription(sdp), answer.sdp);
  const candidate = await accepting.evaluate(async () => {
    const { pc } = window.__caRuntime.state._webrtc._peers.get('p2p_default');
    await new Promise((resolve) => {
      if (pc.iceGatheringState === 'complete') resolve();
      else pc.onicegatheringstatechange = () => { if (pc.iceGatheringState === 'complete') resolve(); };
    });
    return pc.localDescription.sdp.split('\r\n').find((line) => line.startsWith('a=candidate:'));
  });
  if (candidate) await leader.evaluate((line) => window.caller.addIceCandidate({
    candidate: line.slice(2), sdpMLineIndex: 0,
  }), candidate);
  await accepting.waitForFunction(() => {
    const st = window.__caRuntime.state;
    return st._call?.state === 'connected' && st._webrtc._peers.get('p2p_default')?.pc.connectionState === 'connected';
  });
  for (const page of [leader, waiting]) {
    await page.waitForSelector(ringPanel, { hidden: true });
    assert.deepEqual(await page.evaluate(() => [
      window.uiMock.connected, window.uiMock.answerCommands.length, window.uiMock.hangupCommands.length,
    ]), [false, 0, 0]);
  }
  assert.equal(await waiting.evaluate(() => window.uiMock.registrations.length), 0);
  assert.deepEqual(await accepting.evaluate(() => window.uiMock.registrations.map(({ resume }) => resume)), [true]);
  assert.equal(await accepting.evaluate(() => window.ringCount), 0);
});

test('G2 stellt den Titel wieder her und meldet Anrufe erst nach Einwilligung im Overlay', async (t) => {
  const [leader, other] = await openStationTabs(t, { prepare: () => {
    let hidden = false;
    Object.defineProperty(document, 'hidden', { get: () => hidden });
    window.setHidden = (value) => {
      hidden = value;
      document.dispatchEvent(new Event('visibilitychange'));
    };
    window.notifications = [];
    window.Notification = class {
      static get permission() { return localStorage.getItem('ui_notification_permission') || 'default'; }
      static async requestPermission() {
        localStorage.setItem('ui_notification_permission', 'granted');
        return 'granted';
      }

      constructor(title) {
        this.title = title;
        this.closed = false;
        window.notifications.push(this);
      }

      close() { this.closed = true; }
    };
  } });
  await leader.evaluate(() => {
    document.title = 'Demo-Dashboard';
    window.setHidden(true);
    window.uiMock.ring();
  });
  assert.equal(await leader.title(), '📞 Anruf von Demo-Werkstatt');
  await leader.waitForFunction(() => document.title === 'Demo-Dashboard');
  await leader.waitForFunction(() => document.title === '📞 Anruf von Demo-Werkstatt');
  assert.deepEqual(await leader.evaluate(() => window.notifications), []);
  await other.waitForSelector(inDock('.ca-ring-notify'), { visible: true });
  assert.ok(await other.$eval(inDock('.ca-ring-notify'), (el) => el.offsetHeight >= 48));
  await other.focus(inDock('.ca-ring-notify'));
  await other.keyboard.press('Space');
  await leader.waitForFunction(() => window.notifications.length === 1);
  assert.deepEqual(await leader.evaluate(() => window.notifications.map(({ title }) => title)), ['📞 Anruf von Demo-Werkstatt']);
  assert.deepEqual(await other.evaluate(() => window.notifications), []);
  await leader.evaluate(() => window.setHidden(false));
  assert.equal(await leader.title(), 'Demo-Dashboard');
  assert.equal(await leader.evaluate(() => window.notifications[0].closed), true);

  await leader.evaluate(() => {
    window.uiMock.claimCallOnPhone();
    window.setHidden(true);
    window.uiMock.ring();
  });
  await leader.waitForFunction(() => window.notifications.length === 2);
  await leader.evaluate(() => window.uiMock.claimCallOnPhone());
  await other.waitForSelector(ringPanel, { hidden: true });
  assert.equal(await leader.title(), 'Demo-Dashboard');
  assert.equal(await leader.evaluate(() => window.notifications[1].closed), true);
});

for (const options of [{ locks: false }, { enabled: false }]) {
  test(`G2 lässt Tabs ${options.enabled === false ? 'bei ausgeschalteter Erreichbarkeit nach Kartenbesuch' : 'ohne Web Locks'} einzeln klingeln`, async (t) => {
    const tabs = await openStationTabs(t, options);
    for (const page of tabs) {
      await page.evaluate((leave) => {
        if (leave) window.uiMock.leaveCard();
        window.uiMock.ring();
      }, options.enabled === false);
      await page.waitForSelector(ringPanel, { visible: true });
      assert.deepEqual(await page.evaluate(() => [window.uiMock.registrations.length, window.ringCount]), [1, 1]);
    }
  });
}

async function openMessengerChat(t, module, theme = 'light', viewport = viewports.desktop, scene = 'messenger') {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, theme, viewport, scene);
  await page.locator(inCard(`#tabChat_${module}`)).click();
  await page.locator(inMessenger(`.chat[data-module="${module}"]`)).click();
  return page;
}

test('Facebook tab sends text and a photo through the selected chat on mobile', async (t) => {
  const page = await openMessengerChat(t, 'facebook', 'dark', viewports.mobile, 'facebook');
  await page.waitForSelector(inMessenger('.chat-head .name'));
  assert.match(await page.$eval(inMessenger('.status'), (el) => el.textContent), /Facebook ist verbunden/);
  await page.$eval(inCard('chatassistant-messenger'), (chat) => {
    window.facebookRequests = [];
    const callWS = chat._hass.callWS.bind(chat._hass);
    chat._hass = {
      ...chat._hass,
      async callWS(message) {
        if (message.type !== 'chatassistant/messenger/send') return callWS(message);
        window.facebookRequests.push(message);
        return {};
      },
      async fetchWithAuth(path, { method, body }) {
        window.facebookRequests.push({ path, method, mime: body.get('file').type, caption: body.get('caption') });
        return Response.json({});
      },
    };
  });
  const input = inMessenger('.composer textarea');
  await page.type(input, 'Test');
  await page.tap(inMessenger('.composer .send'));
  await page.waitForFunction(() => window.facebookRequests.length === 1);
  await page.tap(inMessenger('.attach'));
  assert.deepEqual(await page.$$eval(inMessenger('.attach-pop button'), (buttons) =>
    buttons.filter((b) => b.offsetParent).map((b) => b.dataset.loc)), ['photos', 'camera']);
  const [chooser] = await Promise.all([
    page.waitForFileChooser(), page.tap(inMessenger('[data-loc="photos"]')),
  ]);
  assert.equal(await page.$eval(inMessenger('.file-input'), (el) => el.accept), 'image/*');
  await chooser.accept([join(import.meta.dirname, 'camera-poster.png')]);
  await page.type(input, 'Bild');
  await page.tap(inMessenger('.composer .send'));
  await page.waitForFunction(() => window.facebookRequests.length === 2);
  assert.deepEqual(await page.evaluate(() => window.facebookRequests), [
    { type: 'chatassistant/messenger/send', module: 'facebook', chat_id: 'demo-chat', text: 'Test' },
    { path: '/api/chatassistant/messenger/upload/facebook/demo-chat', method: 'POST', mime: 'image/png', caption: 'Bild' },
  ]);
});

test('Gemeinsamer Posteingang: ein Reiter, Antwort über den Messenger des Chats', async (t) => {
  for (const [size, viewport] of Object.entries(viewports)) {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await openMock(page, size === 'mobile' ? 'dark' : 'light', viewport, 'messenger');
    const tabs = () => page.$$eval(inCard('[data-home-tab^="chat:"]'), (els) => els.map((el) => el.dataset.homeTab));
    await page.waitForSelector(inCard('#tabChat_telegram'));
    assert.deepEqual(await tabs(), ['chat:telegram', 'chat:discord', 'chat:text_only']);
    await page.click(inCard('#tabSettings'));
    await page.locator(inCard('#btnInbox')).click();
    await page.waitForSelector(inCard('#btnInbox[aria-pressed="true"]'));
    assert.ok(await page.$eval(inCard('#btnInbox'), (el) => el.matches(':focus')));
    assert.deepEqual(await tabs(), ['chat:all']);
    await page.reload();
    await waitForStart(page);
    await page.locator(inCard('#tabChat_all')).click();
    const modules = await page.waitForSelector(inMessenger('.chat')).then(() => page.$$eval(inMessenger('.chat'), (els) => els.map((el) => el.dataset.module)));
    assert.deepEqual([...modules].sort(), ['discord', 'telegram', 'text_only']);
    if (process.env.CA_SHOTS) await page.screenshot({ path: `${process.env.CA_SHOTS}/inbox-${size}.png` });
    for (const module of ['telegram', 'discord']) {
      await page.locator(inMessenger(`.chat[data-module="${module}"]`)).click();
      await page.waitForFunction((host, wanted) => {
        const el = document.querySelector(host)?.shadowRoot.querySelector('chatassistant-messenger');
        return el?._open?.module === wanted;
      }, {}, card, module);
      if (viewport.width < 700) await page.locator(inMessenger('.chat-head .back')).click();
    }
    assert.ok(await page.$(inCard('#tabChat_all[aria-selected="true"]')));
    assert.deepEqual(errors, []);
  }
});

test('Geplante Nachricht mit unklarem Ergebnis warnt vor einer doppelten Nachricht', async (t) => {
  for (const theme of ['light', 'dark']) {
    const page = await openMessengerChat(t, 'telegram', theme, viewports.mobile);
    const texts = (selector) => page.$$eval(inMessenger(selector), (els) => els.map((el) => el.textContent.replace(/\s+/g, ' ').trim()));
    await page.waitForSelector(inMessenger('.chat-head .name'));
    await page.evaluate((host) => {
      const chat = document.querySelector(host).shadowRoot.querySelector('chatassistant-messenger');
      const item = (id, status, error) => ({ id, module: chat._open.module, chat_id: chat._open.id, due: 1798441200, text: `Text ${id}`, status, error });
      const test = window.schedTest = { sent: [], answer: { status: 'failed', error: 'unclear' }, show: (items) => {
        chat._schedOpen = true;
        chat._onEvent({ type: 'scheduled', items });
      }, item };
      const callWS = chat._hass.callWS.bind(chat._hass);
      chat._hass = { ...chat._hass, callWS: async (message) => {
        if (message.type !== 'chatassistant/messenger/schedule_update') return callWS(message);
        test.sent.push(`${message.action} ${message.schedule_id}`);
        return { item: test.answer };
      } };
      // Was ein älteres Backend meldet, bleibt wie bisher
      test.show([item('a', 'failed', 'offline'), item('b', 'failed', 'missed'), item('c', 'pending', 'unclear')]);
    }, card);
    assert.match((await texts('.sched-head'))[0], /^3 geplante Nachrichten · 2 nicht gesendet$/);
    const old = await texts('.sched-when');
    assert.match(old[0], /^Nicht gesendet · /);
    assert.match(old[1], /^Nicht gesendet \(HA war aus\) · /);
    assert.doesNotMatch(old[2], /gesendet|Unklar/);
    assert.equal(await page.$(inMessenger('.sched-item.unclear')), null);
    const now = (id) => page.$eval(inMessenger(`[data-act="sched-now"][data-id="${id}"]`), (el) => el.click());
    const sent = () => page.evaluate(() => window.schedTest.sent);
    const answered = (count) => page.waitForFunction((n) => window.schedTest.sent.length === n, {}, count);
    await now('a');
    await answered(1);

    await page.evaluate(() => window.schedTest.show([window.schedTest.item('a', 'failed', 'offline'), window.schedTest.item('u', 'failed', 'unclear')]));
    assert.match((await texts('.sched-head'))[0], /· 1 nicht gesendet · 1 unklar$/);
    assert.match((await texts('.sched-item.unclear .sched-when'))[0], /^Unklar, ob angekommen · /);
    if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/unklar-${theme}.png` });
    // Der Dialog liegt über der ganzen Karte
    const button = (act) => page.waitForSelector(inCard(`.ca-dialog [data-act="${act}"]`), { visible: true });
    await now('u');
    const cancel = await button('cancel');
    assert.match(await page.$eval(inCard('.ca-dialog'), (el) => el.textContent), /doppelt im Chat/);
    // Gedrückt gehaltenes Enter darf nicht bestätigen: Der Fokus steht auf Abbrechen
    await page.waitForFunction((el) => el.getRootNode().activeElement === el, {}, cancel);
    if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/unklar-${theme}-frage.png` });
    await cancel.click();
    await page.waitForSelector(inCard('.ca-dialog'), { hidden: true });
    assert.deepEqual(await sent(), ['send_now a']);
    await now('u');
    await (await button('ok')).click();
    await answered(2);
    assert.equal((await sent())[1], 'send_now u');
    await page.waitForFunction((host) => {
      const deep = (root) => root.textContent + [...root.querySelectorAll('*')].map((el) => (el.shadowRoot ? deep(el.shadowRoot) : '')).join('');
      return deep(document.querySelector(host).shadowRoot).includes('Unklar, ob die Nachricht angekommen ist.');
    }, {}, card);
  }
});

async function mockVoiceMessage(page) {
  const own = await page.waitForSelector(inMessenger('.msg[data-id="own"]'));
  await own.evaluate((row) => {
    const chat = row.getRootNode().host;
    chat.getRootNode().host._xploraTabAvailable = () => true;
    chat._stt = { available: true };
    const base = { module: 'telegram', chat_id: chat._open.id, ts: '2026-01-08T09:30:00Z' };
    chat._messages = [
      { ...base, id: 'question', text: 'Wann bist du zu Hause?', out: false },
      { ...base, id: 'voice', text: '', media: 'voice', out: true, delete_allowed: true },
    ];
    chat._renderMessages(true);
  });
}

async function checkImage(page, name) {
  await page.$$eval(inCard('.ca-version'), (badges) => badges.forEach((badge) => { badge.textContent = 'v3.0.0-beta.3'; }));
  const image = await capture(page);
  if (update) screenshots.set(name, image);
  else await compare(name, image);
}

/** A chat with short runs, a long text, a photo and a link; all names are invented. */
async function openPolishedChat(t, { theme = 'light', viewport = viewports.mobile, capabilities = [] } = {}) {
  const page = await openMessengerChat(t, 'telegram', theme, viewport, 'deletions');
  await page.waitForSelector(inMessenger('.msg[data-id="own"]'));
  await page.$eval(inMessenger('.msgs'), async (box, extra) => {
    const chat = box.getRootNode().host;
    chat._modules.find((mod) => mod.key === 'telegram').capabilities = ['media_send', 'voice_send', 'contact_send',
      'sticker_send', 'polls', 'location', 'reactions', 'read_receipts', 'forward', ...extra];
    chat._hass.states['zone.home'] = { entity_id: 'zone.home', attributes: { friendly_name: 'Zuhause', latitude: 1, longitude: 2 } };
    chat._open.kind = 'group';
    chat._supports = (name) => chat._modules.find((mod) => mod.key === 'telegram').capabilities.includes(name);
    const base = { module: 'telegram', chat_id: chat._open.id };
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = [320, 180];
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#6b9bb8'; ctx.fillRect(0, 0, 320, 110);
    ctx.fillStyle = '#6f8f5a'; ctx.fillRect(0, 110, 320, 70);
    chat._signedMedia = async () => canvas.toDataURL();
    const at = (minute) => new Date(Date.UTC(2026, 0, 15, 8, minute)).toISOString();
    chat._messages = [
      { ...base, id: 'long', sender: 'Mika', ts: at(1), text: `Packliste für das Wochenende:\n${'Schlafsack, Taschenlampe, Regenjacke und Brettspiele nicht vergessen. '.repeat(20)}\nMehr: https://example.org/liste` },
      { ...base, id: 'a1', sender: 'Mika', ts: at(2), text: 'Wer bringt den Grill mit?' },
      { ...base, id: 'a2', sender: 'Mika', ts: at(3), text: 'Ich habe Kohle.' },
      { ...base, id: 'b1', sender: 'Kim', ts: at(4), text: 'Grill ist bei mir.' },
      { ...base, id: 'b2', sender: 'Kim', ts: at(4), media: 'photo', text: '' },
      { ...base, id: 'photo', out: true, ts: at(5), media: 'photo', text: 'So sah es letztes Jahr aus' },
      { ...base, id: 'link', out: true, read: true, ts: at(6), text: 'Karte: https://example.org/see' },
      { ...base, id: 'c1', out: true, ts: at(7), text: 'Bis Samstag!' },
    ];
    chat._renderMessages(true);
    chat._renderComposer();
    await Promise.resolve(); // let _loadMedia assign the signed URLs
    await Promise.all([...box.querySelectorAll('img.photo')].map((img) => img.decode()));
  }, capabilities);
  const toEnd = () => page.$eval(inMessenger('.msgs'), (box) => { box.scrollTop = box.scrollHeight; });
  await toEnd(); // the preview loads once it is in view
  await page.waitForSelector(inMessenger('.msg[data-id="link"] .link-preview'));
  await toEnd();
  return page;
}

async function openNewGroup(page, module) {
  await page.locator(inCard(`#tabChat_${module}`)).click();
  await page.waitForSelector(inMessenger(`.chat[data-module="${module}"]`), { visible: true });
  await page.locator(inMessenger('.new-group')).click();
  const dialog = inMessenger('.group-create-dialog[open]');
  await page.waitForSelector(`${dialog} .group-create-contact`, { visible: true });
  return dialog;
}

test('Lesebestätigung ändert nur die Häkchen und lässt Stern und „bearbeitet“ stehen', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'deletions');
  await page.waitForSelector(inMessenger('.msg[data-id="own"]'));
  const seen = await page.$eval(inMessenger('.msgs'), (box) => {
    const chat = box.getRootNode().host;
    chat._messages = [{
      module: 'telegram', chat_id: chat._open.id, id: 7, out: true, text: 'Bis gleich', ts: '2026-01-15T09:00:00Z',
      starred: true, edited_at: '2026-01-15T09:05:00Z',
    }];
    chat._renderMessages(true);
    const meta = box.querySelector('.meta');
    const extra = document.createElement('i');
    extra.textContent = 'x';
    meta.prepend(extra);
    const before = meta.textContent;
    chat._onEvent({ type: 'read', module: 'telegram', chat_id: chat._open.id, max_id: 7, outbox: true });
    return { before, after: meta.textContent, star: !!meta.querySelector('.msg-star'), edited: !!meta.querySelector('.edited'),
      read: meta.querySelector('.read')?.textContent };
  });
  assert.deepEqual([seen.star, seen.edited, seen.read], [true, true, '✓✓']);
  assert.equal(seen.after, seen.before.replace('✓', '✓✓'), 'everything else in the line stays');
});

test('Direktchat zeigt Zeilenumbrüche ohne zusätzliche Leerzeilen', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'chat');
  await page.click(inCard(peerActions));
  await page.click(inCard(`${peerChat}:enabled`));
  await page.waitForSelector(inCard('#chatDrawer.open'), { visible: true });
  const lines = await page.$eval(inCard('#chatDrawer .chat-list'), (list) => {
    const el = list.getRootNode().host;
    const chat = el._chat;
    const base = { time: '09:00', reactions: {}, senderName: 'Mika', isMe: false };
    chat._messages = ['Eins', 'Eins\nZwei\nDrei', 'Eins\n\nDrei'].map((text, key) => ({ ...base, key, text }))
      .concat({ ...base, key: 9, text: null, deleted: true });
    chat.renderMessages(list);
    const heights = [...list.querySelectorAll('.chat-text')].map((text) => text.offsetHeight);
    return heights.map((height) => Math.round(height / heights[0]));
  });
  assert.deepEqual(lines, [1, 3, 3, 1]);
});

test('Messenger legt eine Gruppe mit ausgewählten Kontakten an und öffnet sie', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', viewports.mobile, 'messenger-gruppe-anlegen');
  await page.locator(inCard('#tabChat_discord')).click();
  await page.waitForSelector(inMessenger('.chat[data-module="discord"]'), { visible: true });
  await page.waitForSelector(inMessenger('.new-group'), { hidden: true });

  const dialog = await openNewGroup(page, 'telegram');
  const name = `${dialog} input[name="name"]`;
  const description = `${dialog} textarea`;
  const submit = `${dialog} [type="submit"]`;
  const contacts = `${dialog} .group-create-contact`;
  assert.equal(await page.$eval(name, (el) => el.getRootNode().activeElement === el), true);
  assert.deepEqual(await page.$$eval(`${contacts} span`, (rows) => rows.map((row) => row.textContent)),
    ['Kontakt <Muster>', 'Demo-Mitglied']);
  assert.ok(await page.$eval(dialog, (el) => [...el.querySelectorAll(
    'input:not([type="hidden"]):not([type="checkbox"]), textarea, button, .group-create-contact',
  )].every((control) => control.getBoundingClientRect().height >= 48)));
  assert.ok(await page.$eval(inMessenger('.new-group'), (el) =>
    el.getBoundingClientRect().height >= 48 && el.getBoundingClientRect().width >= 48));
  assert.ok(await page.$eval(dialog, (el) =>
    el.getBoundingClientRect().width <= innerWidth && el.scrollWidth <= el.clientWidth));
  await page.keyboard.press('Escape');
  await page.waitForSelector(dialog, { hidden: true });
  assert.equal(await page.$eval(inMessenger('.new-group'), (el) => el.getRootNode().activeElement === el), true);
  assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands), []);

  await openNewGroup(page, 'telegram');
  await page.locator(name).fill('  Werkstatt <Gruppe>  ');
  assert.equal(await page.$eval(submit, (el) => el.disabled), true);
  await page.locator(description).fill('  Material <Liste>  ');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await page.click(`${contacts}:has([value="demo-member"])`);
  assert.deepEqual(await page.$$eval(`${contacts} :checked`, (inputs) => inputs.map(({ value }) => value)),
    ['demo-contact', 'demo-member']);
  await page.evaluate(() => window.uiMock.rejectGroupCreateOnce());
  await page.click(submit);
  const error = await page.waitForSelector(`${dialog} [role="alert"]:not(:empty)`, { visible: true });
  assert.equal(await error.evaluate((el) => el.textContent), 'Die Gruppe konnte nicht angelegt werden.');
  assert.equal(await page.$eval(name, (el) => el.value), '  Werkstatt <Gruppe>  ');
  await page.$eval(`${dialog} form`, (form) => {
    form.requestSubmit();
    form.requestSubmit();
  });
  await page.waitForSelector(dialog, { hidden: true });
  await page.waitForSelector(inMessenger('.chat-head .info-toggle'), { visible: true });
  assert.match(await page.$eval(inMessenger('.chat-head'), (el) => el.textContent), /Werkstatt <Gruppe>/);
  const command = {
    type: 'chatassistant/messenger/group_create', module: 'telegram', name: 'Werkstatt <Gruppe>',
    member_ids: ['demo-contact', 'demo-member'], description: 'Material <Liste>',
  };
  assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands), [command, command]);
  await page.click(inMessenger('.chat-head .back'));
  await page.waitForSelector(inMessenger('.chat[data-module="telegram"][data-id="demo-group"]'), { visible: true });
  await page.evaluate(() => window.uiMock.emitActivity({
    type: 'status', key: 'telegram', name: 'Telegram', status: 'error',
  }));
  await page.waitForSelector(inMessenger('.new-group'), { hidden: true });
});

test('Matrix-Gruppendialog verwendet die Nutzer-ID des Kontakts und englische Texte', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.desktop, 'messenger-gruppe-anlegen-en');
  const dialog = await openNewGroup(page, 'matrix');
  assert.equal(await page.$eval(dialog, (el) => el.querySelector('h3').textContent), 'New group');
  assert.equal(await page.$eval(`${dialog} textarea`, (el) => el.labels[0].textContent), 'Description (optional)');
  await page.locator(`${dialog} input[name="name"]`).fill('Matrix group');
  await page.click(`${dialog} .group-create-contact`);
  await page.click(`${dialog} [type="submit"]`);
  await page.waitForSelector(inMessenger('.chat.active[data-id="!demo-group:example.test"]'), { visible: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands), [{
    type: 'chatassistant/messenger/group_create', module: 'matrix', name: 'Matrix group',
    member_ids: ['@demo-contact:example.test'],
  }]);
});

test('Messenger teilt manuelle Kontakte und Telefonbucheinträge, zeigt Nummern und wählt über Festnetz', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'messenger-anhaenge-festnetz');
  const incoming = inMessenger('.msg[data-id="contact"]');
  const call = `${incoming} .contact-call`;
  await page.waitForSelector(call, { visible: true });
  assert.deepEqual(await page.$$eval(`${incoming} li span`, (rows) => rows.map((row) => row.textContent)),
    ['+1 202 555 0101', '+1 202 555 0102']);
  assert.equal(await page.$eval(`${incoming} strong`, (el) => el.textContent.trim()), 'Werkstatt <Muster>');
  assert.equal(await page.$(`${incoming} a.file`), null);
  assert.equal(await page.$eval(call, (el) => el.getBoundingClientRect().height), 48);
  await page.evaluate(() => {
    window.__caRuntime.state._phone.dial = (number) => { window.mockDialed = number; };
  });
  await page.click(call);
  await page.waitForFunction(() => window.mockDialed === '+12025550101');
  assert.equal(await page.evaluate(() => window.uiMock.richCommands[0].number), '+12025550101');

  await page.click(inMessenger('.attach'));
  await page.click(inMessenger('[data-loc="contact"]'));
  const dialog = inMessenger('.rich-attachment');
  await page.locator(`${dialog} [name="name"]`).fill('  Probe <Kontakt> ');
  await page.locator(`${dialog} [name="number"]`).fill('+1 202 555 0103');
  await page.$eval(card, (el) => el._updateView());
  assert.equal(await page.$eval(dialog, (el) => el.matches(':modal')), true);
  await page.evaluate(() => window.uiMock.rejectRichCommandOnce('Kontakt wird in diesem Chat nicht unterstützt.'));
  await page.click(`${dialog} [type="submit"]`);
  await page.waitForFunction((host) => document.querySelector(host).shadowRoot.querySelector('chatassistant-messenger')
    .shadowRoot.querySelector('.rich-attachment-error')?.textContent.includes('nicht unterstützt'), {}, card);
  assert.equal(await page.$eval(`${dialog} [name="name"]`, (el) => el.value.trim()), 'Probe <Kontakt>');
  await page.click(`${dialog} [type="submit"]`);
  await page.waitForSelector(inMessenger('.msg[data-id="sent-contact-3"] .msg-contact'), { visible: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands[2]), {
    type: 'chatassistant/messenger/send_contact', module: 'telegram', chat_id: 'demo-chat',
    name: 'Probe <Kontakt>', numbers: ['+1 202 555 0103'],
  });

  await page.click(inMessenger('.attach'));
  await page.click(inMessenger('[data-loc="contact"]'));
  const select = `${dialog} [name="contact_id"]`;
  await page.waitForSelector(select, { visible: true });
  await page.select(select, 'a'.repeat(64));
  assert.equal(await page.$eval(`${dialog} .contact-manual`, (el) => el.hidden), true);
  await page.click(`${dialog} [type="submit"]`);
  await page.waitForSelector(inMessenger('.msg[data-id="sent-contact-4"] .msg-contact'), { visible: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands.at(-1)), {
    type: 'chatassistant/messenger/send_contact', module: 'telegram', chat_id: 'demo-chat', contact_id: 'a'.repeat(64),
  });
});

test('Messenger erstellt Umfragen, sendet Einzel- und Mehrfachstimmen und aktualisiert Ergebnisse im laufenden Chat', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'messenger-anhaenge');
  const poll = inMessenger('.msg[data-id="poll"] .msg-poll');
  const option = `${poll} [data-option="two"]`;
  await page.waitForSelector(option, { visible: true });
  assert.equal(await page.$eval(`${poll} .poll-question`, (el) => el.textContent), 'Wann treffen wir uns <Muster>?');
  assert.equal(await page.$eval(`${poll} .poll-summary`, (el) => el.textContent), '3 Stimmen');
  await (await page.$(option)).focus();
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.uiMock.richCommands.length === 1);
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands[0]), {
    type: 'chatassistant/messenger/poll_vote', module: 'telegram', chat_id: 'demo-chat',
    message_id: 'poll', option_ids: ['two'],
  });
  await page.evaluate(() => window.uiMock.emitPollUpdate('discord', 'poll', { total_votes: 99 }));
  assert.equal(await page.$eval(`${poll} .poll-summary`, (el) => el.textContent), '3 Stimmen');
  await page.evaluate(() => {
    window.uiMock.emitPollUpdate('telegram', 'poll', {
      total_votes: 4, options: [{ id: 'one', text: 'Morgen', votes: 1 }, { id: 'two', text: 'Freitag <Muster>', votes: 3, voted: true }],
    });
  });
  assert.equal(await page.$eval(`${poll} .poll-summary`, (el) => el.textContent), '4 Stimmen');
  assert.equal(await page.$eval(`${option} .poll-bar span`, (el) => el.style.width), '75%');
  assert.equal(await page.$eval(option, (el) => el.getRootNode().activeElement === el && el.getAttribute('aria-pressed') === 'true'), true);

  const attach = inMessenger('.attach');
  await (await page.$(attach)).focus();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('End');
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('Enter');
  const dialog = inMessenger('.rich-attachment[open]');
  await page.waitForSelector(`${dialog} [name="question"]`, { visible: true });
  await page.locator(`${dialog} [name="question"]`).fill('  Welches Material? ');
  assert.deepEqual(await page.$eval(`${dialog} form`, (form) => {
    const add = form.querySelector('.add-poll-option');
    while (!add.hidden) add.click();
    const count = form.querySelectorAll('.poll-field').length;
    for (const button of [...form.querySelectorAll('.poll-field button')].slice(2)) button.click();
    return [count, form.querySelectorAll('.poll-field').length, add.hidden];
  }), [12, 2, false]);
  await page.click(`${dialog} .add-poll-option`);
  assert.equal((await page.$$(`${dialog} .poll-field`)).length, 3);
  await page.click(`${dialog} .poll-field:nth-child(3) button`);
  await page.locator(`${dialog} .poll-field:nth-child(1) input`).fill('Holz');
  await page.locator(`${dialog} .poll-field:nth-child(2) input`).fill('Papier <Muster>');
  await page.click(`${dialog} .rich-check`);
  await page.click(`${dialog} [type="submit"]`);
  const sent = inMessenger('.msg[data-id="sent-poll"] .msg-poll');
  await page.waitForSelector(`${sent} .poll-submit`, { visible: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands[1]), {
    type: 'chatassistant/messenger/poll_create', module: 'telegram', chat_id: 'demo-chat',
    question: 'Welches Material?', options: ['Holz', 'Papier <Muster>'], multiple_answers: true,
  });
  await page.click(`${sent} [data-option="0"]`);
  await page.click(`${sent} [data-option="1"]`);
  assert.equal(await page.evaluate(() => window.uiMock.richCommands.length), 2);
  await page.click(`${sent} .poll-submit`);
  await page.waitForFunction(() => window.uiMock.richCommands.length === 3);
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands.at(-1).option_ids), ['0', '1']);
  await page.evaluate(() => window.uiMock.emitPollUpdate('telegram', 'poll', { closed: true }));
  assert.equal(await page.$(`${poll} button`), null);
  assert.match(await page.$eval(`${poll} .poll-summary`, (el) => el.textContent), /Umfrage beendet/);
});

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of ['light', 'dark']) {
    test(`Messenger-Feinschliff: Anhangmenü und Eingabeleiste / ${size} / ${theme}`, async (t) => {
      const page = await openPolishedChat(t, { theme, viewport });
      const shot = (name) => checkImage(page, `messenger-${name}-${size}-${theme}`);
      await shot('verlauf');
      const press = (selector) => (viewport.hasTouch ? page.tap(selector) : page.click(selector));
      const attach = inMessenger('.attach');
      const items = inMessenger('.attach-pop button');
      const visible = () => page.$$eval(items, (buttons) => buttons.filter((b) => b.offsetParent).map((b) => b.dataset.loc));
      await press(attach);
      assert.equal(await page.$eval(attach, (el) => el.getAttribute('aria-expanded')), 'true');
      assert.deepEqual(await visible(), ['photos', ...(viewport.hasTouch ? ['camera'] : []), 'file', 'gps', 'contact', 'poll', 'animation', 'zone']);
      assert.ok(await page.$$eval(items, (buttons) => buttons.every((b) => b.offsetWidth >= 44 && b.offsetHeight >= 44)));
      await shot('anhangmenue');
      if (viewport.hasTouch) {
        assert.ok(await page.$eval(inMessenger('.composer'), (el) =>
          el.getBoundingClientRect().bottom <= el.getRootNode().querySelector('.attach-pop').getBoundingClientRect().top + 1),
        'the message field stays visible above the menu');
      }
      await page.keyboard.press('ArrowRight');
      assert.equal(await page.$eval(attach, (el) => el.getRootNode().activeElement.dataset.loc), viewport.hasTouch ? 'camera' : 'file');
      await page.keyboard.press('Escape');
      assert.equal(await page.$eval(attach, (el) => el.getRootNode().activeElement === el), true);
      assert.equal(await page.$eval(inMessenger('.camera'), (el) => el.hidden), !viewport.hasTouch);
    });
  }
}

test('Messenger-Eingabeleiste behält bei 320 px alle Funktionen', async (t) => {
  const page = await openPolishedChat(t, { viewport: { ...viewports.mobile, width: 320 } });
  await page.$eval(inMessenger('textarea'), (input) => {
    const chat = input.getRootNode().host;
    chat._tl = { enabled: true, language: 'de' };
    chat._chatLang[chat._chatKey('telegram', chat._open.id)] = 'en';
    input.value = 'Wir sind um sechs da';
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  const row = await page.$eval(inMessenger('.composer'), (el) => ({
    fits: el.scrollWidth <= el.clientWidth,
    field: el.querySelector('textarea').offsetWidth,
    small: [...el.querySelectorAll('button')].filter((b) => b.offsetParent && (b.offsetWidth < 44 || b.offsetHeight < 44)).length,
    shown: [...el.querySelectorAll('button')].filter((b) => b.offsetParent).map((b) => b.classList[1] || b.className),
  }));
  assert.deepEqual([row.fits, row.small, row.shown], [true, 0, ['attach', 'emoji-btn', 'send']]);
  assert.ok(row.field >= 144, `field is ${row.field}px`);
  await page.tap(inMessenger('.attach'));
  assert.ok(await page.$eval(inMessenger('textarea'), (el) => el.scrollHeight <= el.clientHeight + 1), 'the field grows with the text');
  assert.deepEqual((await page.$$eval(inMessenger('.attach-pop button'), (b) => b.map((x) => x.dataset.loc))).slice(0, 2), ['schedule', 'translate']);
  assert.ok(await page.$$eval(inMessenger('.attach-pop .tile'), (tiles) => tiles.every((el) => el.offsetWidth === el.offsetHeight)), 'the circles stay round');
  assert.ok(await page.$$eval(inMessenger('.attach-opt'), (all) => all.every((el) => el.scrollHeight <= el.clientHeight + 1)), 'no label is cut off');
  await checkImage(page, 'messenger-eingabe-320-light');
  await page.tap(inMessenger('[data-loc="schedule"]'));
  await page.waitForSelector(inMessenger('.sched-pop'), { visible: true });
  // A chat that can send neither files nor polls keeps both as well
  await page.$eval(inMessenger('.attach'), (button) => {
    const chat = button.getRootNode().host;
    chat._modules.find((mod) => mod.key === 'telegram').capabilities = [];
    chat._richAttachmentSupported = () => false;
    chat._renderComposer();
  });
  assert.ok(await page.$eval(inMessenger('.attach'), (el) => el.offsetWidth > 0));
  await page.$eval(inMessenger('textarea'), (input) => { input.value = ''; input.getRootNode().host._renderComposer(); });
  assert.equal(await page.$eval(inMessenger('.attach'), (el) => el.hidden), true);
});

test('Messenger-Kameraknopf öffnet die Kamera, Fotos und Datei nicht', async (t) => {
  const page = await openPolishedChat(t);
  const pick = async (selector) => {
    const [chooser] = await Promise.all([page.waitForFileChooser(), page.tap(inMessenger(selector))]);
    await chooser.cancel();
    return page.$eval(inMessenger('.file-input'), (el) => [el.accept, el.hasAttribute('capture')]);
  };
  assert.deepEqual(await pick('.camera'), ['image/*,video/*', true]);
  await page.tap(inMessenger('.attach'));
  assert.deepEqual(await pick('[data-loc="photos"]'), ['image/*,video/*', false]);
  await page.tap(inMessenger('.attach'));
  assert.deepEqual(await pick('[data-loc="file"]'), ['', false]);
});

test('Messenger-Blasen: Spitze am Ende einer Folge, lange Texte und Weiterleiten', async (t) => {
  const page = await openPolishedChat(t);
  const tails = () => page.$$eval(inMessenger('.msgs .msg.tail'), (rows) => rows.map((row) => row.dataset.id));
  assert.deepEqual(await tails(), ['a2', 'b2', 'c1']);
  await page.$eval(inMessenger('.msgs'), (box) => {
    const chat = box.getRootNode().host;
    window.forwarded = [];
    chat._forwardMessage = (m) => { window.forwarded.push(m.id); };
    const m = { module: 'telegram', chat_id: chat._open.id, id: 'c2', out: true, ts: '2026-01-15T08:08:00Z', text: 'Und bringt Kuchen mit.' };
    chat._appendMessage(m);
  });
  assert.deepEqual(await tails(), ['a2', 'b2', 'c2'], 'the point moves to the new last bubble');

  const text = inMessenger('.msg[data-id="long"] .msg-text');
  const more = inMessenger('.msg[data-id="long"] .read-more');
  const clipped = () => page.$eval(text, (el) => el.scrollHeight > el.clientHeight + 4);
  assert.equal(await page.$$eval(inMessenger('.read-more'), (all) => all.length), 1);
  assert.equal(await clipped(), true);
  await page.$eval(more, (el) => { el.scrollIntoView({ block: 'center' }); el.click(); });
  assert.deepEqual([await clipped(), await page.$eval(more, (el) => [el.textContent, el.getAttribute('aria-expanded')])],
    [false, ['Weniger anzeigen', 'true']]);
  await page.$eval(more, (el) => el.getRootNode().host._renderMessages(false));
  assert.equal(await clipped(), false, 'stays open after a redraw');
  await page.$eval(more, (el) => el.click());
  assert.equal(await clipped(), true);
  await page.$eval(`${text} a`, (el) => el.focus());
  assert.equal(await clipped(), false, 'a focused link is never hidden');

  assert.deepEqual(await page.$$eval(inMessenger('.msg-forward'), (all) => all.map((b) => b.closest('.msg').dataset.id)), ['long', 'b2', 'photo', 'link']);
  for (const id of ['photo', 'link']) await page.$eval(inMessenger(`.msg[data-id="${id}"] .msg-forward`), (el) => el.click());
  assert.deepEqual(await page.evaluate(() => window.forwarded), ['photo', 'link']);
  assert.ok(await page.$eval(inMessenger('.msgs'), (box) => box.scrollWidth <= box.clientWidth), 'nothing sticks out sideways');
});

for (const [kind, text] of [['langer Absatz', 'Eine Zeile mit Text. '.repeat(60)], ['viele kurze Zeilen', 'Zeile\n'.repeat(20)]]) {
  test(`Direktchat: Blasenspitze und „Mehr lesen“ / ${kind}`, async (t) => {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    await openMock(page, 'dark', viewports.mobile, 'chat');
    const seen = await page.$eval(card, (el, text) => {
      const list = document.createElement('div');
      list.className = 'chat-list';
      el.shadowRoot.append(list);
      const chat = new el._chat.constructor();
      const base = { time: '09:00', reactions: {} };
      chat._messages = [
        { ...base, key: 1, isMe: false, senderName: 'Mika', text: 'Hallo' },
        { ...base, key: 2, isMe: false, senderName: 'Mika', text },
        { ...base, key: 3, isMe: true, senderName: 'Ich', text: 'Danke!' },
      ];
      chat.renderMessages(list);
      const state = () => [list.querySelector('.long').scrollHeight > list.querySelector('.long').clientHeight + 4,
        list.querySelector('.chat-more').getAttribute('aria-expanded')];
      const out = [[...list.querySelectorAll('.tail')].map((row) => row.dataset.key), state()];
      list.querySelector('.chat-more').click();
      out.push(state());
      chat.renderMessages(list);
      out.push(state());
      list.querySelector('.chat-more').click();
      out.push(state());
      return out;
    }, text);
    assert.deepEqual(seen, [['2', '3'], [true, 'false'], [false, 'true'], [false, 'true'], [true, 'false']]);
  });
}

test('Messenger-Reaktion mit freiem Emoji nur, wo der Messenger es erlaubt', async (t) => {
  const open = async (capabilities) => {
    const page = await openPolishedChat(t, { capabilities });
    await page.tap(inMessenger('.msg[data-id="c1"] .msg-actions'));
    await page.waitForSelector(inMessenger('.msg-reaction-picker'), { visible: true });
    return page;
  };
  const fixed = await open([]);
  assert.equal(await fixed.$(inMessenger('[data-act="react-more"]')), null);
  const page = await open(['any_reaction']);
  await page.$eval(inMessenger('.msgs'), (box) => {
    window.reacted = [];
    box.getRootNode().host._setReaction = (m, emoji) => { window.reacted.push([m.id, emoji]); };
  });
  await page.tap(inMessenger('[data-act="react-more"]'));
  await page.type(inMessenger('.emoji-search'), '🦊 bitte');
  await page.tap(inMessenger('.emoji-item'));
  assert.deepEqual(await page.evaluate(() => window.reacted), [['c1', '🦊']]);
  assert.equal(await page.$eval(inMessenger('textarea'), (el) => el.value), '', 'nothing lands in the message field');
  assert.equal(await page.$eval(inMessenger('.emoji-pop'), (el) => el.hidden), true);
});

test('Messenger-Info zeigt nur gemeldete Angaben', async (t) => {
  const page = await openPolishedChat(t);
  const info = async (id) => {
    await page.$eval(inMessenger(`.msg[data-id="${id}"] .msg-actions`), (el) => el.click());
    await page.$eval(inMessenger('.msg-menu [data-act="info"]'), (el) => el.click());
    const list = await page.waitForSelector(inCard('.msg-info'), { visible: true }).catch(() => page.waitForSelector(inMessenger('.msg-info'), { visible: true }));
    const rows = await list.$$eval('dt', (all) => all.map((dt) => [dt.textContent, dt.nextElementSibling.textContent]));
    await list.evaluate((el) => el.parentElement.querySelector('[data-act="ok"]').click());
    return Object.fromEntries(rows);
  };
  assert.deepEqual(Object.keys(await info('b1')), ['Von', 'Empfangen']);
  assert.equal((await info('link')).Gelesen, 'Ja');
  assert.equal((await info('c1')).Gelesen, 'Noch nicht gemeldet');
  await page.$eval(inMessenger('.msgs'), (box) => { box.getRootNode().host._modules.find((m) => m.key === 'telegram').capabilities = []; });
  assert.equal((await info('c1')).Gelesen, 'Meldet dieser Messenger nicht');
});

test('Messenger bietet passende Anhänge an und zeigt Discord-Umfragen ohne Stimmabgabe', async (t) => {
  const page = await openMessengerChat(t, 'discord', 'light', viewports.desktop, 'messenger-anhaenge-en');
  const poll = inMessenger('.msg[data-id="poll"] .msg-poll');
  await page.waitForSelector(poll);
  assert.equal(await page.$eval(`${poll} .poll-summary`, (el) => el.textContent), '3 votes');
  assert.equal(await page.$(`${poll} button`), null);
  await page.click(inMessenger('.attach'));
  const options = inMessenger('.attach-pop button');
  assert.deepEqual(await page.$$eval(options, (buttons) => buttons.map((b) => b.textContent.trim())), [
    'Photos', 'File', 'Contact', 'Poll', 'GIF',
  ]);
  await page.keyboard.press('Escape');
  assert.equal(await page.$eval(inMessenger('.attach'), (button) => button.getRootNode().activeElement === button), true);
  await page.click(inCard('#tabChat_text_only'));
  await page.click(inMessenger('.chat[data-module="text_only"]'));
  assert.equal(await page.$eval(inMessenger('.attach'), (button) => button.hidden), true);
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands), []);
});

test('Messenger sendet WebP-Sticker und GIF-Dateien und rendert beide Medienformate im Chat', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'messenger-anhaenge');
  const sticker = inMessenger('.msg[data-id="sticker"]');
  const gif = inMessenger('.msg[data-id="gif-video"] video');
  await page.waitForSelector(`${sticker} img[src$=".webp"]`);
  await page.waitForSelector(`${gif}[src$=".webm"]`);
  assert.equal(await page.$eval(sticker, (el) => getComputedStyle(el).backgroundColor), 'rgba(0, 0, 0, 0)');
  assert.deepEqual(await page.$eval(gif, (el) => [el.offsetWidth, el.offsetHeight]), [200, 120]);
  assert.deepEqual(await page.$eval(gif, (el) => [el.muted, el.loop, el.autoplay, el.playsInline]), [true, true, true, true]);
  await page.waitForSelector(inMessenger('.msg[data-id="gif-image"] img[src$=".gif"]'));
  assert.equal(await page.$eval(inMessenger('.msg[data-id="contact"] .contact-call'), (button) => button.hidden), true);
  const dialog = inMessenger('.rich-attachment[open]');
  async function send(filename) {
    await page.click(inMessenger('.attach'));
    await page.click(inMessenger('[data-loc="animation"]'));
    const input = await page.waitForSelector(`${dialog} input[type="file"]`);
    assert.equal(await input.evaluate((el) => el.accept), '.webp,.tgs,.gif');
    await input.uploadFile(join(import.meta.dirname, filename));
    await page.click(`${dialog} [type="submit"]`);
  }
  await send('mock-sticker.webp');
  await page.waitForSelector(inMessenger('.msg[data-id="sent-sticker"] img[src$=".webp"]'));
  const bytes = await readFile(join(import.meta.dirname, 'mock-sticker.webp'));
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands[0]), {
    type: 'chatassistant/messenger/send_sticker', module: 'telegram', chat_id: 'demo-chat',
    filename: 'mock-sticker.webp', content_base64: bytes.toString('base64'),
  });
  await send('mock-animation.gif');
  await page.waitForSelector(inMessenger('.msg[data-id="sent-gif"] video[src$=".webm"]'));
  assert.deepEqual(await page.evaluate(() => window.uiMock.richCommands[1]), {
    path: '/api/chatassistant/messenger/upload/telegram/demo-chat', method: 'POST',
    name: 'mock-animation.gif', mime: 'image/gif', reply_to: null,
  });
});

test('Globale Suche entprellt, verwirft alte Antworten und springt per Tastatur zum anderen Messenger', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.desktop, 'messenger-suche-info');
  await page.click(inCard('#tabChat_discord'));
  const input = inMessenger('.global-input');
  const status = inMessenger('.global-status');
  const commands = () => page.evaluate(() => window.uiMock.globalSearchCommands);
  await page.focus(input);
  assert.match(await page.$eval(status, (el) => el.textContent), /mindestens 2 Zeichen/);
  await page.$eval(input, (el) => {
    for (const value of ['La', 'Lang', 'Langsam']) {
      el.value = value;
      el.dispatchEvent(new Event('input'));
    }
  });
  assert.equal((await commands()).length, 0);
  assert.match(await page.$eval(status, (el) => el.textContent), /Suche läuft/);
  await page.waitForFunction(() => window.uiMock.globalSearchCommands.length === 1);
  assert.deepEqual(await commands(), [
    { type: 'chatassistant/messenger/search_all', query: 'Langsam', kinds: ['text'] },
  ]);
  await page.locator(input).fill('Werkstatt');
  await page.keyboard.press('Enter');
  const first = inMessenger('.global-hit[data-hit="0"]');
  const second = inMessenger('.global-hit[data-hit="1"]');
  await page.waitForSelector(second, { visible: true });
  await page.evaluate(() => window.uiMock.resolveSlowSearch());
  assert.equal(await page.$eval(`${first} mark`, (el) => el.textContent), 'Werkstatt');
  assert.match(await page.$eval(first, (el) => el.textContent), /<Treffpunkt>/);
  assert.equal(await page.$(`${first} treffpunkt`), null);
  assert.equal((await commands()).length, 2);

  const tab = (kind) => inMessenger(`#globalSearchResults-${kind}`);
  await page.focus(tab('text'));
  for (const kind of ['media', 'link', 'document']) {
    await page.keyboard.press('ArrowRight');
    await page.waitForSelector(`${tab(kind)}[aria-selected="true"]`);
    await page.waitForSelector(first, { visible: true });
    assert.equal((await commands()).at(-1).kinds[0], kind);
    assert.equal(await page.$eval(tab(kind), (el) => el.getRootNode().activeElement === el), true);
  }
  await page.keyboard.press('Home');
  await page.waitForSelector(second, { visible: true });
  await page.focus(input);
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('ArrowDown');
  assert.equal(await page.$eval(second, (el) => el.getRootNode().activeElement === el), true);
  await page.keyboard.press('ArrowUp');
  assert.equal(await page.$eval(first, (el) => el.getRootNode().activeElement === el), true);
  await page.keyboard.press('Enter');
  const hit = inMessenger('.msg[data-id="text-hit"].flash');
  await page.waitForSelector(hit, { visible: true });
  assert.equal(await page.$eval(hit, (el) => el.getRootNode().activeElement === el), true);
  await page.waitForSelector(inCard('#tabChat_telegram[aria-selected="true"]'));
});

test('Globale Suche zeigt leere Ergebnisse, lädt Folgeseiten und öffnet einen Archivtreffer', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', viewports.mobile, 'messenger-suche-info-en');
  await page.click(inCard('#tabChat_discord'));
  const input = inMessenger('.global-input');
  const status = () => page.$eval(inMessenger('.global-status'), (el) => el.textContent);
  const find = async (value) => {
    await page.locator(input).fill(value);
    await page.keyboard.press('Enter');
    await page.waitForSelector(inMessenger('.global-hits[aria-busy="false"]'));
  };
  assert.equal(await page.$eval(input, (el) => el.getAttribute('aria-label')), 'Search all messengers');
  await find('Ohne Treffer');
  assert.match(await status(), /Nothing found/);
  await find('Fehler');
  assert.match(await status(), /Global search failed/);
  await page.keyboard.press('Escape');
  await page.waitForSelector(inMessenger('.local-chats'), { visible: true });
  assert.equal(await page.$eval(input, (el) => el.value), '');
  await find('Leseliste');
  await page.click(inMessenger('.global-more'));
  await page.waitForSelector(inMessenger('.global-hit'), { visible: true });
  assert.equal(await page.evaluate(() => window.uiMock.globalSearchCommands.at(-1).before), 'demo-next');
  await find('Archivtreffer');
  await page.click(inMessenger('.global-hit'));
  await page.waitForSelector(inMessenger('.msg[data-id="archive-hit"].flash'), { visible: true });
  assert.match(await page.$eval(inMessenger('.chat-head'), (el) => el.textContent), /Archivgruppe/);
});

test('Chat-Info verwendet Galerien und Stummschaltung und verwaltet eine Gruppe mit Bestätigung', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'messenger-suche-info');
  const info = inMessenger('.info-toggle');
  const action = (name) => inMessenger(`.g-info [data-g="${name}"]`);
  const tab = (kind) => inMessenger(`#chatInfoPanel-${kind}`);
  const dialog = inMessenger('.ca-dialog');
  const confirm = `${dialog} [data-act="ok"]`;
  const cancel = `${dialog} [data-act="cancel"]`;
  const commands = () => page.evaluate(() => window.uiMock.groupCommands);
  await page.focus(info);
  await page.keyboard.press('Enter');
  await page.waitForSelector(action('group-name'), { visible: true });
  assert.deepEqual(await page.$$eval(inMessenger('.gallery .g-tab:not([hidden])'), (tabs) =>
    tabs.map((el) => el.dataset.kind)), ['info', 'media', 'docs', 'links', 'members']);
  assert.ok(await page.$$eval(inMessenger('.gallery .g-tab:not([hidden]), .gallery .g-info button'),
    (buttons) => buttons.every((el) => el.getBoundingClientRect().height >= 48)));
  await page.focus(tab('info'));
  await page.keyboard.press('ArrowRight');
  await page.waitForSelector(inMessenger('.g-tile.video'), { visible: true });
  await page.keyboard.press('ArrowRight');
  await page.waitForSelector(inMessenger('.g-main[data-name="Werkstatt-Plan.pdf"]'), { visible: true });
  await page.keyboard.press('ArrowRight');
  await page.waitForSelector(inMessenger('.g-main[href="https://example.test/termine"]'), { visible: true });
  await page.keyboard.press('ArrowRight');
  await page.waitForSelector(action('member-add'), { visible: true });

  await page.click(action('member-add'));
  await page.locator(`${dialog} input`).fill('demo-new');
  await page.click(confirm);
  await page.waitForFunction((selector) => document.querySelector(selector).shadowRoot
    .querySelector('chatassistant-messenger').shadowRoot.querySelector('.g-members').textContent.includes('demo-new'), {}, card);
  await page.click(`${action('member-admin')}[data-member="demo-member"]`);
  await page.click(confirm);
  await page.waitForSelector(`${action('member-admin')}[data-member="demo-member"][aria-label$="entziehen"]`);
  await page.click(`${action('member-admin')}[data-member="demo-member"]`);
  await page.click(confirm);
  await page.waitForSelector(`${action('member-admin')}[data-member="demo-member"][aria-label$="vergeben"]`);
  await page.click(`${action('member-remove')}[data-member="demo-new"]`);
  assert.equal(await page.$eval(cancel, (el) => el.getRootNode().activeElement === el), true);
  assert.equal(await page.$eval(`${dialog} p`, (el) => el.textContent), 'Möchtest du „demo-new“ entfernen?');
  await page.keyboard.press('Escape');
  await page.waitForSelector(dialog, { hidden: true });
  assert.equal((await commands()).length, 3);
  await page.click(`${action('member-remove')}[data-member="demo-new"]`);
  await page.click(confirm);
  await page.waitForSelector(`${action('member-remove')}[data-member="demo-new"]`, { hidden: true });

  await page.click(tab('info'));
  await page.click(action('group-name'));
  await page.locator(`${dialog} input`).fill('Werkstatt-Team');
  await page.click(confirm);
  await page.waitForSelector(`${info}[aria-label*="Werkstatt-Team"]`);
  await page.click(action('group-description'));
  await page.locator(`${dialog} textarea`).fill('');
  await page.click(confirm);
  await page.waitForSelector(inMessenger('.g-description'), { hidden: true });
  await page.click(action('mute'));
  await page.select(`${dialog} select`, '8h');
  await page.click(confirm);
  await page.waitForSelector(action('mute'), { visible: true });
  assert.match(await page.$eval(action('mute'), (el) => el.textContent), /aufheben/);
  await page.click(action('group-leave'));
  assert.equal(await page.$eval(cancel, (el) => el.getRootNode().activeElement === el), true);
  await page.keyboard.press('Escape');
  await page.waitForSelector(dialog, { hidden: true });
  assert.deepEqual((await commands()).map(({ type }) => type.split('/').at(-1)),
    ['group_members', 'group_admin', 'group_admin', 'group_members', 'group_update', 'group_update', 'set']);
  assert.deepEqual((await commands()).slice(0, 6).map(({ type, ...fields }) => fields), [
    { module: 'telegram', chat_id: 'demo-chat', action: 'add', member_ids: ['demo-new'] },
    { module: 'telegram', chat_id: 'demo-chat', member_id: 'demo-member', admin: true },
    { module: 'telegram', chat_id: 'demo-chat', member_id: 'demo-member', admin: false },
    { module: 'telegram', chat_id: 'demo-chat', action: 'remove', member_ids: ['demo-new'] },
    { module: 'telegram', chat_id: 'demo-chat', name: 'Werkstatt-Team' },
    { module: 'telegram', chat_id: 'demo-chat', description: '' },
  ]);
  await page.click(action('group-leave'));
  await page.click(confirm);
  await page.waitForSelector(inMessenger('.gallery'), { hidden: true });
  assert.equal((await commands()).at(-1).type, 'chatassistant/messenger/group_leave');
  await page.waitForSelector(inMessenger('.chat[data-module="telegram"]'), { hidden: true });
});

test('Gruppenmitglieder aus Direktchats wählen und Backend-Fehler sicher anzeigen', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'messenger-gruppen');
  const dialog = inMessenger('.ca-dialog');
  const confirm = `${dialog} [data-act="ok"]`;
  const nameAction = inMessenger('[data-g="group-name"]');
  await page.click(inMessenger('.info-toggle'));
  await page.waitForSelector(nameAction, { visible: true });
  await page.evaluate(() => window.uiMock.rejectGroupUpdateOnce('Änderung verweigert <b>Demo</b>'));
  await page.click(nameAction);
  await page.locator(`${dialog} input`).fill('Neuer Name');
  await page.click(confirm);
  const toast = await page.waitForSelector(inMessenger('.ca-toast.error'), { visible: true });
  assert.match(await toast.evaluate((el) => el.textContent), /Änderung verweigert <b>Demo<\/b>/);
  assert.equal(await toast.$('b'), null);
  assert.equal(await page.$eval(inMessenger('.g-title'), (el) => el.textContent), 'Werkstattgruppe');

  await page.click(inMessenger('#chatInfoPanel-members'));
  await page.click(inMessenger('[data-g="member-add"]'));
  const choices = `${dialog} .ca-choice-list button`;
  assert.deepEqual(await page.$$eval(choices, (buttons) => buttons.map((el) => el.firstElementChild.textContent)),
    ['Kontakt <Muster>', 'Mitglieds-ID eingeben']);
  assert.ok(await page.$$eval(`${dialog} button, ${dialog} input`,
    (controls) => controls.every((el) => el.getBoundingClientRect().height >= 48)));
  assert.equal(await page.$eval(confirm, (el) => el.disabled), true);
  await page.locator(`${dialog} input`).fill('Muster');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await page.click(confirm);
  await page.waitForSelector(inMessenger('[data-g="member-remove"][data-member="demo-contact"]'));
  assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands.at(-1)), {
    type: 'chatassistant/messenger/group_members', module: 'telegram', chat_id: 'demo-chat',
    action: 'add', member_ids: ['demo-contact'],
  });
  assert.match(await page.$eval(inMessenger('.g-members'), (el) => el.textContent), /Kontakt <Muster>/);
});

test('Gruppen-Info lädt Namen, Mitglieder und Rechte bei Messenger-Events nach', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'messenger-suche-info');
  const nameAction = inMessenger('[data-g="group-name"]');
  const members = inMessenger('#chatInfoPanel-members');
  const confirm = inMessenger('.ca-dialog [data-act="ok"]');
  await page.click(inMessenger('.info-toggle'));
  await page.waitForSelector(nameAction, { visible: true });
  await page.click(nameAction);
  await page.evaluate(() => {
    window.uiMock.updateGroupInfo({
      name: 'Gruppe <extern>', description: 'Externe Beschreibung',
      is_admin: false, members: [{ id: 'demo-external', name: 'Externes Mitglied' }],
    });
    for (const id of ['demo-event-1', 'demo-event-2']) {
      window.uiMock.emitActivity({
        type: 'message', chat: { id: 'demo-chat', name: 'Gruppe <extern>', kind: 'group' },
        message: { id, module: 'telegram', chat_id: 'demo-chat', out: true, text: 'Gruppennachricht' },
      });
    }
  });
  await page.click(confirm);
  await page.waitForSelector(confirm, { hidden: true });
  await page.waitForSelector(nameAction, { hidden: true });
  assert.equal(await page.$eval(inMessenger('.g-title'), (el) => el.textContent), 'Gruppe <extern>');
  assert.equal(await page.$eval(inMessenger('.g-description'), (el) => el.textContent), 'Externe Beschreibung');
  assert.equal(await page.evaluate(() => window.uiMock.wsCommands.filter((type) =>
    type === 'chatassistant/messenger/chat_info').length), 2);
  assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands), []);
  await page.click(members);
  assert.match(await page.$eval(inMessenger('.g-members'), (el) => el.textContent), /Externes Mitglied/);
  assert.equal(await page.$(inMessenger('[data-g="member-remove"]')), null);

  await page.evaluate(() => {
    window.uiMock.updateGroupInfo({
      is_admin: true, can_manage: undefined,
      members: [{ id: 'demo-status', name: 'Mitglied nach Statuswechsel' }],
    });
    window.uiMock.emitActivity({ type: 'status', key: 'telegram', status: 'connected', name: 'Telegram' });
  });
  await page.waitForFunction((selector) => document.querySelector(selector).shadowRoot
    .querySelector('chatassistant-messenger').shadowRoot.querySelector('.g-members').textContent
    .includes('Mitglied nach Statuswechsel'), {}, card);
  assert.equal(await page.$(inMessenger('[data-g="member-add"]')), null);
});

test('Chat-Info reagiert nur auf group_changed für den geöffneten Chat und Messenger', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'messenger-suche-info');
  await page.click(inMessenger('.info-toggle'));
  await page.waitForSelector(inMessenger('[data-g="group-name"]'), { visible: true });
  const description = inMessenger('.g-description');
  const refreshes = () => page.evaluate(() => window.uiMock.wsCommands.filter((type) =>
    type === 'chatassistant/messenger/chat_info').length);
  assert.equal(await refreshes(), 1);
  await page.evaluate(() => {
    window.uiMock.updateGroupInfo({ description: 'Neues Thema <Demo>' });
    window.uiMock.emitActivity({ type: 'group_changed', chat_id: 'anderer-chat' });
    window.uiMock.emitActivity({ type: 'group_changed', module: 'matrix' });
  });
  assert.equal(await refreshes(), 1);
  assert.equal(await page.$eval(description, (el) => el.textContent), 'Termine und Material für die Werkstatt.');
  await page.evaluate(() => window.uiMock.emitActivity({ type: 'group_changed' }));
  await page.waitForSelector(inMessenger('.g-description ::-p-text(Neues Thema <Demo>)'), { visible: true });
  assert.equal(await page.$eval(description, (el) => el.textContent), 'Neues Thema <Demo>');
  assert.equal(await refreshes(), 2);
  await page.click(inMessenger('[data-g="close"]'));
  await page.evaluate(() => window.uiMock.emitActivity({ type: 'group_changed' }));
  assert.equal(await refreshes(), 2);
});

for (const module of ['discord', 'text_only']) {
  test(`Chat-Info blendet Verwaltungsaktionen ohne Berechtigung aus / ${module}`, async (t) => {
    const page = await openMessengerChat(t, module, 'light', viewports.desktop, 'messenger-suche-info');
    const toggle = inMessenger('.info-toggle');
    await page.click(toggle);
    await page.waitForSelector(inMessenger('.g-info .g-profile'), { visible: true });
    await page.waitForFunction(() => window.uiMock.wsCommands.includes('chatassistant/messenger/chat_info'));
    assert.equal(await page.$(inMessenger('.g-manage')), null);
    const members = inMessenger('#chatInfoPanel-members');
    if (module === 'discord') {
      await page.waitForSelector(members, { hidden: true });
      assert.match(await page.$eval(inMessenger('.g-pin'), (el) => el.textContent), /Angeheftet/);
    } else {
      await page.click(members);
      assert.match(await page.$eval(inMessenger('.g-info'), (el) => el.textContent), /Keine Mitglieder/);
      assert.equal(await page.$(inMessenger('.g-info button')), null);
    }
    await page.keyboard.press('Escape');
    await page.waitForSelector(inMessenger('.gallery'), { hidden: true });
    assert.equal(await page.$eval(toggle, (el) => el.getRootNode().activeElement === el), true);
    assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands), []);
  });
}

for (const [size, theme] of [['desktop', 'light'], ['mobile', 'dark']]) {
  test(`Messenger-Linkvorschau erscheint beim Scrollen und nutzt den URL-Cache / ${size} / ${theme}`, async (t) => {
    const page = await openMessengerChat(t, 'telegram', theme, viewports[size], 'link-preview');
    const incoming = inMessenger('[data-id="incoming"] .link-preview');
    const outgoing = inMessenger('[data-id="outgoing"].out .link-preview');
    await page.waitForSelector(incoming, { visible: true });
    await page.waitForSelector(outgoing, { visible: true });
    assert.deepEqual(await page.evaluate(() => window.uiMock.linkPreviewCommands), ['https://example.test/first']);
    const preview = await page.$eval(incoming, (el) => ({
      href: el.href, target: el.target, rel: el.rel, label: el.getAttribute('aria-label'),
      title: el.querySelector('strong').textContent,
      site: el.querySelector('.link-preview-site').textContent,
      description: el.querySelector('.preview-desc').textContent,
    }));
    assert.deepEqual(preview, {
      href: 'https://example.test/first', target: '_blank', rel: 'noopener noreferrer',
      label: 'Vorschau <Demo> – Linkvorschau, öffnet in einem neuen Tab',
      title: 'Vorschau <Demo>', site: 'Beispielseite', description: 'Eine Beschreibung zur Seite.',
    });
    const thumbnail = await page.waitForSelector(`${incoming} img`);
    await page.waitForFunction((img) => img.naturalWidth > 0, {}, thumbnail);
    assert.match(await thumbnail.evaluate((img) => img.src), /^data:image\/gif;base64,/);

    await page.$eval(inMessenger('.msgs'), (el) => { el.scrollTop = 0; });
    const older = inMessenger('[data-id="older"] .link-preview');
    await page.waitForSelector(older, { visible: true });
    assert.equal(await page.$(`${older} img`), null);
    assert.deepEqual(await page.evaluate(() => window.uiMock.linkPreviewCommands), [
      'https://example.test/first', 'https://example.test/older',
    ]);
  });
}

for (const [mode, label] of [['error', 'bei Fehler'], ['disabled', 'bei abgeschalteter Funktion']]) {
  test(`Messenger-Linkvorschau bleibt ${label} verborgen`, async (t) => {
    const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, `link-preview-${mode}`);
    await page.waitForFunction(() => window.uiMock.linkPreviewCommands.length > 0);
    const input = inMessenger('textarea');
    await page.locator(input).fill('https://example.test/first');
    await new Promise((resolve) => setTimeout(resolve, 750));
    assert.deepEqual(await page.evaluate(() => window.uiMock.linkPreviewCommands), ['https://example.test/first']);
    assert.equal(await page.$(inMessenger('.link-preview')), null);
    assert.equal(await page.$(inMessenger('.ca-toasts')), null);
  });
}

// Fester Platz je Angabe, wie vom Backend: Signal meldet ACI und Nummer, WhatsApp Nummer und LID
const accountMarks = {
  a1: '0a1f5c3e9b7d2468', a2: '1b2e6d4fac8e3579', b1: '2c3d7e50bd9f468a',
  c1: '3d4c8f61cea0579b', c2: '4e5b9072dfb168ac', d1: '5f6aa183e0c279bd',
};
for (const { key, label, partial, away } of [
  {
    key: 'signal', label: 'Signal', away: ['', accountMarks.c2],
    partial: [['', accountMarks.a2], [accountMarks.a1, accountMarks.a2], ['', accountMarks.a2]],
  },
  {
    key: 'whatsapp', label: 'WhatsApp', away: [accountMarks.c1, ''],
    partial: [[accountMarks.a1, ''], ['', accountMarks.a2], [accountMarks.a1, accountMarks.a2]],
  },
]) {
  test(`Ein anderes Konto schließt den offenen Chat, eine Unterbrechung nicht / ${label}`, async (t) => {
    const page = await browser.newPage();
    t.after(() => page.close());
    await page.goto(`${origin}/matrix-avatar-test`);
    await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
    const result = await page.evaluate(async ({ key, label, partial, away, marks }) => {
      const element = document.createElement('chatassistant-messenger');
      document.querySelector('main').append(element);
      const connection = Object.assign(new EventTarget(), {
        subscribeMessage: async (listener) => { emit = listener; return () => {}; },
      });
      const sent = [];
      let emit;
      let owner = 'A';
      let hold = null;
      let account = partial[0];
      const mod = (extra = {}) => ({ key, name: label, status: 'connected', error: null, new_chat: true, capabilities: [], send_typing: false, ...extra });
      const until = async (check) => {
        const end = Date.now() + 5000;
        while (!check()) {
          if (Date.now() > end) throw new Error(`timeout: ${check}`);
          await new Promise((done) => { setTimeout(done, 10); });
        }
      };
      element.hass = {
        language: 'de',
        user: { id: 'demo', is_admin: true },
        connection,
        async callWS(message) {
          if (message.type === 'chatassistant/messenger/modules') return [mod(account ? { account } : {}), mod({ key: 'matrix', name: 'Matrix' })];
          if (message.type === 'chatassistant/messenger/chats') {
            const chats = [{ module: key, id: 'x', name: owner }, { module: 'matrix', id: 'm', name: 'Matrix' }];
            if (hold) await hold;
            return { chats };
          }
          if (message.type === 'chatassistant/messenger/messages') {
            return { messages: [{ id: '1', module: message.module, chat_id: message.chat_id, text: `Verlauf ${owner}` }] };
          }
          if (message.type === 'chatassistant/messenger/send') sent.push(message);
          return {};
        },
      };
      const root = element.shadowRoot;
      const input = () => root.querySelector('textarea');
      const names = () => [...root.querySelectorAll('.chat-list .name')].map((row) => row.textContent.trim());
      const status = (extra) => emit({ type: 'status', ...mod(extra) });
      const open = async (module, id) => {
        await until(() => element._findChat(module, id));
        await element._openChat(module, id);
        input().value = 'Halb fertig';
        input().dispatchEvent(new Event('input'));
      };
      const seen = () => ({
        open: element._open?.id ?? null, text: input().value,
        history: root.querySelector('.msgs').textContent.includes('Verlauf A'),
        draft: element._getDraft(key, 'x'), mode: root.querySelector('.wrap').dataset.mode,
      });
      const steps = {};
      await until(() => emit && element._chats.length);
      await open(key, 'x');

      // Verbindung weg und wieder da, dabei sind nicht immer beide Angaben bekannt
      status({ status: 'starting', account: partial[0] });
      status({ status: 'error', error: 'failed' });
      steps.partial = partial.slice(1).map((next) => {
        account = next;
        status({ account: next });
        return element._open?.id === 'x' && element._getDraft(key, 'x');
      });
      connection.dispatchEvent(new Event('ready'));
      await until(() => element._chats.length);
      steps.interrupted = seen();

      // Eine Chatliste des alten Kontos ist noch unterwegs, dann meldet sich ein anderes
      let release;
      hold = new Promise((done) => { release = done; });
      status({ account: [marks.a1, marks.a2] });
      await new Promise((done) => { setTimeout(done, 20); });
      hold = null;
      owner = 'B';
      status({ account: [marks.b1, marks.a2] });
      steps.gone = names();
      await until(() => names().includes('B'));
      release();
      await new Promise((done) => { setTimeout(done, 50); });
      steps.list = names();
      steps.switched = seen();
      steps.notice = document.body.textContent.includes(`${label} ist jetzt mit einem anderen Konto verbunden`)
        || root.textContent.includes(`${label} ist jetzt mit einem anderen Konto verbunden`);
      await element._send();
      steps.sent = sent.length;

      // Wechsel, während die Seite getrennt war
      await open(key, 'x');
      account = away;
      connection.dispatchEvent(new Event('ready'));
      await until(() => !element._open);
      steps.reconnected = seen();

      // Ein offener Chat eines anderen Messengers bleibt
      await open('matrix', 'm');
      status({ account: [marks.d1, ''] });
      steps.other = { open: element._open?.id, text: input().value };
      return steps;
    }, { key, label, partial, away, marks: accountMarks });
    const closed = { open: null, text: '', history: false, draft: '', mode: 'list' };
    assert.deepEqual(result, {
      partial: partial.slice(1).map(() => 'Halb fertig'),
      interrupted: { open: 'x', text: 'Halb fertig', history: true, draft: 'Halb fertig', mode: 'chat' },
      gone: ['Matrix'], list: ['B', 'Matrix'], switched: closed, notice: true, sent: 0,
      reconnected: closed, other: { open: 'm', text: 'Halb fertig' },
    });
  });
}

test('Messenger-Linkvorschau im Entwurf ist entprellt und per Tastatur ausblendbar', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'link-preview');
  await page.waitForSelector(inMessenger('.msg .link-preview'), { visible: true });
  const input = inMessenger('textarea');
  const preview = inMessenger('.draft-link-preview .link-preview');
  await page.locator(input).fill('https://example.test/temporary');
  const draft = 'Siehe http://example.test/draft und https://example.test/second';
  await page.locator(input).fill(draft);
  assert.equal(await page.$(preview), null);
  await page.waitForSelector(preview, { visible: true });
  assert.equal(await page.$eval(preview, (el) => el.href), 'http://example.test/draft');
  assert.deepEqual(await page.evaluate(() => window.uiMock.linkPreviewCommands), [
    'https://example.test/first', 'http://example.test/draft',
  ]);

  const dismiss = await page.waitForSelector(inMessenger('.dismiss-link-preview'));
  assert.equal(await dismiss.evaluate((el) => el.getAttribute('aria-label')), 'Linkvorschau ausblenden');
  await dismiss.focus();
  await page.keyboard.press('Enter');
  assert.deepEqual(await page.$eval(input, (el) => [el.value, el.getRootNode().activeElement === el]), [draft, true]);
  await page.locator(input).fill(`${draft} ergänzt`);
  await new Promise((resolve) => setTimeout(resolve, 750));
  assert.equal(await page.$(preview), null);

  await page.$eval(input, (el) => el.select());
  await page.keyboard.press('Backspace');
  await page.locator(input).fill('https://example.test/first');
  await page.waitForSelector(preview, { visible: true });
  assert.equal(await page.evaluate(() => window.uiMock.linkPreviewCommands.length), 2);
});

test('Messenger-Linkvorschau begrenzt offene Anfragen auf drei', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'link-preview-queue');
  await page.waitForFunction(() => window.uiMock.linkPreviewCommands.length >= 3);
  assert.equal(await page.evaluate(() => window.uiMock.linkPreviewCommands.length), 3);
  await page.evaluate(() => window.uiMock.releaseLinkPreviews());
  await page.waitForFunction(() => window.uiMock.linkPreviewCommands.length === 5);
  await page.evaluate(() => window.uiMock.releaseLinkPreviews());
  await page.waitForSelector(inMessenger('[data-id="queued-4"] .link-preview'), { visible: true });
  assert.equal(await page.$$eval(inMessenger('.msg .link-preview'), (links) => links.length), 5);
});

for (const [source, target, mode, size] of [
  ['telegram', 'telegram', 'native', 'desktop'],
  ['telegram', 'signal', 'copy', 'mobile'],
  ['signal', 'signal', 'copy', 'desktop'],
]) {
  test(`Messenger-Weiterleitung / ${source} an ${target} / ${size}`, async (t) => {
    const page = await openMessengerChat(t, source, size === 'mobile' ? 'dark' : 'light',
      viewports[size], 'forwards');
    const row = await page.waitForSelector(inMessenger('.msg[data-id="incoming-forward"]'), { visible: true });
    const body = await row.$('.msg-text');
    if (source === 'telegram') {
      assert.equal(await row.$eval('.forwarded', (el) => el.textContent), 'Weitergeleitet');
    } else {
      assert.equal(await row.$('.forwarded'), null);
    }

    if (size === 'mobile') {
      const { x, y } = await body.clickablePoint();
      await page.touchscreen.touchStart(x, y);
      await page.waitForSelector(inMessenger('.msg.pressing'), { visible: true });
      await page.touchscreen.touchEnd();
    } else if (mode === 'native') {
      await row.focus();
      await page.keyboard.down('Shift');
      await page.keyboard.press('F10');
      await page.keyboard.up('Shift');
    } else {
      await body.click({ button: 'right' });
    }
    const action = await page.waitForSelector(inMessenger('.msg-menu [data-act="forward"]'), { visible: true });
    assert.ok(await action.evaluate((el) => el.offsetHeight >= 44 && el.offsetWidth >= 44));
    if (size === 'mobile') await action.tap();
    else if (mode === 'native') {
      await page.keyboard.press('ArrowDown');
      await page.keyboard.press('ArrowDown');
      await page.keyboard.press('Enter');
    } else await action.click();

    const dialog = await page.waitForSelector(inMessenger('.ca-choice-dialog'), { visible: true });
    const search = await dialog.$('input[type="search"]');
    assert.ok(await search.evaluate((el) => el.getRootNode().activeElement === el));
    const confirm = await dialog.$('[data-act="ok"]');
    assert.ok(await confirm.evaluate((el) => el.disabled));
    assert.equal(await dialog.$$eval('.ca-choice-list button', (buttons) => buttons.length), 5);
    await search.type(mode === 'native' ? 'Ausflug telegram' : 'signal');
    const choices = await dialog.$$('.ca-choice-list button:not([hidden])');
    assert.equal(choices.length, 1);
    const [choice] = choices;
    assert.ok(await choice.evaluate((el) => el.offsetHeight >= 44));
    assert.equal(await choice.$eval('small', (el) => el.textContent), mode === 'native'
      ? 'Wird nativ weitergeleitet.' : 'Wird als neue Nachricht gesendet.');
    if (size === 'mobile') await choice.tap();
    else {
      await page.keyboard.press('Tab');
      await page.keyboard.press('Enter');
    }
    assert.ok(await choice.evaluate((el) => el.getAttribute('aria-pressed') === 'true'));
    assert.deepEqual(await page.evaluate(() => window.uiMock.forwardCommands), []);
    if (size === 'mobile') await confirm.tap();
    else {
      await page.keyboard.press('Tab');
      await page.keyboard.press('Tab');
      await page.keyboard.press('Enter');
    }
    await page.waitForSelector(inMessenger('.ca-choice-dialog'), { hidden: true });
    assert.deepEqual(await page.evaluate(() => window.uiMock.forwardCommands), [{
      type: 'chatassistant/messenger/forward', module: source, chat_id: 'demo-chat',
      message_id: 'incoming-forward', target_module: target,
      target_chat_id: mode === 'native' ? 'destination' : 'demo-chat', mode,
    }]);
    assert.ok(await row.evaluate((el) => el.getRootNode().activeElement === el));
  });
}

async function openMockCall(t, {
  variant = 'direkt', mode = 'video', environment = 'desktop', captions = false, transcription,
} = {}) {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', variant === 'kids' ? viewports.mobile : viewports.desktop);
  if (captions) await enableMockCaptions(page);
  if (transcription) await page.$eval(card, (el, value) => {
    el.setConfig({ ...el._config, transcription: value });
  }, transcription);
  await page.$eval(card, async (el, { variant, mode, environment }) => {
    const engine = el._rt.engine;
    const rtc = engine._webrtc;
    rtc.setIceServers([]);
    const mock = window.screenShareMock = {
      displays: [], replacements: [], captures: [], remote: new Map(), rtc,
    };
    const audio = new AudioContext();
    function videoTrack(color) {
      const canvas = document.createElement('canvas');
      canvas.width = 320;
      canvas.height = 180;
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      return canvas.captureStream(10).getVideoTracks()[0];
    }
    navigator.mediaDevices.getUserMedia = async ({ audio: sound, video }) => new MediaStream([
      ...(sound ? audio.createMediaStreamDestination().stream.getAudioTracks() : []),
      ...(video ? [videoTrack('blue')] : []),
    ]);
    navigator.mediaDevices.getDisplayMedia = environment === 'ohne API' ? undefined : async (options) => {
      mock.captures.push(options);
      if (mock.waitForPicker) await new Promise((resolve) => { mock.finishPicker = resolve; });
      const track = videoTrack('red');
      mock.displays.push(track);
      return new MediaStream([track]);
    };
    if (environment === 'HTTP') Object.defineProperty(window, 'isSecureContext', { value: false });
    if (environment === 'Android' || environment === 'iPhone') {
      Object.defineProperty(navigator, 'userAgent', { value: environment });
    }
    if (environment === 'iPad desktop') {
      Object.defineProperty(navigator, 'userAgent', { value: 'Macintosh' });
      Object.defineProperty(navigator, 'maxTouchPoints', { value: 5 });
    }
    const replaceTrack = RTCRtpSender.prototype.replaceTrack;
    RTCRtpSender.prototype.replaceTrack = function(track) {
      mock.replacements.push({ sender: this, track });
      if (mock.rejectSender === this && mock.displays.includes(track)) {
        return Promise.reject(new DOMException('Mock codec limit', 'InvalidModificationError'));
      }
      return replaceTrack.call(this, track);
    };

    const candidates = new Map();
    rtc._onIceCandidate = (id, candidate) => {
      const remote = mock.remote.get(id);
      if (remote?.pc.remoteDescription) remote.pc.addIceCandidate(candidate);
      else candidates.set(id, [...(candidates.get(id) || []), candidate]);
    };
    async function openRemote(id, callMode) {
      const pc = new RTCPeerConnection({ iceServers: [] });
      const remote = { pc, messages: [] };
      mock.remote.set(id, remote);
      pc.ondatachannel = ({ channel }) => {
        remote.channel = channel;
        channel.onmessage = ({ data }) => remote.messages.push(data);
      };
      pc.onicecandidate = ({ candidate }) => {
        if (candidate) rtc.addIceCandidate(id, candidate.toJSON());
      };
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: callMode === 'video' });
      for (const track of stream.getTracks()) pc.addTrack(track, stream);
      return remote;
    }
    async function setRemoteDescription(id, desc) {
      const { pc } = mock.remote.get(id);
      await pc.setRemoteDescription(desc);
      const pending = candidates.get(id) || [];
      candidates.delete(id);
      for (const candidate of pending) await pc.addIceCandidate(candidate);
    }
    async function answer(peerId, callMode, offer) {
      const id = engine._isConference ? peerId : 'p2p_default';
      const { pc } = await openRemote(id, callMode);
      await setRemoteDescription(id, offer);
      if (variant === 'recvonly') pc.getTransceivers()[0].direction = 'sendonly';
      await pc.setLocalDescription(await pc.createAnswer());
      const event = {
        event_type: 'call_answered', callee_id: peerId, accepted_mode: callMode,
        sdp: pc.localDescription.toJSON(),
      };
      if (variant === 'Raum') engine._onRoomSignalingEvent(event);
      else engine._onSignalingEvent(event);
    }
    engine._signaling.sendOffer = answer;
    if (variant === 'eingehend') {
      const id = 'p2p_default';
      const remote = await openRemote(id, 'video');
      remote.channel = remote.pc.createDataChannel('chatassistant-screen-share');
      await remote.pc.setLocalDescription(await remote.pc.createOffer());
      engine._signaling.sendAnswer = (_peerId, _mode, sdp) => setRemoteDescription(id, sdp);
      engine._onSignalingEvent({
        event_type: 'incoming_call', caller_id: 'ui_demo_workshop', caller_name: 'Demo-Werkstatt',
        call_mode: 'video', sdp: remote.pc.localDescription.toJSON(),
      });
      await el._acceptCall(false);
    } else if (variant === 'Raum') {
      engine._roomClient = {
        sendSignal(type, payload) {
          if (type === 'OFFER') answer('room_partner', payload.call_mode, payload.sdp);
        },
        disconnect() {},
      };
      await el._startCall('room_partner', 'Raumpartner', mode);
    } else if (variant === 'Hauskonferenz' || variant === 'Freunde-Gast') {
      const peer = { peer_id: variant === 'Hauskonferenz' ? 'ui_demo_workshop' : 'guest_demo', peer_name: 'Demo-Station' };
      engine._signaling.joinConference = async () => ({ peers: [peer] });
      const callWS = engine._hass.callWS;
      engine._hass.callWS = (message) => message.type === 'chatassistant/conference/join_friend'
        ? Promise.resolve({ peers: [peer] }) : callWS(message);
      mock.addGuest = () => engine._initiateConferenceMeshPeer('guest_late_demo', 'Demo-Gast');
      await el._startConference('hauskonferenz', variant === 'Freunde-Gast'
        ? { friend_id: 'friend_demo', name: 'Demo-Gastgeber' } : null);
    } else if (variant === 'kids') {
      el.setConfig({ ...el._config, layout: 'kids', door_entity: 'switch.demo',
        contacts: [{ station: 'ui_demo_workshop', name: 'Demo' }] });
      el._canFlipCamera = () => true;
    } else {
      await el._startCall('ui_demo_workshop', 'Demo-Werkstatt', mode);
    }
  }, { variant, mode, environment });
  if (variant === 'kids') {
    await page.waitForFunction(host => performance.now() - document.querySelector(host)._kidsSince > 600, {}, card);
    await page.focus(inCard('[data-kids="0"]'));
    await page.keyboard.press('Enter');
  }
  await page.waitForSelector(inCard('#btnHangup'), { visible: true });
  await page.waitForFunction(() => {
    const { rtc, remote } = window.screenShareMock;
    return remote.size > 0 && [...rtc._peers.values()].every(({ pc }) => pc.connectionState === 'connected');
  });
  return page;
}

async function mockKidsPhone(page) {
  await page.$eval(card, (el) => {
    window.dialed = [];
    const phone = el._phone;
    phone._ua = {
      call() {
        window.dialed.push(phone._dialing);
        const listeners = {};
        window.phoneEvent = (name, cause) => listeners[name]({ cause });
        phone._newSession({ originator: 'local', session: {
          on: (name, fn) => { listeners[name] = fn; },
          terminate: () => window.phoneEvent('ended', 'Terminated'),
          mute() {},
        } });
      },
    };
    phone.config = { enabled: true, connected: true, registered: true, fritz_reachable: true };
    phone.registered = true;
    phone._notifyState();
  });
  await page.waitForSelector(inCard('[data-kids="3"]:not(.away)'), { visible: true });
}

async function openKids(t, options = '') {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  page.setDefaultTimeout(6000);
  await page.goto(`${origin}/?kids${options}`);
  await page.waitForFunction(() => window.uiMock?.connected);
  return page;
}

test('Kindertelefon beendet Gegensprechen beim Layoutwechsel', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.desktop, 'kameras');
  await page.waitForSelector(inCard('[id="cam:demo_front"]'), { visible: true });
  await page.click(inCard('[id="cam:demo_front"]'));
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      const stream = new AudioContext().createMediaStreamDestination().stream;
      window.uiMic = stream.getAudioTracks()[0];
      return stream;
    };
  });
  await page.click(inCard('#cameraTalk'));
  await page.waitForFunction(() => window.uiRelay?.size === 4096);
  assert.deepEqual(await page.$eval(card, el => {
    el.setConfig({ ...el._config, layout: 'kids' });
    return [window.uiMic.readyState, el._cameraView, !!el.shadowRoot.querySelector('.ca-kids')];
  }), ['ended', null, true]);
});

test('Kindertelefon verbirgt Klingelfenster und private Direktnachrichten', async (t) => {
  const page = await openKids(t, '=empty&doorbell&xplora_viewer&areas=cameras,chat,calls');
  await page.waitForSelector(inCard('.ca-kids-empty'));
  await page.evaluate(() => {
    window.uiMock.ringDoorbell();
    window.uiMock.receiveChat('Private demo', 'kids-private');
  });
  await page.waitForFunction(() => window.__caRuntime.engine._chatUnread > 0);
  assert.equal(await page.$(inDock('#doorbellOpen')), null);
  assert.doesNotMatch(await page.$eval(card, el => el.shadowRoot.textContent), /Private demo/);
  // The same account can still receive both in the regular layout.
  await page.$eval(card, el => el.setConfig({ ...el._config, layout: 'detail' }));
  await page.evaluate(() => {
    window.uiMock.ringDoorbell();
    window.uiMock.receiveChat('Regular demo', 'kids-regular');
  });
  await page.waitForSelector(inDock('#doorbellOpen'), { visible: true });
  await page.waitForFunction(host => document.querySelector(host).shadowRoot
    .querySelector('.ca-toasts')?.textContent.includes('Regular demo'), {}, card);
  await page.$eval(card, el => el.setConfig({ ...el._config, layout: 'kids' }));
  assert.equal(await page.$(inDock('#doorbellOpen')), null);
  assert.doesNotMatch(await page.$eval(card, el => el.shadowRoot.textContent), /Regular demo/);
});

test('Kindertelefon lehnt Mitschrift ab und behält die Einschränkungen im Dock', async (t) => {
  const page = await openMockCall(t, { variant: 'kids', captions: true });
  assert.deepEqual(await page.$eval(card, el => {
    const { engine } = el._rt;
    engine._requestCaptions(0);
    engine._onTranscriptConsent({ action: 'request' });
    engine._onTranscriptConsent({ action: 'accept' });
    return [engine._txAvailable(), !!engine._captionsTimer, engine._txState,
      !!el.shadowRoot.querySelector('#txConsent, #btnTxLog, #btnTranscribe'), window.requests];
  }), [false, false, 'off', false, [['decline', false]]]);
  await page.$eval(card, el => el.remove());
  await page.waitForSelector(inDock('#dockExpand'), { visible: true });
  assert.equal(await page.$(inDock('#dockScreenShare')), null);
  await page.click(inDock('#dockExpand'));
  const expanded = inDock('#dockExpandedSlot chatassistant-card');
  await page.waitForSelector(`${expanded} >>> #btnHangup`, { visible: true });
  assert.deepEqual(await page.$eval(expanded, el => {
    el._rt.engine._onTranscriptConsent({ action: 'request' });
    return [el._layout, el._txState, [...el.shadowRoot.querySelectorAll(
      '#btnMore, #btnDoorUnlock, #btnScreenShare, #btnTxLog, #btnTxYes'
    )].some(button => button.offsetWidth > 0)];
  }), ['kids', 'off', false]);
});

test('Kindertelefon beendet eine laufende Mitschrift beim Wechsel', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await page.$eval(card, el => el._rt.engine._requestCaptions(0));
  await page.waitForFunction(() => window.requests.length);
  await page.$eval(card, el => el._rt.engine._onTranscriptConsent({ action: 'accept' }));
  await page.waitForSelector(inCard('#btnTxLog'), { visible: true });
  await page.click(inCard('#btnTxLog'));
  await page.waitForSelector(inCard('.ca-tx-dialog'), { visible: true });
  assert.deepEqual(await page.$eval(card, el => {
    el.setConfig({ ...el._config, layout: 'kids' });
    return [el._txState, el._transcription._running, !!el.shadowRoot.querySelector('.ca-tx-dialog, #btnTxLog'),
      window.requests.map(([action]) => action)];
  }), ['off', false, false, ['request', 'stop']]);
});

test('Kindertelefon ignoriert die verspätete Ablehnung auf der Engine', async (t) => {
  const page = await openKids(t);
  await page.waitForSelector(inCard('[data-kids="1"]:not(.away)'));
  assert.deepEqual(await page.$eval(card, async el => {
    const { engine } = el._rt;
    engine._initCallModules();
    el._webrtc.initialize = async () => {};
    el._webrtc.createOffer = async () => ({ type: 'offer', sdp: '' });
    engine._signaling.sendOffer = async () => {};
    await el._kidsCall(0);
    const first = el._call.peerId;
    el.shadowRoot.querySelector('#btnCancelCall').click();
    await el._kidsCall(1);
    window.uiMock.emit({ event_type: 'call_rejected', callee_id: first, reason: 'declined' });
    return [el._call?.peerId, !!el._unanswered];
  }), ['remote_f_demo', false]);
});

test('Kindertelefon aktualisiert Personenbilder und verwirft alte Abwesenheitsmeldungen', async (t) => {
  const page = await openKids(t);
  await page.waitForSelector(inCard('[data-kids="2"]'));
  assert.deepEqual(await page.$eval(card, el => {
    const update = picture => {
      const attributes = picture ? { entity_picture: picture } : {};
      el.hass = { ...el._hass, states: { ...el._hass.states, 'person.unknown': { attributes } } };
      return el.shadowRoot.querySelector('[data-kids="2"] img')?.getAttribute('src') || '';
    };
    const pics = [update('/assets/camera-poster.png'), update('/assets/camera-poster.png?v=2'), update('')];
    el._noteUnanswered('ui_demo_studio');
    const config = el._config;
    el.setConfig({ ...config, layout: 'detail' });
    el.setConfig(config);
    return [...pics, !!el.shadowRoot.querySelector('.ca-kids-grid'), el._unanswered];
  }), ['/assets/camera-poster.png', '/assets/camera-poster.png?v=2', '', true, null]);
});

test('Kindertelefon prüft die gewählte Amtsleitung und meldet Mikrofonfehler lokal', async (t) => {
  const page = await openKids(t, '=phone');
  await mockKidsPhone(page);
  assert.deepEqual(await page.$eval(card, async el => {
    const phone = el._phone;
    phone.config.fritz_reachable = false;
    phone._notifyState();
    const offline = !!el.shadowRoot.querySelector('[data-kids="3"].away');
    await el._kidsCall(3);
    el._noteUnanswered(null);
    phone.config.lines = [{ id: 'line1', registered: false }, { id: 'line2', registered: true }];
    el._phoneLine = 'line1';
    const first = el._kidsPeople()[3].ready;
    Object.assign(phone.config.lines[0], { registered: true, error: 'fritz_unreachable' });
    const unreachable = el._kidsPeople()[3].ready;
    el._phoneLine = 'line2';
    const second = el._kidsPeople()[3].ready;
    await el._kidsCall(3);
    window.phoneEvent('failed', 'User Denied Media Access');
    return [offline, first, unreachable, second, window.dialed.length, el._unanswered];
  }), [true, false, false, true, 1, null]);
  assert.match(await page.$eval(inCard('.ca-toasts'), node => node.textContent), /Mikrofon/);
});

test('Kindertelefon hält die Station während eines Festnetzanrufs besetzt', async (t) => {
  const page = await openKids(t, '=phone');
  await mockKidsPhone(page);
  assert.deepEqual(await page.$eval(card, async el => {
    await el._kidsCall(3);
    const rejected = [];
    el._signaling.sendReject = async (...args) => { rejected.push(args); };
    window.uiMock.ring({ caller_id: 'ui_other' });
    return [el._call, el._phone.call.state, rejected];
  }), [null, 'calling', [['ui_other', 'busy']]]);
});

for (const during of ['Stationsanruf', 'Entfernen der Karte']) {
  test(`Kindertelefon bricht ausstehende Festnetzwahl ab bei ${during}`, async (t) => {
    const page = await openKids(t, '=phone');
    await mockKidsPhone(page);
    assert.deepEqual(await page.$eval(card, async (el, incoming) => {
      const original = el._hass.callWS.bind(el._hass);
      let resume;
      el._hass.callWS = msg => msg.type === 'chatassistant/phone/dialing'
        ? new Promise(resolve => { resume = resolve; }) : original(msg);
      const pending = el._kidsCall(3);
      if (incoming) window.uiMock.ring();
      else el.remove();
      resume({});
      await pending;
      return [window.dialed.length, el._call?.state || null];
    }, during === 'Stationsanruf'), [0, during === 'Stationsanruf' ? 'ringing' : null]);
  });
}

for (const [size, viewport, theme] of [
  ['tablet', { width: 1024, height: 768, deviceScaleFactor: 1, isMobile: true, hasTouch: true }, 'light'],
  ['mobile', viewports.mobile, 'dark'],
]) {
  test(`Kindertelefon zeigt nur freigegebene Personen und ruft mit einem Tipp an (${size}, ${theme})`, async (t) => {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    await page.setViewport(viewport);
    const errors = [];
    page.on('pageerror', (err) => errors.push(err.message));
    const open = async (query) => {
      await page.goto(`${origin}/?theme=${theme}&kids${query}`);
      await page.waitForFunction(() => window.uiMock?.connected);
    };
    const shot = async (name) => process.env.CA_UI_SHOTS
      && page.screenshot({ path: join(process.env.CA_UI_SHOTS, `kids-${name}-${size}.png`) });
    // Taps right after a change of the page are ignored.
    const settle = () => new Promise((resolve) => { setTimeout(resolve, 700); });
    await open('');
    await page.waitForSelector(inCard('.ca-kids-person'), { visible: true });
    assert.deepEqual(await page.$$eval(inCard('.ca-kids-name'), (items) => items.map((el) => el.textContent)), ['Mama', 'Papa', 'Oma']);
    assert.equal(await page.$(inCard('.ca-tabs')), null);
    assert.equal(await page.$eval(inCard('.header'), (el) => getComputedStyle(el).display), 'none');
    assert.equal(await page.$eval(inCard('.ca-kids'), (el) => el.scrollWidth <= el.clientWidth), true);
    assert.ok(await page.$$eval(inCard('.ca-kids-person'), (items) => items.every((el) => el.offsetWidth >= 140 && el.offsetHeight >= 140)));
    assert.equal(await page.$$eval(inCard('.ca-kids-face img'), (items) => items.length), 1);
    await shot('people');

    // Somebody who is away: a friendly page, no call.
    await settle();
    await page.tap(inCard('[data-kids="2"]'));
    await page.waitForSelector(inCard('.ca-kids-away'), { visible: true });
    assert.match(await page.$eval(inCard('.ca-kids-away'), (el) => el.textContent), /Oma ist gerade nicht da/);
    assert.equal(await page.$eval(card, (el) => el._call), null);
    await shot('away');
    await settle();
    // The second tap on "back" lands on a photo and must not call.
    await page.$eval(card, (el) => {
      el.shadowRoot.querySelector('[data-kids-back]').click();
      el.shadowRoot.querySelector('[data-kids="1"]').click();
    });
    assert.equal(await page.$eval(card, (el) => el._call), null);

    // One tap calls; when nobody answers the same page appears.
    await page.waitForSelector(inCard('[data-kids="1"]'), { visible: true });
    await page.$eval(card, (el) => {
      window.offers = [];
      el._rt.engine._initCallModules();
      el._webrtc.initialize = async () => {};
      el._webrtc.createOffer = async () => ({ type: 'offer', sdp: '' });
      el._rt.engine._signaling.sendOffer = async (...args) => { window.offers.push(args.slice(0, 2)); };
    });
    await settle();
    await page.tap(inCard('[data-kids="1"]'));
    await page.waitForFunction(() => window.offers.length === 1);
    assert.deepEqual(await page.evaluate(() => window.offers), [['remote_f_demo', 'audio']]);
    await page.waitForSelector(inCard('#btnCancelCall'), { visible: true });
    await page.evaluate(() => window.uiMock.emit({ event_type: 'call_rejected', callee_id: 'remote_f_demo', reason: 'no_answer' }));
    await page.waitForSelector(inCard('.ca-kids-away'), { visible: true });
    assert.match(await page.$eval(inCard('.ca-kids-away'), (el) => el.textContent), /Papa ist gerade nicht da/);
    assert.equal(await page.$eval(card, (el) => el._unanswered.reason), 'no_answer');

    // A landline number dials once and shows the same page when nobody answers.
    await open('=phone');
    await page.waitForSelector(inCard('[data-kids="3"]'), { visible: true });
    assert.ok(await page.$(inCard('[data-kids="3"].away')));
    await mockKidsPhone(page);
    await settle();
    await page.$eval(inCard('[data-kids="3"]'), (el) => { el.click(); el.click(); });
    await page.waitForSelector(inCard('#phHangup'), { visible: true });
    await page.evaluate(() => window.phoneEvent('failed', 'No Answer'));
    await page.waitForSelector(inCard('.ca-kids-away'), { visible: true });
    assert.match(await page.$eval(inCard('.ca-kids-away'), (el) => el.textContent), /Opa ist gerade nicht da/);
    assert.deepEqual(await page.evaluate(() => window.dialed), ['+12025550101']);

    await settle();
    await page.tap(inCard('[data-kids-back]'));
    await settle();
    await page.tap(inCard('[data-kids="3"]'));
    await page.waitForSelector(inCard('#phHangup'), { visible: true });
    await page.evaluate(() => window.phoneEvent('accepted'));
    assert.deepEqual(await page.$$eval(inCard('.ph-actions button'), (buttons) => buttons.map(b => b.id)), ['phMute', 'phHangup']);
    assert.ok(await page.$eval(inCard('.ca-kids'), (el) => el.inert));
    await page.tap(inCard('#phMute'));
    assert.equal(await page.$eval(inCard('#phMute'), (el) => el.getAttribute('aria-pressed')), 'true');
    assert.equal(await page.$eval(inCard('.ph-name'), el => el.textContent), 'Opa');
    await shot('phone');
    await settle();
    await page.$eval(card, (el) => {
      el.shadowRoot.querySelector('#phHangup').click();
      el.shadowRoot.querySelector('[data-kids="3"]').click();
    });
    await settle();
    assert.deepEqual(await page.evaluate(() => window.dialed), ['+12025550101', '+12025550101']);
    assert.equal(await page.$eval(inCard('.ca-kids'), (el) => el.inert), false);

    // Without contacts an admin gets a template with the known stations.
    await open('=empty');
    await page.waitForSelector(inCard('.ca-kids-empty pre'), { visible: true });
    assert.match(await page.$eval(inCard('.ca-kids-empty pre'), (el) => el.textContent), /contacts:\n {2}- station: "ui_demo_workshop"\n {4}name: "Demo-Werkstatt"/);
    await shot('template');
    await page.evaluate(() => {
      Object.defineProperty(navigator, 'clipboard', { value: { writeText: async value => { window.copied = value; } } });
    });
    await settle();
    await page.tap(inCard('[data-kids-copy]'));
    assert.equal(await page.evaluate(() => window.copied), await page.$eval(inCard('.ca-kids-empty pre'), el => el.textContent));
    await open('=empty&xplora_viewer&en');
    await page.waitForSelector(inCard('.ca-kids-empty'), { visible: true });
    assert.match(await page.$eval(inCard('.ca-kids-empty'), (el) => el.textContent), /Ask a grown-up/);
    assert.equal(await page.$(inCard('pre')), null);
    assert.deepEqual(errors, []);
  });
}

test('Kindertelefon zeigt große Videotasten und lässt eingehende Anrufe zu', async (t) => {
  const page = await openMockCall(t, { variant: 'kids', captions: true });
  const controls = await page.$$eval(inCard('.stage button'), buttons => buttons
    .filter(button => button.offsetWidth)
    .map(button => [button.id, button.offsetWidth, button.offsetHeight]));
  assert.deepEqual(controls.map(([id]) => id), ['btnMute', 'btnCamera', 'btnFlipCamera', 'btnHangup']);
  assert.ok(controls.every(([, w, h]) => w >= 56 && h >= 56), JSON.stringify(controls));
  assert.ok(await page.$eval(inCard('.action-bar'), bar => bar.scrollWidth <= bar.clientWidth));
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: join(process.env.CA_UI_SHOTS, 'kids-video.png') });
  await page.tap(inCard('#btnHangup'));
  await page.waitForSelector(inCard('.ca-kids-grid'), { visible: true });
  await page.evaluate(() => window.uiMock.ring({ caller_id: 'ui_other', source: 'doorbell' }));
  await page.waitForSelector(inCard('#btnAcceptAudio'), { visible: true });
  assert.equal(await page.$(inCard('[data-reply]')), null);
  await page.tap(inCard('#btnReject'));
  await page.waitForSelector(inCard('.ca-kids-grid'), { visible: true });
  assert.equal(await page.$(inCard('.ca-kids-away')), null);
});

test('Kindertelefon prüft Rechte und Erreichbarkeit und zeigt nach zehn Sekunden wieder die Kontakte', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.goto(`${origin}/?kids&xplora_viewer&areas=chat&en`);
  await page.waitForSelector(inCard('[data-kids="0"].away'));
  assert.equal(await page.$(inCard('.ca-kids-person:not(.away)')), null);
  await page.evaluate(() => window.uiMock.setAreas(['calls']));
  await page.waitForSelector(inCard('[data-kids="0"]:not(.away)'));
  const ready = await page.$eval(card, el => {
    const station = el._stations.find(s => s.station_id === 'ui_demo_workshop');
    const original = { ...station };
    const results = [{ dnd: true }, { status: 'ringing' }, { accepts_calls: false },
      { presence: 'invisible' }, { online: false }, { status: 'offline' }].map(change => {
      Object.assign(station, original, { accepts_calls: true, dnd: false }, change);
      return el._kidsPeople()[0].ready;
    });
    Object.assign(station, original);
    el._rt.engine._initCallModules();
    el._webrtc.initialize = async () => {};
    el._webrtc.createOffer = async () => ({ type: 'offer', sdp: '' });
    el._signaling.sendOffer = async () => { throw new Error('offline'); };
    return results;
  });
  assert.deepEqual(ready, [false, false, false, false, false, false]);
  await page.waitForFunction(host => performance.now() - document.querySelector(host)._kidsSince > 600, {}, card);
  await page.click(inCard('[data-kids="0"]'));
  await page.waitForSelector(inCard('.ca-kids-away'));
  assert.match(await page.$eval(inCard('.ca-kids-away'), el => el.textContent), /Mama is not there right now/);
  const started = await page.$eval(card, el => el._unanswered.at);
  await page.waitForSelector(inCard('.ca-kids-grid'), { visible: true, timeout: 12500 });
  assert.ok(await page.evaluate(at => Date.now() - at >= 9900, started));
});

const shareButton = inCard('#btnScreenShare');
const startSharing = (page) => page.waitForSelector(`${shareButton}[aria-label="Bildschirm teilen"]`, { visible: true });
const sharing = (page) => page.waitForSelector(`${shareButton}[aria-label="Bildschirmfreigabe beenden"]`, { visible: true });

test('Bildschirmfreigabe ersetzt Video, erhält Kamera-Stumm und stoppt alle Tracks', async (t) => {
  const page = await openMockCall(t);
  const button = await startSharing(page);
  assert.ok(await button.evaluate((el) => el.offsetHeight >= 44 && el.offsetWidth >= 44));
  await page.click(inCard('#btnCamera'));
  await button.focus();
  await page.keyboard.press('Enter');
  await sharing(page);
  await page.waitForFunction(() => window.screenShareMock.remote.get('p2p_default').messages.includes('screen'));
  assert.deepEqual(await page.$eval(card, (el) => {
    const { rtc, displays, replacements, captures } = window.screenShareMock;
    return {
      cameraMuted: !rtc._localStream.getVideoTracks()[0].enabled,
      screenEnabled: displays[0].enabled,
      replaced: replacements[0].track === displays[0],
      preview: el.shadowRoot.getElementById('localVideo').srcObject === rtc.screenStream,
      captureAudio: captures[0].audio,
    };
  }), { cameraMuted: true, screenEnabled: true, replaced: true, preview: true, captureAudio: false });
  await page.evaluate(() => {
    const [track] = window.screenShareMock.displays;
    track.stop();
    track.dispatchEvent(new Event('ended'));
  });
  await startSharing(page);
  await page.waitForFunction(() => {
    const { rtc, replacements, remote } = window.screenShareMock;
    const camera = rtc._localStream.getVideoTracks()[0];
    return replacements.at(-1).sender.track === camera && !camera.enabled
      && remote.get('p2p_default').messages.at(-1) === 'camera';
  });

  await page.click(shareButton);
  await sharing(page);
  await page.evaluate(() => {
    const mock = window.screenShareMock;
    mock.callTracks = [...mock.rtc._localStream.getTracks(), ...mock.rtc.screenStream.getTracks()];
  });
  await page.$eval(card, (el) => el.remove());
  const dockStop = await page.waitForSelector(inDock('#dockScreenShare[aria-label="Bildschirmfreigabe beenden"]'), { visible: true });
  assert.ok(await dockStop.evaluate((el) => el.offsetHeight >= 44 && el.offsetWidth >= 44));
  await page.click(inDock('#dockHangup'));
  await page.waitForFunction(() => window.screenShareMock.callTracks.every((track) => track.readyState === 'ended'));
});

for (const environment of ['ohne API', 'HTTP', 'Android', 'iPhone', 'iPad desktop']) {
  test(`Bildschirmfreigabe erklärt die Einschränkung / ${environment}`, async (t) => {
    const page = await openMockCall(t, { environment });
    const button = await page.waitForSelector(`${shareButton}[aria-disabled="true"]`, { visible: true });
    const title = await button.evaluate((el) => el.title);
    assert.match(title, environment === 'HTTP' ? /sichere Verbindung/ : /Gerät/);
    assert.ok(await button.evaluate((el) => !el.disabled && Number(getComputedStyle(el).opacity) < 1));
    await button.click();
    const dialog = await page.waitForSelector(inCard('.ca-dialog'), { visible: true });
    assert.equal(await dialog.$eval('h3', (el) => el.textContent), title);
    assert.match(await dialog.$eval('p', (el) => el.textContent),
      environment === 'HTTP' ? /HTTPS.*Nabu Casa/ : /Chrome.*Safari.*Zuschauen/);
    const link = await dialog.$('a');
    assert.equal(await link.evaluate((el) => el.textContent), 'Mehr dazu');
    assert.match(await link.evaluate((el) => el.href), /wiki\/Einstellungen#3-bildschirmfreigabe-screen_share$/);
    assert.deepEqual(await page.evaluate(() => window.screenShareMock.captures), []);
  });
}

test('Bildschirmfreigabe zeigt den Hinweis auch im Dock', async (t) => {
  const page = await openMockCall(t, { environment: 'Android' });
  await page.$eval(card, (el) => el.remove());
  const button = await page.waitForSelector(inDock('#dockScreenShare[aria-disabled="true"]'), { visible: true });
  await button.click();
  const dialog = await page.waitForSelector(inDock('.ca-dialog'), { visible: true });
  assert.match(await dialog.$eval('p', (el) => el.textContent), /Zuschauen/);
  assert.deepEqual(await page.evaluate(() => window.screenShareMock.captures), []);
});

test('Bildschirmfreigabe bleibt im Audioanruf verborgen', async (t) => {
  const page = await openMockCall(t, { mode: 'audio' });
  assert.equal(await page.$(`${shareButton}:not([hidden])`), null);
});

test('Bildschirmfreigabe unterscheidet fehlende Rechte und abgeschaltete Freigabe', async (t) => {
  const page = await openMockCall(t);
  await startSharing(page);
  const update = (enabled) => page.$eval(card, (el, enabled) => {
    el._rt.engine._applyScreenSettings({ enabled, local: false, external: false, audio: false });
  }, enabled);
  await update(true);
  const button = await page.waitForSelector(`${shareButton}[aria-disabled="true"]`, { visible: true });
  await button.focus();
  await page.keyboard.press('Enter');
  const dialog = await page.waitForSelector(inCard('.ca-dialog'), { visible: true });
  assert.match(await dialog.$eval('p', (el) => el.textContent), /Optionen → Bildschirmfreigabe/);
  await page.keyboard.press('Escape');
  assert.deepEqual(await page.evaluate(() => window.screenShareMock.captures), []);
  await update(false);
  await page.waitForSelector(shareButton, { hidden: true });
});

test('Hauskonferenz aktualisiert Zahl und Stationsbezeichnung beim Verlassen und Beitreten', async (t) => {
  const page = await openMockCall(t, { variant: 'Hauskonferenz' });
  const count = await page.waitForSelector(inCard('.e2ee-tag #confCount'), { visible: true });
  assert.equal(await count.evaluate(el => el.textContent), '(2 Stationen)');
  await page.$eval(card, el => el._rt.engine._onSignalingEvent({
    event_type: 'conference_peer_left', peer_id: 'ui_demo_workshop',
  }));
  assert.equal(await count.evaluate(el => el.textContent), '(1 Station)');
  await page.evaluate(() => window.screenShareMock.addGuest());
  await page.waitForFunction(el => el.textContent === '(2 Stationen)', {}, count);
});

for (const variant of ['Hauskonferenz', 'Raum', 'Freunde-Gast']) {
  test(`Bildschirmfreigabe und Rückwechsel / ${variant}`, async (t) => {
    const page = await openMockCall(t, { variant });
    await startSharing(page);
    await page.click(shareButton);
    await sharing(page);
    if (variant === 'Hauskonferenz') await page.evaluate(() => window.screenShareMock.addGuest());
    await page.waitForFunction(() => {
      const { remote } = window.screenShareMock;
      return [...remote.values()].every(({ messages }) => messages.at(-1) === 'screen');
    });
    const remoteVideo = variant === 'Raum' ? '#remoteVideo' : '.conf-tile:not(.conf-local-tile) video';
    await page.evaluate(() => window.screenShareMock.remote.values().next().value.channel.send('screen'));
    const status = await page.waitForSelector(inCard('.ca-screen-share-status:not(:empty)'), { visible: true });
    assert.match(await status.evaluate((el) => el.textContent), /teilt den Bildschirm$/);
    assert.equal(await page.$eval(inCard(remoteVideo), (el) => getComputedStyle(el).objectFit), 'contain');
    await page.evaluate(() => window.screenShareMock.remote.values().next().value.channel.send('camera'));
    await page.waitForSelector(inCard('.ca-screen-share-status:not(:empty)'), { hidden: true });
    await page.click(shareButton);
    await startSharing(page);
    await page.waitForFunction(() => {
      const { rtc, remote, displays } = window.screenShareMock;
      const camera = rtc._localStream.getVideoTracks()[0];
      return displays[0].readyState === 'ended'
        && [...rtc._peers.values()].every(({ videoSender }) => videoSender.track === camera)
        && [...remote.values()].every(({ messages }) => messages.at(-1) === 'camera');
    });
  });
}

test('Bildschirmfreigabe ist bei einem eingehenden Videoanruf auf Mobilgeräten sichtbar', async (t) => {
  const page = await openMockCall(t, { variant: 'eingehend', environment: 'Android' });
  assert.equal(await page.$(`${shareButton}:not([hidden])`), null);
  await page.waitForFunction(() => window.screenShareMock.remote.get('p2p_default').channel.readyState === 'open');
  await page.evaluate(() => window.screenShareMock.remote.get('p2p_default').channel.send('screen'));
  await page.waitForSelector(inCard('.ca-screen-share-status:not(:empty)'), { visible: true });
  assert.equal(await page.$eval(inCard('#remoteVideo'), (el) => getComputedStyle(el).objectFit), 'contain');
  assert.equal(await page.$eval(inCard('.audio-avatar'), (el) => getComputedStyle(el).display), 'none');
  assert.equal(await page.$eval(card, (el) => {
    let captured = false;
    el._chat.captureSnapshot = () => { captured = true; };
    el._captureAndSaveSnapshot(el.shadowRoot.getElementById('remoteVideo'));
    return captured;
  }), false);
});

test('Bildschirmfreigabe räumt einen verspäteten Browserdialog nach dem Auflegen auf', async (t) => {
  const page = await openMockCall(t);
  await page.evaluate(() => { window.screenShareMock.waitForPicker = true; });
  await startSharing(page);
  await page.click(shareButton);
  await page.waitForSelector(`${shareButton}:disabled`, { visible: true });
  await page.click(inCard('#btnHangup'));
  await page.evaluate(() => window.screenShareMock.finishPicker());
  await page.waitForFunction(() => window.screenShareMock.displays[0]?.readyState === 'ended');
  assert.deepEqual(await page.evaluate(() => window.screenShareMock.replacements), []);
});

test('Bildschirmfreigabe setzt bei einem Senderfehler alle Konferenz-Sender zurück', async (t) => {
  const page = await openMockCall(t, { variant: 'Hauskonferenz' });
  await page.evaluate(() => window.screenShareMock.addGuest());
  await page.waitForFunction(() => {
    const peer = window.screenShareMock.rtc._peers.get('guest_late_demo');
    return peer?.pc.connectionState === 'connected';
  });
  await page.evaluate(() => {
    const mock = window.screenShareMock;
    mock.rejectSender = mock.rtc._peers.get('guest_late_demo').videoSender;
  });
  await startSharing(page);
  await page.click(shareButton);
  await page.waitForSelector(inCard('.ca-toast'), { visible: true });
  assert.match(await page.$eval(inCard('.ca-toast'), (el) => el.textContent), /Bildschirmfreigabe fehlgeschlagen/);
  assert.ok(await page.evaluate(() => {
    const { rtc, displays, replacements } = window.screenShareMock;
    const camera = rtc._localStream.getVideoTracks()[0];
    return displays[0].readyState === 'ended' && replacements.at(-1).track === camera
      && [...rtc._peers.values()].every(({ videoSender }) => videoSender.track === camera);
  }));
});

test('Sprachqualität gilt nach dem Speichern für Messenger und Anruf-Chat', async (t) => {
  const page = await openMessengerChat(t, 'discord');
  const settings = await page.browserContext().newPage();
  await openMock(settings, 'light', viewports.mobile, '');
  await settings.click(inCard('#tabSettings'));
  await settings.click(inCard('#setTab-calls'));
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.voiceRates = [];
    window.MediaRecorder = class {
      static isTypeSupported(type) { return type.startsWith('audio/webm'); }
      constructor(stream, options) {
        window.voiceRates.push(options.audioBitsPerSecond);
      }
      start() {}
      stop() { this.onstop(); }
    };
  });

  let previous = '32000';
  for (const rate of ['24000', '64000', '128000', '32000']) {
    await settings.locator(inCard('#btnOpenAudioModal')).click();
    const select = inCard('#selVoiceQuality');
    assert.equal(await settings.$eval(select, (el) => el.value), previous);
    await settings.select(select, rate);
    if (rate === '128000') {
      assert.match(await settings.$eval(select, (el) => el.selectedOptions[0].textContent), /HD.*128 kbit\/s/);
      assert.match(await settings.$eval(inCard('#voiceQualityHint'), (el) => el.textContent), /960 kB .*HD.*15 MB/);
    }
    await settings.locator(inCard('#btnSaveAudioDsp')).click();
    previous = rate;
    await page.$eval(inCard('chatassistant-messenger'), async (messenger) => {
      await messenger._startRec();
      messenger._stopRec(true);
    });
    await page.$eval(card, async (el) => {
      await el._toggleCallVoice();
      el._stopCallVoice(true);
    });
    assert.deepEqual(await page.evaluate(() => window.voiceRates.splice(0)), [Number(rate), Number(rate)]);
  }
});

test('Signal nimmt MP4 mit Sprachbitrate auf und erklärt einen Upload-Abbruch ohne JSON', async (t) => {
  const page = await openMessengerChat(t, 'signal', 'light', viewports.mobile, 'forwards');
  await page.$eval(inCard('chatassistant-messenger'), (messenger) => {
    messenger._modules.find((m) => m.key === 'signal').capabilities.push('voice_send');
    messenger._renderComposer();
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class {
      static isTypeSupported(type) { return type === 'audio/mp4'; }
      constructor(stream, options) {
        window.recordingOptions = options;
        this.mimeType = options.mimeType;
      }
      start() { this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable({ data: new Blob([new Uint8Array(720000)]) });
        this.onstop();
      }
    };
    messenger._hass.fetchWithAuth = async (path, { body }) => {
      const file = body.get('file');
      window.voiceUpload = [path, file.name, file.type, file.size, body.get('voice')];
      return new Response('Request Entity Too Large', { status: 413 });
    };
  });
  await page.locator(inMessenger('.send[data-mode="mic"]')).click();
  await page.locator(inMessenger('.rec-send')).click();
  await page.waitForFunction(() => window.voiceUpload);
  assert.deepEqual(await page.evaluate(() => window.recordingOptions), {
    mimeType: 'audio/mp4', audioBitsPerSecond: 32000,
  });
  assert.deepEqual(await page.evaluate(() => window.voiceUpload), [
    '/api/chatassistant/messenger/upload/signal/demo-chat', 'voice.m4a', 'audio/mp4', 720000, '1',
  ]);
  const notice = await page.$eval(inMessenger('.ca-toast'), (el) => el.textContent);
  assert.match(notice, /703 KB.*zu groß.*kürze die Aufnahme/);
  assert.doesNotMatch(notice, /HTTP|413/);
});

test('Messenger erklärt unbekannte Statuscodes und prüft das Dateilimit vor dem Upload', async (t) => {
  const page = await openMessengerChat(t, 'discord');
  const errors = await page.$eval(inCard('chatassistant-messenger'), async (messenger) => {
    const messages = [];
    let requests = 0;
    messenger._hass.fetchWithAuth = async () => {
      requests++;
      return Response.json({ message: 'HTTPS 433' }, { status: 433 });
    };
    for (const size of [100, 15 * 1024 * 1024 + 1]) {
      await messenger._upload(new File([new Uint8Array(size)], 'voice.webm'), {
        voice: true, reportError: (message) => messages.push(message),
      });
    }
    return { messages, requests };
  });
  assert.equal(errors.requests, 1);
  assert.match(errors.messages[0], /Upload abgelehnt/);
  assert.doesNotMatch(errors.messages[0], /HTTP|433/);
  assert.match(errors.messages[1], /höchstens 15 MB/);
});

test('Discord sendet eine Mikrofonaufnahme als Audioanhang', async (t) => {
  const page = await openMessengerChat(t, 'discord');
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.recorderAttempts = [];
    window.MediaRecorder = class {
      static isTypeSupported(type) {
        return type.startsWith('audio/webm');
      }

      constructor(stream, options) {
        window.recorderAttempts.push(options);
        if ('audioBitsPerSecond' in options) throw new TypeError('Unsupported bitrate');
      }

      state = 'inactive';
      mimeType = 'audio/webm';

      start() {
        this.state = 'recording';
      }

      stop() {
        this.state = 'inactive';
        this.ondataavailable({ data: new Blob(['Testaufnahme'], { type: this.mimeType }) });
        this.onstop();
      }
    };
    document.querySelector('home-assistant').hass.fetchWithAuth = async (path, { method, body }) => {
      const file = body.get('file');
      window.uiMessengerUpload = { path, method, voice: body.get('voice'), type: file.type, size: file.size };
      return Response.json({});
    };
  });

  await page.waitForSelector(inMessenger('.attach'), { visible: true });
  await page.locator(inMessenger('.send[data-mode="mic"]')).click();
  await page.locator(inMessenger('.rec-send')).click();
  await page.waitForFunction(() => window.uiMessengerUpload);
  const { path, method, voice, type, size } = await page.evaluate(() => window.uiMessengerUpload);
  assert.deepEqual(await page.evaluate(() => window.recorderAttempts), [
    { mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: 32000 },
    { mimeType: 'audio/webm;codecs=opus' },
  ]);
  assert.equal(path, '/api/chatassistant/messenger/upload/discord/demo-chat');
  assert.equal(method, 'POST');
  assert.equal(voice, '1');
  assert.match(type, /^audio\//);
  assert.ok(size > 0);
});

test('Messenger ohne Medienversand zeigt weder Anhang noch Mikrofon', async (t) => {
  const page = await openMessengerChat(t, 'text_only');
  await page.waitForSelector(inMessenger('.send[data-mode="send"]'), { visible: true });
  await page.waitForSelector(inMessenger('.attach'), { hidden: true });
  assert.equal(await page.$(inMessenger('.send[data-mode="mic"]')), null);
});

test('Alter Modulstatus ohne capabilities zeigt Anhang und Mikrofon', async (t) => {
  const page = await openMessengerChat(t, 'telegram');
  await page.waitForSelector(inMessenger('.attach'), { visible: true });
  await page.waitForSelector(inMessenger('.send[data-mode="mic"]'), { visible: true });
});

test('Messenger ohne Reaktionsfähigkeit blendet die Schnellauswahl aus', async (t) => {
  const page = await openMessengerChat(t, 'text_only', 'light', viewports.desktop, 'reactions');
  const message = await page.waitForSelector(inMessenger('.msg[data-id]'), { visible: true });
  await message.click({ button: 'right' });
  await page.waitForSelector(inMessenger('.msg-menu-box'), { visible: true });
  assert.equal(await page.$(inMessenger('.msg-reaction-picker')), null);
});

test('Telegram fragt sichtbare fremde Reaktionen auch ohne Live-Ereignis ab', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'reaction-poll');
  const selector = (id) => inMessenger(`.msg[data-id="${id}"] [data-reaction="👍"]`);
  const before = await page.waitForSelector(selector(42), { visible: true });
  assert.equal(await before.$eval('.msg-reaction-count', (el) => el.textContent), '2');
  await page.$eval(inMessenger('.msgs'), (box) => { box.scrollTop = box.scrollHeight; });
  await page.evaluate(() => window.uiReactionPoll());
  assert.deepEqual(await page.evaluate(() => window.uiMock.reactionPolls), [{
    type: 'chatassistant/messenger/poll_reactions', module: 'telegram',
    chat_id: 'demo-chat', message_ids: [42],
  }]);
  const updated = await page.waitForSelector(`${selector(42)}[title*="Kim"]`, { visible: true });
  assert.equal(await updated.$eval('.msg-reaction-count', (el) => el.textContent), '3');
  assert.equal(await page.$eval(selector(1), (el) => el.querySelector('.msg-reaction-count').textContent), '2');
  assert.equal(await page.$eval(selector(43), (el) => el.querySelector('.msg-reaction-count').textContent), '2');
});

test('Geöffnete Schnellauswahl hält Auswahlstatus, Beschriftung und Fokus aktuell', async (t) => {
  const page = await openMessengerChat(t, 'whatsapp', 'light', viewports.desktop, 'reactions');
  const message = await page.waitForSelector(inMessenger('.msg[data-id]'), { visible: true });
  await message.focus();
  await page.keyboard.press('Enter');
  await page.keyboard.press('ArrowDown');
  const heart = await page.waitForSelector(inMessenger('[data-choose-reaction="❤️"]'), { visible: true });
  const button = () => heart.evaluate((el) => ({
    own: el.getAttribute('aria-checked'), label: el.getAttribute('aria-label'),
    focused: el.getRootNode().activeElement === el,
  }));
  assert.deepEqual(await button(), { own: 'false', label: 'Mit ❤️ reagieren', focused: true });
  await page.evaluate(() => window.uiMock.emitReactions({ '👍': 2, '❤️': 1 }, ['❤️']));
  await page.waitForSelector(inMessenger('button[data-reaction="❤️"].mine'), { visible: true });
  assert.deepEqual(await button(), { own: 'true', label: 'Reaktion ❤️ entfernen', focused: true });
  await page.keyboard.press('Space');
  await page.waitForSelector(inMessenger('.msg-menu'), { hidden: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.reactionCommands.map(({ emoji, remove }) => [emoji, remove])), [
    ['❤️', true],
  ]);
});

test('Tastatur navigiert, aktiviert und verlässt das Reaktionsmenü', async (t) => {
  const page = await openMessengerChat(t, 'whatsapp', 'light', viewports.desktop, 'reactions');
  const message = await page.waitForSelector(inMessenger('.msg[data-id]'), { visible: true });
  const focus = () => message.evaluate((el) => {
    const active = el.getRootNode().activeElement;
    return active === el ? 'message' : active?.dataset.chooseReaction || active?.dataset.act;
  });
  const pressWithShift = async (key) => {
    await page.keyboard.down('Shift');
    await page.keyboard.press(key);
    await page.keyboard.up('Shift');
  };
  await message.focus();
  await pressWithShift('F10');
  assert.equal(await focus(), '👍');
  await page.keyboard.press('ArrowRight');
  assert.equal(await focus(), '❤️');
  await page.keyboard.press('ArrowDown');
  assert.equal(await focus(), '😂');
  await page.keyboard.press('ArrowUp');
  assert.equal(await focus(), '❤️');
  await page.keyboard.press('End');
  assert.equal(await focus(), 'info');
  await page.keyboard.press('Home');
  assert.equal(await focus(), '👍');
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  await page.waitForSelector(inMessenger('[data-reaction="❤️"].mine'), { visible: true });
  assert.equal(await focus(), 'message');
  for (const key of ['Tab', 'Shift+Tab', 'Escape']) {
    await message.focus();
    await page.keyboard.press('Enter');
    if (key === 'Shift+Tab') await pressWithShift('Tab');
    else await page.keyboard.press(key);
    await page.waitForSelector(inMessenger('.msg-menu'), { hidden: true });
    const menuHasFocus = await message.evaluate((el) => {
      const active = el.getRootNode().activeElement;
      return !!active?.closest('.msg-menu');
    });
    assert.equal(menuHasFocus, false);
    assert.equal(await focus() === 'message', key === 'Escape');
  }
});

async function chatPictures(page) {
  await page.evaluate(() => {
    const picture = (width, height) => {
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      return canvas.toDataURL('image/jpeg');
    };
    window.pictures = [picture(1200, 4800), picture(4800, 1200), picture(12, 8)];
  });
}

async function checkThumbnails(page, selector, name) {
  const sizes = await page.$$eval(selector, async (images) => Promise.all(images.map(async (img) => {
    await img.decode();
    const { width, height, left, right } = img.getBoundingClientRect();
    const bubble = img.closest('.chat-bubble, .msg, .bubble-box').getBoundingClientRect();
    return { width, height, inside: left >= bubble.left && right <= bubble.right,
      w: img.naturalWidth, h: img.naturalHeight };
  })));
  assert.deepEqual(sizes.map(({ w }) => w), [1200, 4800, 12], name);
  for (const { width, height, inside, w, h } of sizes) {
    const label = `${name} ${w}×${h} rendered at ${width}×${height}`;
    assert.ok(inside && width > 0 && width <= Math.min(w, 320), label);
    assert.ok(height > 0 && height <= Math.min(h, 240), label);
    assert.ok(Math.abs(width - height * w / h) < 1, label);
  }
}

async function checkPhotoViewer(page, selector, dialog, touch) {
  if (touch) await page.tap(selector);
  else {
    await page.focus(selector);
    await page.keyboard.press('Enter');
  }
  const large = await page.waitForSelector(`${dialog} img`, { visible: true });
  assert.ok(await large.evaluate(async (img) => {
    await img.decode();
    const r = img.getBoundingClientRect();
    return (img.naturalHeight > img.naturalWidth ? r.height > 240 : r.width > 280)
      && r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth;
  }));
  if (touch) await page.tap(`${dialog} button`);
  else await page.keyboard.press('Escape');
  await page.waitForSelector(dialog, { hidden: true });
}

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of themes) {
    test(`Chat thumbnails in direct, friend, in-call and conference chats / ${size} / ${theme}`, async (t) => {
      const page = await browser.newPage();
      t.after(() => page.close());
      await openMock(page, theme, viewport, 'chat');
      await chatPictures(page);
      for (const mode of ['station', 'friend', 'call', 'conference']) {
        const before = await page.$eval(card, (el, mode) => {
          el._initChat();
          const direct = mode === 'station' || mode === 'friend';
          const id = mode === 'conference' ? 'all' : mode === 'friend' ? 'friend_demo' : mode;
          el._isConference = mode === 'conference';
          el._directChat = direct ? { id, name: mode, direct: true } : null;
          el._call = direct ? null : { state: 'connected', mode: 'video', peerId: id, peerName: mode };
          el._isChatOpen = true;
          el._chat.activate(id);
          window.pictures.forEach((src, i) => el._chat.addMessage(mode, '', src, i === 1,
            'intercom', null, id, { mid: String(i), reply: i ? { mid: '0', text: 'Photo' } : null }));
          if (!direct) el._chat.addMessage(mode, '', null, false, 'intercom', { kind: 'video' }, id);
          el._updateView();
          const list = el.shadowRoot.querySelector('#chatList');
          list.scrollTop = 0;
          return list.scrollHeight;
        }, mode);
        await checkThumbnails(page, inCard('#chatList img.chat-img'), mode);
        assert.deepEqual(await page.$eval(inCard('#chatList'), (list) =>
          [list.scrollHeight, list.scrollTop]), [before, 0], mode);
        if (mode === 'station') {
          await checkPhotoViewer(page, inCard('#chatList button:has(img)'), inCard('.ca-dialog'), viewport.hasTouch);
        } else if (mode === 'call' || mode === 'conference') {
          const video = await page.$eval(card, (el) => {
            const chat = el._chat;
            chat._messages.at(-1).media.src = '/api/chatassistant/call_media/demo';
            const list = el.shadowRoot.querySelector('#chatList');
            chat.renderMessages(list);
            const clip = list.querySelector('video.chat-video');
            return [list.scrollHeight, list.scrollTop, clip.offsetWidth <= clip.parentElement.clientWidth,
              getComputedStyle(clip).objectFit];
          });
          assert.deepEqual(video, [before, 0, true, 'scale-down']);
        }
      }
    });

    test(`Chat thumbnails in all messenger modules / ${size} / ${theme}`, async (t) => {
      const page = await openMessengerChat(t, 'telegram', theme, viewport, 'deletions');
      await page.waitForSelector(inMessenger('.msg'));
      await chatPictures(page);
      // Exercise the common renderer with module keys even when a bridge is not shipped on this branch.
      for (const module of ['whatsapp', 'signal', 'telegram', 'matrix', 'discord', 'facebook', 'playstation']) {
        const before = await page.$eval(inCard('chatassistant-messenger'), (chat, module) => {
          chat._open = { ...chat._open, module };
          chat._noMore = true;
          chat._signedMedia = async (path) => window.pictures[Number(path.split('/').at(-1))];
          chat._messages = window.pictures.map((_, id) => ({
            module, chat_id: chat._open.id, id, media: 'photo', out: id === 1,
            reply: id ? { id: 0, text: 'Photo' } : null,
          }));
          chat._renderMessages(true);
          const box = chat.shadowRoot.querySelector('.msgs');
          box.scrollTop = 0;
          return box.scrollHeight;
        }, module);
        await checkThumbnails(page, inMessenger('.msgs img.photo'), module);
        assert.deepEqual(await page.$eval(inMessenger('.msgs'), (box) =>
          [box.scrollHeight, box.scrollTop]), [before, 0], module);
      }
      await checkPhotoViewer(page, inMessenger('.msg button:has(img)'), inMessenger('.ca-dialog'), viewport.hasTouch);
      await page.$eval(inCard('chatassistant-messenger'), (chat) => {
        chat._open = { ...chat._open, module: 'telegram' };
        chat._messages.forEach((m, i) => {
          m.module = 'telegram';
          m.kind = ['sticker', 'gif', 'sticker'][i];
        });
        chat._renderMessages(true);
      });
      await page.$$eval(inMessenger('.msgs img.photo'), (images) => Promise.all(images.map((img) => img.decode())));
      assert.deepEqual(await page.$$eval(inMessenger('.msgs .ca-chat-photo'), (buttons) =>
        buttons.map((button) => [button.offsetWidth, button.offsetHeight])), [[120, 120], [200, 120], [120, 120]]);
      assert.deepEqual(await page.$$eval(inMessenger('.msgs img.photo'), (images) =>
        images.map((img) => [img.offsetWidth, getComputedStyle(img).objectFit])),
      [[120, 'contain'], [200, 'contain'], [120, 'contain']]);
      const beforeFailure = await page.$eval(inCard('chatassistant-messenger'), (chat) => {
        chat._signedMedia = async () => { throw new Error('Unavailable'); };
        const box = chat.shadowRoot.querySelector('.msgs');
        const height = box.scrollHeight;
        chat._renderMessages(true);
        return height;
      });
      await page.waitForSelector(inMessenger('.msg button:disabled .media'));
      assert.equal(await page.$eval(inMessenger('.msgs'), (box) => box.scrollHeight), beforeFailure);
    });

    test(`Chat thumbnails in Xplora / ${size} / ${theme}`, async (t) => {
      const page = await browser.newPage();
      t.after(() => page.close());
      await openMock(page, theme, viewport, 'xplora');
      await chatPictures(page);
      await page.click(inCard('#tabXplora'));
      const view = (selector) => inCard(`chatassistant-xplora-chat >>> ${selector}`);
      await page.waitForSelector(view('ol li'), { visible: true });
      const before = await page.$eval(view('ol'), (list) => {
        const chat = list.getRootNode().host;
        chat.controller.command = async (_, { message_id }) =>
          ({ content_base64: window.pictures[message_id].split(',')[1] });
        list.replaceChildren(...window.pictures.map((_, id) =>
          chat.bubble({ id: String(id), kind: 'image', outgoing: id === 1 }, false)));
        list.scrollTop = 20;
        const height = list.scrollHeight;
        list.querySelectorAll('.load-media').forEach((button) => button.click());
        return height;
      });
      await page.waitForSelector(view('li:last-child img'));
      await checkThumbnails(page, view('li img'), 'Xplora');
      assert.deepEqual(await page.$eval(view('ol'), (list) => [list.scrollHeight, list.scrollTop]), [before, 20]);
      await checkPhotoViewer(page, view('li button:has(img)'), inCard('.ca-dialog'), viewport.hasTouch);
    });
  }
}

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of themes) {
    test(`Messenger-Tipp-Anzeige und Präsenz / ${size} / ${theme}`, async (t) => {
      const page = await openMessengerChat(t, 'telegram', theme, viewport, 'activity');
      const head = await page.waitForSelector(inMessenger('.chat-head [role="status"]'));
      const input = await page.waitForSelector(inMessenger('textarea'), { visible: true });
      assert.equal(await head.evaluate((el) => el.textContent), 'Online');
      await input.type('Lokal');
      assert.deepEqual(await page.evaluate(() => window.uiMock.typingCommands), []);
      await page.evaluate((offset) => {
        window.uiMock.enableTyping();
        const now = Date.now.bind(Date);
        Date.now = () => now() + offset;
        window.uiMock.emitActivity({ type: 'typing', module: 'discord', typing_remaining_ms: 6000 });
      }, theme === 'light' ? 7000 : -7000);
      assert.equal(await head.evaluate((el) => el.textContent), 'Online');
      await page.evaluate(() => window.uiMock.emitActivity({
        type: 'typing', typing_remaining_ms: 6000,
      }));
      assert.equal(await head.evaluate((el) => el.textContent), 'Schreibt … · Online');
      assert.equal(await page.$eval(inMessenger('.chat[data-module="telegram"] .preview.typing'),
        (el) => !el.hidden && el.textContent === 'Schreibt …'), true);
      assert.equal(await input.evaluate((el) => el.value), 'Lokal');
      await input.type('er Entwurf');
      assert.deepEqual(await page.evaluate(() => window.uiMock.typingCommands), [{
        type: 'chatassistant/messenger/typing', module: 'telegram', chat_id: 'demo-chat',
      }]);

      await page.evaluate(() => {
        window.uiMock.emitActivity({ type: 'typing', typing_remaining_ms: 150 });
        window.uiMock.emitActivity({
          type: 'presence', presence: { online: false, last_seen: '2026-01-15T09:30:00Z' },
        });
      });
      await page.waitForFunction(() => {
        const card = document.querySelector('chatassistant-card').shadowRoot;
        const head = card.querySelector('chatassistant-messenger').shadowRoot.querySelector('.chat-head .sub');
        return head.textContent.startsWith('Zuletzt online: ');
      });
      assert.equal(await page.$eval(inMessenger('.chat[data-module="telegram"] .preview:not(.typing)'),
        (el) => !el.hidden && el.textContent === 'Demo-Vorschau'), true);
      assert.equal(await input.evaluate((el) => el.getRootNode().activeElement === el), true);
    });

    test(`Messenger-Reaktionen / ${size} / ${theme}`, async (t) => {
      const page = await openMessengerChat(t, 'whatsapp', theme, viewport, 'reactions');
      const message = await page.waitForSelector(inMessenger('.msg[data-id]'), { visible: true });
      const chipSelector = inMessenger('[data-reaction="👍"]');
      const chip = await page.waitForSelector(chipSelector, { visible: true });
      await chip.evaluate((el) => { window.demoMessageNode = el.closest('.msg'); });
      assert.match(await chip.evaluate((el) => el.title), /Mika <Demo>, Noah/);
      assert.equal(await chip.$eval('.msg-reaction-count', (el) => el.textContent), '2');
      const color = await chip.evaluate((el) => getComputedStyle(el).backgroundColor);
      assert.equal(color, theme === 'dark' ? 'rgb(28, 28, 28)' : 'rgb(255, 255, 255)');

      if (viewport.hasTouch) {
        await chip.tap();
        await page.waitForSelector(inMessenger('.msg-reaction-info'), { visible: true });
        const text = await message.$('.msg-text');
        const point = await text.clickablePoint();
        await page.touchscreen.touchStart(point.x, point.y);
        await page.waitForSelector(inMessenger('.msg.pressing'), { visible: true });
        await page.touchscreen.touchEnd();
      } else {
        await message.click({ button: 'right' });
      }
      const picker = await page.waitForSelector(inMessenger('.msg-reaction-picker'), { visible: true });
      const options = await picker.$$eval('button', (buttons) => buttons.map((button) => ({
        emoji: button.textContent, width: button.offsetWidth, height: button.offsetHeight,
      })));
      assert.deepEqual(options.map((option) => option.emoji), ['👍', '❤️', '😂', '😮', '😢', '🙏']);
      assert.ok(options.every(({ width, height }) => width >= 44 && height >= 44));
      const heartChoice = await picker.$('[data-choose-reaction="❤️"]');
      if (viewport.hasTouch) await heartChoice.tap();
      else await heartChoice.click();
      const own = await page.waitForSelector(inMessenger('button[data-reaction="❤️"].mine'), { visible: true });
      assert.equal(await own.evaluate((button) => button.getAttribute('aria-pressed')), 'true');
      if (viewport.hasTouch) await own.tap();
      else await own.click();
      await page.waitForSelector(inMessenger('[data-reaction="❤️"]'), { hidden: true });
      assert.deepEqual(await page.evaluate(() => window.uiMock.reactionCommands.map(({ emoji, remove }) => [emoji, remove])), [
        ['❤️', false], ['❤️', true],
      ]);

      await page.evaluate(() => window.uiMock.emitReactions({ '👍': 3 }, [], { '👍': ['Mika', 'Noah', 'Kim'] }));
      await page.waitForSelector(inMessenger('[data-reaction="👍"][title*="Kim"]'), { visible: true });
      const rendered = await page.$eval(chipSelector, (el) => ({
        count: el.querySelector('.msg-reaction-count').textContent,
        sameMessage: el.closest('.msg') === window.demoMessageNode,
      }));
      assert.deepEqual(rendered, { count: '3', sameMessage: true });
      if (!viewport.hasTouch) {
        await message.focus();
        await page.keyboard.press('Enter');
        await page.waitForSelector(inMessenger('.msg-reaction-picker'), { visible: true });
        await page.keyboard.press('Escape');
        await page.waitForSelector(inMessenger('.msg-menu'), { hidden: true });
      }
    });

    test(`Messenger-Nachricht bearbeiten / ${size} / ${theme}`, async (t) => {
      const page = await openMessengerChat(t, 'telegram', theme, viewport, 'edits');
      const own = inMessenger('.msg[data-id="own"]');
      const row = await page.waitForSelector(own, { visible: true });
      const foreign = inMessenger('.msg[data-id="foreign"]');
      await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Fremde Korrektur'));
      const badge = await page.waitForSelector(`${foreign} .edited`, { visible: true });
      assert.equal(await badge.evaluate((el) => el.textContent), 'bearbeitet');
      assert.match(await badge.evaluate((el) => el.title), /10:32/);
      assert.equal(await page.$eval(`${foreign} .msg-text`, (el) => el.textContent), 'Fremde Korrektur');

      const composer = await page.$(inMessenger('.composer textarea'));
      await composer.type('Entwurf im Chat');
      if (viewport.hasTouch) {
        const body = await row.$('.msg-text');
        const point = await body.clickablePoint();
        await page.touchscreen.touchStart(point.x, point.y);
        await page.waitForSelector(inMessenger('.msg.pressing'), { visible: true });
        await page.touchscreen.touchEnd();
      } else {
        await row.focus();
        await page.keyboard.down('Shift');
        await page.keyboard.press('F10');
        await page.keyboard.up('Shift');
      }
      const edit = await page.waitForSelector(inMessenger('.msg-menu [data-act="edit"]'), { visible: true });
      assert.ok(await edit.evaluate((el) => el.offsetHeight >= 44 && el.offsetWidth >= 44));
      if (viewport.hasTouch) await edit.tap();
      else await page.keyboard.press('Enter');
      const modal = await page.waitForSelector(inMessenger('.ca-dialog[data-multiline]'), { visible: true });
      assert.equal(await modal.evaluate((el) => el.getAttribute('aria-label')), 'Nachricht bearbeiten');
      assert.equal(await modal.evaluate((el) => getComputedStyle(el).backgroundColor),
        theme === 'dark' ? 'rgb(28, 28, 28)' : 'rgb(255, 255, 255)');
      const field = await modal.$('textarea');
      assert.equal(await field.evaluate((el) => el.value), 'Eigener Entwurf');
      assert.equal(await field.evaluate((el) => el.getRootNode().activeElement === el), true);
      await field.evaluate((el) => el.select());
      await page.keyboard.type('Eigene Korrektur');
      await page.keyboard.press('Enter');
      await page.keyboard.type('Zweite Zeile');
      if (viewport.hasTouch) {
        const save = await modal.$('[data-act="ok"]');
        await save.tap();
      } else {
        await page.keyboard.press('Tab');
        await page.keyboard.press('Tab');
        await page.keyboard.press('Enter');
      }
      await page.waitForSelector(`${own} .edited`, { visible: true });
      assert.equal(await row.$eval('.msg-text', (el) => el.innerHTML), 'Eigene Korrektur<br>Zweite Zeile');
      assert.equal(await composer.evaluate((el) => el.value), 'Entwurf im Chat');
      assert.deepEqual(await page.evaluate(() => window.uiMock.editCommands), [{
        type: 'chatassistant/messenger/edit', module: 'telegram', chat_id: 'demo-chat',
        message_id: 'own', text: 'Eigene Korrektur\nZweite Zeile',
      }]);
      assert.equal(await row.evaluate((el) => el.getRootNode().activeElement === el), true);
    });
  }
}

test('Messenger-Menü prüft eigene Nachricht, Fähigkeit und Zeitfenster', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'edits');
  for (const id of ['foreign', 'expired']) {
    await page.locator(inMessenger(`.msg[data-id="${id}"] .msg-text`)).click({ button: 'right' });
    await page.waitForSelector(inMessenger('.msg-menu [data-act="copy"]'), { visible: true });
    assert.equal(await page.$(inMessenger('.msg-menu [data-act="edit"]')), null);
    await page.keyboard.press('Escape');
  }
  const row = await page.waitForSelector(inMessenger('.msg[data-id="own"]'), { visible: true });
  await row.focus();
  await page.keyboard.press('Enter');
  await page.waitForSelector(inMessenger('.msg-menu [data-act="edit"]'), { visible: true });
  await page.keyboard.press('Enter');
  await page.waitForSelector(inMessenger('.ca-dialog textarea'), { visible: true });
  await page.keyboard.press('Escape');
  await page.waitForSelector(inMessenger('.ca-dialog textarea'), { hidden: true });
  assert.equal(await row.evaluate((el) => el.getRootNode().activeElement === el), true);
  assert.deepEqual(await page.evaluate(() => window.uiMock.editCommands), []);

  const unsupported = await openMessengerChat(t, 'text_only', 'light', viewports.desktop, 'edits');
  await unsupported.locator(inMessenger('.msg[data-id="own"] .msg-text')).click({ button: 'right' });
  await unsupported.waitForSelector(inMessenger('.msg-menu [data-act="copy"]'), { visible: true });
  assert.equal(await unsupported.$(inMessenger('.msg-menu [data-act="edit"]')), null);
});

test('Messenger-Suche aktualisiert sich nach einer Bearbeitung', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'edits');
  await page.locator(inMessenger('.search-toggle')).click();
  const search = await page.waitForSelector(inMessenger('.search-bar input'), { visible: true });
  await search.type('Korrektur');
  await page.keyboard.press('Enter');
  await page.waitForSelector(inMessenger('.results .hint'), { visible: true });
  await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Fremde Korrektur'));
  const hit = await page.waitForSelector(inMessenger('.results .hit'), { visible: true });
  assert.equal(await hit.$eval('.hit-text', (el) => el.textContent), 'Fremde Korrektur');
  assert.equal(await hit.$eval('.edited', (el) => el.textContent), 'bearbeitet');
  await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Anderer Text'));
  await page.waitForSelector(inMessenger('.results .hit'), { hidden: true });
});

test('Messenger-Suche gleicht beide Trefferrichtungen bei verzögertem Index ab', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'edits');
  await page.waitForSelector(inMessenger('.msg[data-id="foreign"]'), { visible: true });
  await page.locator(inMessenger('.search-toggle')).click();
  const input = inMessenger('.search-bar input');
  await page.locator(input).fill('Fremder Text');
  await page.keyboard.press('Enter');
  const selector = inMessenger('.results .hit[data-message-id="foreign"]');
  await page.waitForSelector(selector, { visible: true });
  await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Korrigiert', { updateIndex: false }));
  await page.waitForFunction(() => window.uiMock.searchQueries.length >= 2);
  assert.equal(await page.$(selector), null);

  await page.locator(input).fill('Korrigiert');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.uiMock.searchQueries.length >= 3);
  assert.equal(await page.$eval(`${selector} .hit-text`, (el) => el.textContent), 'Korrigiert');

  await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Fremder Text', {
    updateIndex: false, edited_at: null, edit_updated_at: '2026-01-15T09:33:00Z',
  }));
  await page.waitForFunction(() => window.uiMock.searchQueries.length >= 4);
  assert.equal(await page.$(selector), null);
  await page.locator(input).fill('Fremder Text');
  await page.keyboard.press('Enter');
  await page.waitForSelector(selector, { visible: true });
  assert.equal(await page.$(`${selector} .edited`), null);
});

test('Messenger-Livesuche erhält den Tastaturfokus oder setzt ihn ins Suchfeld', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'edits');
  await page.locator(inMessenger('.search-toggle')).click();
  const input = inMessenger('.search-bar input');
  await page.locator(input).fill('Text');
  await page.keyboard.press('Enter');
  const selector = inMessenger('.results .hit[data-message-id="foreign"]');
  const hit = await page.waitForSelector(selector, { visible: true });
  await hit.focus();
  await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Geänderter Text', { updateIndex: false }));
  await page.waitForFunction(() => window.uiMock.searchQueries.length >= 2);
  assert.equal(await page.$eval(`${selector} .hit-text`, (el) => el.textContent), 'Geänderter Text');
  assert.equal(await page.$eval(selector, (el) => el.getRootNode().activeElement === el), true);

  await page.evaluate(() => window.uiMock.emitEdit('foreign', 'Korrektur', { updateIndex: false }));
  await page.waitForFunction(() => window.uiMock.searchQueries.length >= 3);
  assert.equal(await page.$(selector), null);
  assert.equal(await page.$eval(input, (el) => el.getRootNode().activeElement === el), true);
});

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of themes) {
    for (const [scene, run] of scenarios) {
      test(`${scene} / ${size} / ${theme}`, async (t) => {
        const context = await browser.createBrowserContext();
        t.after(() => context.close());
        const page = await context.newPage();
        const pageErrors = [];
        page.on('pageerror', (error) => pageErrors.push(error.message));

        await openMock(page, theme, viewport, scene);
        const comparisons = [];
        await run(page, async (view) => {
          const name = `${view}-${size}-${theme}`;
          // Keep the badge and its layout visible across releases.
          await page.$$eval(inCard('.ca-version'), (badges) => {
            for (const badge of badges) badge.textContent = 'v3.0.0-beta.3';
          });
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

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of themes) {
    test(`Messenger-Nachricht für alle löschen / ${size} / ${theme}`, async (t) => {
      const page = await openMessengerChat(t, 'telegram', theme, viewport, 'deletions');
      const own = inMessenger('.msg[data-id="own"]');
      const row = await page.waitForSelector(own, { visible: true });
      assert.equal(await row.$eval('.file', (el) => el.dataset.name), 'Entwurf.pdf');
      const openMenu = async () => {
        if (viewport.hasTouch) {
          const point = await (await row.$('.msg-text')).clickablePoint();
          await page.touchscreen.touchStart(point.x, point.y);
          await page.waitForSelector(inMessenger('.msg.pressing'), { visible: true });
          await page.touchscreen.touchEnd();
        } else {
          await row.focus();
          await page.keyboard.down('Shift');
          await page.keyboard.press('F10');
          await page.keyboard.up('Shift');
        }
        const action = await page.waitForSelector(inMessenger('.msg-menu [data-act="delete"]'), { visible: true });
        assert.ok(await action.evaluate((el) => el.offsetHeight >= 44 && el.offsetWidth >= 44));
        if (viewport.hasTouch) await action.tap();
        else {
          await page.keyboard.press('End');
          await page.keyboard.press('Enter');
        }
        return page.waitForSelector(inMessenger('.ca-dialog'), { visible: true });
      };
      let dialog = await openMenu();
      assert.equal(await dialog.evaluate((el) => el.getAttribute('aria-label')), 'Nachricht für alle löschen?');
      assert.equal(await dialog.evaluate((el) => getComputedStyle(el).backgroundColor),
        theme === 'dark' ? 'rgb(28, 28, 28)' : 'rgb(255, 255, 255)');
      const focused = () => dialog.evaluate((el) => {
        const active = el.getRootNode().activeElement;
        return el.contains(active) && active.dataset.act;
      });
      assert.equal(await focused(), 'cancel');
      if (viewport.hasTouch) await (await dialog.$('[data-act="cancel"]')).tap();
      else {
        await page.keyboard.press('Tab');
        assert.equal(await focused(), 'ok');
        await page.keyboard.press('Tab');
        assert.equal(await focused(), 'cancel');
        await page.keyboard.down('Shift');
        await page.keyboard.press('Tab');
        assert.equal(await focused(), 'ok');
        await page.keyboard.press('Tab');
        await page.keyboard.up('Shift');
        assert.equal(await focused(), 'cancel');
        await page.keyboard.press('Enter');
      }
      await page.waitForSelector(inMessenger('.ca-dialog'), { hidden: true });
      assert.deepEqual(await page.evaluate(() => window.uiMock.deleteCommands), []);
      dialog = await openMenu();
      if (viewport.hasTouch) await (await dialog.$('[data-act="ok"]')).tap();
      else {
        assert.equal(await focused(), 'cancel');
        await page.keyboard.press('Tab');
        assert.equal(await focused(), 'ok');
        await page.keyboard.press('Enter');
      }
      const deleted = await page.waitForSelector(`${own}.deleted`, { visible: true });
      assert.equal(await deleted.$eval('.msg-text', (el) => el.textContent), 'Nachricht gelöscht');
      assert.equal(await deleted.$('.file, .msg-actions'), null);
      if (!viewport.hasTouch) assert.equal(await deleted.evaluate((el) => el.getRootNode().activeElement === el), true);
      assert.deepEqual(await page.evaluate(() => window.uiMock.deleteCommands), [{
        type: 'chatassistant/messenger/delete_for_all', module: 'telegram', chat_id: 'demo-chat', message_id: 'own',
      }]);
    });
  }
}

test('Messenger-Löschung entfernt Suchtreffer und ignoriert alte Antworten', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'deletions');
  for (const id of ['foreign', 'expired']) {
    await page.locator(inMessenger(`.msg[data-id="${id}"] .msg-text`)).click({ button: 'right' });
    await page.waitForSelector(inMessenger('.msg-menu [data-act="copy"]'), { visible: true });
    assert.equal(await page.$(inMessenger('.msg-menu [data-act="delete"]')), null);
    await page.keyboard.press('Escape');
  }
  await page.locator(inMessenger('.search-toggle')).click();
  const field = await page.$(inMessenger('.msg-search'));
  await field.type('Fremder');
  await page.keyboard.press('Enter');
  await page.waitForSelector(inMessenger('.hit[data-message-id="foreign"]'), { visible: true });
  await page.evaluate(() => window.uiMock.emitDelete('foreign'));
  await page.waitForSelector(inMessenger('.hit[data-message-id="foreign"]'), { hidden: true });
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.uiMock.searchQueries.length === 2);
  assert.equal(await page.$(inMessenger('.hit[data-message-id="foreign"]')), null);
  await page.locator(inMessenger('.search-close')).click();
  const deleted = await page.waitForSelector(inMessenger('.msg[data-id="foreign"].deleted'), { visible: true });
  assert.equal(await deleted.$('.photo'), null);
});

test('Messenger-Löschung stoppt den Vorleser und entfernt gelöschte Warteschlangeneinträge', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'deletions');
  const result = await page.evaluate(async () => {
    const messenger = document.querySelector('chatassistant-card').shadowRoot.querySelector('chatassistant-messenger');
    const reader = messenger._reader;
    const played = [];
    let paused = 0;
    let settleCurrent;
    const pending = new Promise((resolve) => { settleCurrent = resolve; });
    reader._audio = {
      src: '', pause() { paused++; }, play() { played.push(this.src); },
      removeAttribute() { this.src = ''; }, load() {},
    };
    reader.start({
      callApi: (_method, _url, { message }) => message === 'Aktuell' ? pending : Promise.resolve({ url: message }),
    }, [
      { msg: 'foreign', text: 'Aktuell' }, { msg: 'expired', text: 'Vorgemerkt' },
      { msg: 'own', text: 'Bleibt erhalten' },
    ].map((item) => ({ ...item, module: 'telegram', chatId: 'demo-chat', group: 'demo' })), { engine: 'test' });
    window.uiMock.emitDelete('expired');
    window.uiMock.emitDelete('foreign');
    settleCurrent({ url: 'Aktuell' });
    await new Promise((resolve) => setTimeout(resolve, 0));
    return { played, paused, cached: [...reader._urls.keys()], current: reader._current.msg };
  });
  assert.deepEqual(result, {
    played: ['Bleibt erhalten'], paused: 2, cached: ['Bleibt erhalten'], current: 'own',
  });
});

test('Xplora tab lets an administrator choose among multiple watches before reading chats', async () => {
  const page = await browser.newPage();
  const view = (selector) => inCard(`chatassistant-xplora-chat >>> ${selector}`);
  try {
    await openMock(page, 'dark', viewports.mobile, 'xplora-choice');
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(view('.add'), { visible: true });
    assert.equal(await page.$eval(view('select'), (el) => el.selectedOptions[0].textContent), 'Testuhr');
    assert.ok(await page.evaluate(() => window.uiMock.xploraCalls.every(
      ({ type }) => type === 'chatassistant/xplora/threads'
    )));
    await page.click(view('.add'));
    await page.waitForSelector(view('ol li'), { visible: true });
    await page.locator(view('textarea')).fill('Hallo Testuhr');
    await page.waitForSelector(view('button[type=submit]:enabled'), { visible: true });
    await page.click(view('button[type=submit]'));
    await page.waitForSelector(view('li.outgoing:not(.pending)'), { visible: true });
    assert.deepEqual(await page.evaluate(() => window.uiMock.xploraCalls.filter(
      ({ type }) => type === 'chatassistant/xplora/send'
    )), [{
      type: 'chatassistant/xplora/send', entity_id: 'sensor.ui_demo_watch_message', text: 'Hallo Testuhr',
    }]);

    await page.locator(view('textarea')).fill('Entwurf');
    await page.click(inCard('#tabStations'));
    await page.click(inCard('#tabXplora'));
    assert.equal(await page.$eval(view('textarea'), (el) => el.value), 'Entwurf');

    await page.reload();
    await waitForStart(page);
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(view('ol li'), { visible: true });
    assert.equal(await page.$eval(view('.add'), (el) => el.hidden), true);
  } finally {
    await page.close();
  }
});

test('Xplora quick texts open above the composer and close after dismissal or selection', async () => {
  const page = await browser.newPage();
  const view = (selector) => inCard(`chatassistant-xplora-chat >>> ${selector}`);
  const toggle = view('.toggle-phrases');
  const popup = view('#phrase-panel');
  const checkClosed = async () => {
    assert.equal(await page.$eval(popup, (el) => el.hidden), true);
    assert.equal(await page.$eval(toggle, (el) => el.getAttribute('aria-expanded')), 'false');
    assert.equal(await page.$eval(view('textarea'), (el) => el.getRootNode().activeElement === el), true);
  };
  try {
    await openMock(page, 'dark', viewports.mobile, 'xplora');
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(toggle, { visible: true });
    assert.equal(await page.$eval(toggle, (el) => el.title), 'Kurztexte');
    assert.equal(await page.$eval(toggle, (el) => el.getAttribute('aria-controls')), 'phrase-panel');
    assert.equal(await page.$eval(popup, (el) => el.hidden), true);
    await page.locator(view('textarea')).fill('Entwurf');
    await page.focus(toggle);
    await page.keyboard.press('Enter');
    assert.equal(await page.$eval(toggle, (el) => el.getAttribute('aria-expanded')), 'true');
    const placement = await page.$eval(popup, (el) => {
      const { width, bottom } = el.getBoundingClientRect();
      const field = el.parentElement.getBoundingClientRect();
      return {
        above: bottom <= field.top,
        fullWidth: Math.abs(width - field.width) < 1,
        focused: el.getRootNode().activeElement === el,
      };
    });
    assert.deepEqual(placement, { above: true, fullWidth: true, focused: true });

    await page.click(view('.manage-phrases'));
    const keyboardLayout = await page.$eval(popup, (el) => {
      const viewport = window.visualViewport;
      const top = Math.max(0, el.parentElement.getBoundingClientRect().top - 220);
      const height = 120;
      Object.defineProperties(viewport, {
        offsetTop: { configurable: true, value: top },
        height: { configurable: true, value: height },
      });
      viewport.dispatchEvent(new Event('resize'));
      const rect = el.getBoundingClientRect();
      const input = el.querySelector('.phrase-editor input').getBoundingClientRect();
      const result = {
        aboveKeyboard: rect.top >= top && rect.bottom <= top + height,
        scrollable: el.scrollHeight > el.clientHeight,
        editorInView: input.top >= rect.top && input.bottom <= rect.bottom,
      };
      delete viewport.offsetTop;
      delete viewport.height;
      viewport.dispatchEvent(new Event('resize'));
      return result;
    });
    assert.deepEqual(keyboardLayout, { aboveKeyboard: true, scrollable: true, editorInView: true });
    await page.keyboard.press('Escape');
    await checkClosed();

    await page.click(toggle);
    await page.click(toggle);
    await checkClosed();
    await page.click(toggle);
    await page.$eval(view('#watch-chat-tab'), (el) => el.click());
    assert.equal(await page.$eval(popup, (el) => el.hidden), false);
    await page.click(view('#watch-chat-tab'));
    await checkClosed();

    await page.click(toggle);
    await page.click(view('#phrase-panel .phrase-suggestions button'));
    await checkClosed();
    assert.equal(await page.$eval(view('textarea'), (el) => el.value), 'Entwurf');
    await page.waitForSelector(view('li.outgoing:not(.pending)'), { visible: true });
    assert.deepEqual(await page.evaluate(() => window.uiMock.xploraCalls
      .filter(({ type }) => type === 'chatassistant/xplora/send').map(({ text }) => text)), ['Bin gleich da.']);
  } finally {
    await page.close();
  }
});

test('own Xplora quick texts can be created and deleted in the popup and persist in the HA profile', async () => {
  const page = await browser.newPage();
  const view = (selector) => inCard(`chatassistant-xplora-chat >>> ${selector}`);
  const own = () => page.$$eval(view('#phrase-panel .own-phrases button'), (els) => els.map((el) => el.textContent.trim()));
  try {
    await openMock(page, 'light', viewports.desktop, 'xplora');
    await page.evaluate(() => {
      localStorage.removeItem('uiMockUserData');
      for (const key of Object.keys(localStorage)) if (key.includes('_phrases_')) localStorage.removeItem(key);
    });
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(view('ol li'), { visible: true });
    await page.click(view('.toggle-phrases'));
    assert.equal(await page.$eval(view('#phrase-panel .manage-phrases span'), (el) => el.textContent), 'Verwalten');
    await page.click(view('#phrase-panel .manage-phrases'));
    await page.locator(view('#phrase-panel .phrase-editor input')).fill('Komm bitte nach Hause');
    await page.keyboard.press('Enter');
    assert.deepEqual(await own(), ['Komm bitte nach Hause']);
    await page.waitForFunction(() => JSON.parse(localStorage.getItem('uiMockUserData') || '{}')
      .chatassistant_xplora_phrases?.['sensor.ui_demo_watch_message']?.includes('Komm bitte nach Hause'));

    // Another device: nothing in the browser, only the HA profile.
    await page.evaluate(() => {
      for (const key of Object.keys(localStorage)) if (key.includes('_phrases_')) localStorage.removeItem(key);
    });
    await page.reload();
    await waitForStart(page);
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(view('.toggle-phrases'), { visible: true });
    await page.click(view('.toggle-phrases'));
    await page.waitForSelector(view('#phrase-panel .own-phrases button'), { visible: true });
    assert.deepEqual(await own(), ['Komm bitte nach Hause']);
    await page.click(view('#phrase-panel .own-phrases button'));
    await page.waitForSelector(view('li.outgoing:not(.pending)'), { visible: true });
    assert.equal(await page.$eval(view('#phrase-panel'), (el) => el.hidden), true);
    assert.deepEqual(await page.evaluate(() => window.uiMock.xploraCalls
      .filter(({ type }) => type === 'chatassistant/xplora/send').map(({ text }) => text)), ['Komm bitte nach Hause']);
    await page.click(view('.toggle-phrases'));
    await page.click(view('#phrase-panel .manage-phrases'));
    await page.click(view('#phrase-panel .phrase-remove button'));
    assert.deepEqual(await own(), []);
    await page.waitForFunction(() => JSON.parse(localStorage.getItem('uiMockUserData') || '{}')
      .chatassistant_xplora_phrases?.['sensor.ui_demo_watch_message']?.length === 0);
  } finally {
    await page.close();
  }
});

test('Xplora tab is hidden without a watch or grant', async () => {
  for (const scene of ['start', 'xplora-viewer']) {
    const page = await browser.newPage();
    try {
      await openMock(page, 'light', viewports.desktop, scene);
      await page.evaluate(() => Promise.resolve());
      assert.equal(await page.$(inCard('#tabXplora')), null);
      if (scene === 'xplora-viewer') {
        assert.deepEqual(await page.evaluate(() => window.uiMock.xploraCalls), [
          { type: 'chatassistant/xplora/threads' },
        ]);
      }
    } finally {
      await page.close();
    }
  }
});


test('a normal Home Assistant user can open the shared Xplora chat', async () => {
  const page = await browser.newPage();
  const view = (selector) => inCard(`chatassistant-xplora-chat >>> ${selector}`);
  try {
    await openMock(page, 'light', viewports.mobile, 'xplora-shared');
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(view('.add'), { visible: true });
    await page.click(view('.add'));
    await page.waitForSelector(view('ol li'), { visible: true });
    await page.locator(view('textarea')).fill('Testnachricht');
    await page.waitForSelector(view('button[type=submit]:enabled'), { visible: true });
    await page.click(view('button[type=submit]'));
    await page.waitForSelector(view('li.outgoing:not(.pending)'), { visible: true });
    assert.equal(await page.$(inCard('#tabAutomations')), null);
  } finally {
    await page.close();
  }
});


test('an administrator opens a single ready Xplora chat directly from the tab', async () => {
  const page = await browser.newPage();
  const view = (selector) => inCard(`chatassistant-xplora-chat >>> ${selector}`);
  try {
    await openMock(page, 'dark', viewports.mobile, 'xplora');
    await page.evaluate(() => localStorage.removeItem('chatassistant_xplora_watch_ui_demo_user'));
    assert.ok(await page.evaluate(() => window.uiMock.xploraCalls.every(
      ({ type }) => type === 'chatassistant/xplora/threads'
    )));
    await page.click(inCard('#tabXplora'));
    await page.waitForSelector(view('ol li'), { visible: true });
    assert.equal(await page.$eval(view('.add'), (el) => el.hidden), true);
    assert.equal(await page.$eval(view('select'), (el) => el.selectedOptions[0].textContent), 'Testuhr');
  } finally {
    await page.close();
  }
});

test('Xplora direct link opens for a shared user and leaves other tabs selectable', async () => {
  const page = await browser.newPage();
  const selected = inCard('#tabXplora[aria-selected="true"]');
  try {
    await openMock(page, 'light', viewports.mobile, 'xplora-shared', { linkToXplora: true });
    await page.waitForSelector(selected, { visible: true });
    await page.click(inCard('#tabStations'));
    await waitForStart(page);
    await page.evaluate(() => {
      const url = new URL(location.href);
      url.searchParams.delete('ca_tab');
      history.pushState({}, '', url);
      window.dispatchEvent(new Event('location-changed'));
      url.searchParams.set('ca_tab', 'xplora');
      history.pushState({}, '', url);
      window.dispatchEvent(new Event('location-changed'));
    });
    await page.waitForSelector(selected, { visible: true });
  } finally {
    await page.close();
  }
});

test('Xplora direct link keeps the start tab for a user without a share', async () => {
  const page = await browser.newPage();
  try {
    await openMock(page, 'light', viewports.mobile, 'xplora-viewer', { linkToXplora: true });
    await waitForStart(page);
    await page.waitForFunction(() => window.uiMock.xploraCalls.length > 0);
    assert.equal(await page.$(inCard('#tabXplora')), null);
    assert.ok(await page.$(inCard('#tabStations[aria-selected="true"]')));
    assert.deepEqual(await page.evaluate(() => window.uiMock.xploraCalls), [
      { type: 'chatassistant/xplora/threads' },
    ]);
  } finally {
    await page.close();
  }
});

test('Profilbilder laden nur bei sichtbaren Chats, kommen nach einem Fehler wieder und folgen im Chatkopf', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  const inside = (selector) => `main > chatassistant-messenger >>> ${selector}`;
  await page.setViewport(viewports.mobile);
  await page.goto(`${origin}/matrix-avatar-test`);
  await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
  await page.evaluate(() => {
    document.head.insertAdjacentHTML('beforeend', '<meta name="viewport" content="width=device-width">');
    const main = document.querySelector('main');
    main.style.height = '80vh';
    const element = document.createElement('chatassistant-messenger');
    main.append(element);
    const chats = Array.from({ length: 80 }, (_, n) => ({
      module: 'whatsapp', id: `chat${n}`, name: `Chat ${n}`, avatar_id: `avatar-${String(n).padStart(24, '0')}`,
    }));
    window.avatarTest = { element, chats, signed: [], broken: true };
    element.hass = {
      language: 'de',
      connection: Object.assign(new EventTarget(), { subscribeMessage: async () => () => {} }),
      async callWS(message) {
        if (message.type === 'chatassistant/messenger/modules') return [{ key: 'whatsapp', name: 'WhatsApp', status: 'connected' }];
        if (message.type === 'chatassistant/messenger/chats') return { chats: structuredClone(chats), errors: window.avatarTest.errors };
        if (message.type === 'auth/sign_path') {
          window.avatarTest.signed.push(message.path);
          return { path: window.avatarTest.broken ? '/missing-avatar.png' : '/assets/camera-poster.png' };
        }
        return {};
      },
    };
    element.module = 'whatsapp';
  });
  const photo = inside('.chat[data-id="chat0"] .chat-avatar-photo');
  const loaded = () => page.waitForFunction(() => window.avatarTest.element.shadowRoot
    .querySelector('.chat[data-id="chat0"] .chat-avatar-photo')?.naturalWidth > 0);
  // Kaputt: nur Initialen, der Platz für das Bild bleibt für den nächsten Versuch
  await page.waitForFunction(() => window.avatarTest.element.shadowRoot
    .querySelector('.chat[data-id="chat0"] .chat-avatar-photo')?._caFails > 0);
  assert.equal(await page.$eval(photo, (img) => getComputedStyle(img).display), 'none');
  const rows = await page.evaluate(() => {
    const list = window.avatarTest.element.shadowRoot.querySelector('.chat-list');
    const { height } = list.querySelector('.chat').getBoundingClientRect();
    return { limit: Math.ceil((list.clientHeight + 120) / height) + 1, signed: new Set(window.avatarTest.signed).size };
  });
  assert.ok(rows.signed > 0 && rows.signed <= rows.limit && rows.limit < 40, JSON.stringify(rows));

  await page.evaluate(() => {
    const { element } = window.avatarTest;
    window.avatarTest.broken = false;
    element.shadowRoot.querySelectorAll('.chat-avatar-photo').forEach((img) => {
      if (!img._caFails) return;
      clearTimeout(img._caRetry);
      element._reloadAvatar(img);
    });
  });
  await loaded();
  assert.notEqual(await page.$eval(photo, (img) => getComputedStyle(img).display), 'none');

  await page.evaluate(() => { const list = window.avatarTest.element.shadowRoot.querySelector('.chat-list'); list.scrollTop = list.scrollHeight; });
  await page.waitForFunction(() => window.avatarTest.element.shadowRoot
    .querySelector('.chat[data-id="chat79"] .chat-avatar-photo')?.naturalWidth > 0);
  assert.ok(await page.evaluate(() => !window.avatarTest.signed.some((path) => path.includes('chat40'))));

  await page.evaluate(() => window.avatarTest.element.shadowRoot.querySelector('.chat[data-id="chat0"] .chat-main').click());
  const head = '.info-toggle .chat-avatar-photo';
  await page.waitForFunction((sel) => window.avatarTest.element.shadowRoot.querySelector(sel)?.naturalWidth > 0, {}, head);
  await page.evaluate(() => window.avatarTest.element._openChatInfo?.());
  await page.evaluate(async () => {
    window.avatarTest.chats[0].avatar_id = '';
    await window.avatarTest.element._loadChats();
  });
  assert.equal(await page.$(inside('.chat-pane .chat-avatar-photo')), null);
  assert.equal(await page.$(inside('.g-info .chat-avatar-photo')), null);
  await page.evaluate(async () => {
    window.avatarTest.chats[0].avatar_id = `avatar-${'a'.repeat(24)}`;
    await window.avatarTest.element._loadChats();
  });
  await page.waitForFunction((sel) => window.avatarTest.element.shadowRoot.querySelector(sel)?.naturalWidth > 0, {}, head);

  // Neue Kopplung: Der offene Chat fehlt in der Liste. Bei einem Ausfall bleibt das Bild
  const reload = (errors) => page.evaluate(async (value) => {
    window.avatarTest.chats.length = 0;
    window.avatarTest.errors = value;
    await window.avatarTest.element._loadChats();
  }, errors);
  await reload({ whatsapp: 'offline' });
  assert.ok(await page.$(inside('.chat-pane .chat-avatar-photo')));
  await reload({});
  assert.equal(await page.$(inside('.chat-pane .chat-avatar-photo')), null);
  assert.equal(await page.$(inside('.g-info .chat-avatar-photo')), null);

  // Die Kopplung selbst entfernt das Bild, auch wenn die erste Liste danach scheitert.
  // Andere Messenger behalten es, wenn der offene Chat nicht mehr unter den neuesten ist
  const after = await page.evaluate(async () => {
    const { element } = window.avatarTest;
    window.avatarTest.errors = { whatsapp: 'offline' };
    element._open.avatar_id = 'pic-old';
    element._onEvent({ type: 'status', key: 'whatsapp', name: 'WhatsApp', status: 'pairing' });
    const paired = element._open.avatar_id;
    await element._loadChats();
    element._open = { ...element._open, module: 'matrix', avatar_id: 'pic-matrix' };
    window.avatarTest.errors = {};
    await element._loadChats();
    return { paired, matrix: element._open.avatar_id };
  });
  assert.deepEqual(after, { paired: '', matrix: 'pic-matrix' });
});

for (const [module, title, photoChat, emptyChat] of [
  ['facebook', 'Facebook', '!portal:meta.local', '!empty:meta.local'],
  ['matrix', 'Matrix', '!room:example.org', '!empty:example.org'],
  ['whatsapp', 'WhatsApp', '15550000001@c.us', '120363000000000001@g.us'],
]) test(`${title} shows chat photos and retains initials when an image fails`, async () => {
  const page = await browser.newPage();
  const messenger = (selector) => `main > chatassistant-messenger >>> ${selector}`;
  const chat = `.chat[data-id="${photoChat}"]`;
  try {
    await page.setViewport(viewports.mobile);
    await page.goto(`${origin}/matrix-avatar-test`);
    await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
    await page.evaluate(({ module, title, photoChat, emptyChat }) => {
      const main = document.querySelector('main');
      const element = document.createElement('chatassistant-messenger');
      main.append(element);
      element.hass = {
        language: 'de',
        connection: Object.assign(new EventTarget(), { subscribeMessage: async () => () => {} }),
        async callWS(message) {
          if (message.type === 'chatassistant/messenger/modules') {
            return [{ key: module, name: title, status: 'connected' }];
          }
          if (message.type === 'chatassistant/messenger/chats') {
            return { chats: [
              { module, id: photoChat, name: 'Küche', avatar_id: 'avatar-0123456789abcdef01234567' },
              { module, id: emptyChat, name: 'Ohne Bild', avatar_id: 'avatar-aaaaaaaaaaaaaaaaaaaaaaaa' },
            ] };
          }
          if (message.type === 'auth/sign_path') {
            return { path: decodeURIComponent(message.path).includes(photoChat) ? '/assets/camera-poster.png' : '/missing-avatar.png' };
          }
          return {};
        },
      };
      element.module = module;
    }, { module, title, photoChat, emptyChat });
    const photo = await page.waitForSelector(messenger(`${chat} img.chat-avatar-photo`));
    await photo.evaluate((img) => img.scrollIntoView({ block: 'center' }));
    await page.waitForFunction((id) => {
      const root = document.querySelector('main > chatassistant-messenger').shadowRoot;
      return root.querySelector(`.chat[data-id="${id}"] img`)?.naturalWidth > 0;
    }, {}, photoChat);
    const empty = messenger(`.chat[data-id="${emptyChat}"] .avatar`);
    const emptyRow = await page.waitForSelector(empty);
    await emptyRow.evaluate((el) => el.scrollIntoView({ block: 'center' }));
    await page.waitForSelector(`${empty} img`, { hidden: true });
    assert.match(await page.$eval(empty, (el) => el.textContent), /OB/);
    await page.click(messenger(`${chat} .chat-main`));
    await page.waitForSelector(messenger('.chat-head img.chat-avatar-photo'), { visible: true });
  } finally {
    await page.close();
  }
});

test('Archivierte Chats stehen hinter einer eigenen Zeile und kommen wieder zurück', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  const inside = (selector) => `main > chatassistant-messenger >>> ${selector}`;
  const names = () => page.$$eval(inside('.chat-list .name'), (els) => els.map((el) => el.textContent.trim()));
  const row = () => page.$eval(inside('.archived-row'), (el) => (el.hidden ? null : el.textContent.replace(/\s+/g, ' ').trim()));
  await page.setViewport(viewports.mobile);
  await page.goto(`${origin}/matrix-avatar-test`);
  await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
  await page.evaluate(() => {
    // Ohne diese Angabe rechnet das Handy mit einer 980 px breiten Seite
    document.head.insertAdjacentHTML('beforeend', '<meta name="viewport" content="width=device-width">');
    document.querySelector('main').style.height = '90vh';
    const element = document.createElement('chatassistant-messenger');
    document.querySelector('main').append(element);
    const rows = [
      { module: 'signal', id: 'a', name: 'Alex', unread: 2, last_text: 'Hallo' },
      { module: 'signal', id: 'b', name: 'Bo', unread: 3, last_text: 'Bis morgen' },
      { module: 'signal', id: 'c', name: 'Chor', unread: 0, kind: 'group' },
    ];
    const test = window.archiveTest = { sent: [], totals: [], fail: false, archived: [] };
    element.onUnreadChange = (total) => test.totals.push(total);
    element.hass = {
      language: 'de',
      user: { id: 'demo', is_admin: true },
      connection: Object.assign(new EventTarget(), {
        subscribeMessage: async (listener) => { test.emit = listener; return () => {}; },
      }),
      async callWS(message) {
        if (message.type === 'chatassistant/messenger/modules') return [{ key: 'signal', name: 'Signal', status: 'connected' }];
        if (message.type === 'chatassistant/messenger/chats') {
          return test.broken ? { chats: [], errors: { signal: 'offline' }, archived: test.archived }
            : { chats: structuredClone(rows), archived: test.archived };
        }
        if (message.type === 'chatassistant/messenger/messages') return { messages: [] };
        if (message.type === 'chatassistant/messenger/chat_info') return { name: 'Bo', kind: 'direct', counts: {} };
        if (message.type === 'chatassistant/messenger/archived_chats/set') {
          if (test.fail) throw new Error('offline');
          test.sent.push(message);
          test.archived = message.archived ? [{ module: message.module, id: message.chat_id }] : [];
        }
        return {};
      },
    };
    element.module = 'signal';
  });
  await page.waitForSelector(inside('.chat[data-id="b"]'));
  assert.equal(await row(), null, 'ohne archivierte Chats keine Zeile');

  // Bo öffnen und archivieren; der erste Versuch scheitert
  await page.click(inside('.chat[data-id="b"] .chat-main'));
  await page.waitForSelector(inside('.info-toggle'), { visible: true });
  await page.evaluate(() => { window.archiveTest.fail = true; });
  const action = inside('[data-g="archive-chat"]');
  const archive = async () => {
    await page.click(action);
    await page.waitForSelector(inside('.ca-dialog [data-act="ok"]'), { visible: true });
    assert.match(await page.$eval(inside('.ca-dialog'), (el) => el.textContent), /Gilt nur in ChatAssistant, am Handy ändert sich nichts\./);
    await page.click(inside('.ca-dialog [data-act="ok"]'));
  };
  await page.click(inside('.info-toggle'));
  await page.waitForSelector(action, { visible: true });
  await archive();
  await page.waitForFunction(() => document.querySelector('main > chatassistant-messenger').shadowRoot
    .textContent.includes('Der Chat konnte nicht archiviert werden.'));
  assert.equal(await row(), null);
  await page.evaluate(() => { window.archiveTest.fail = false; });
  await archive();
  await page.waitForFunction(() => window.archiveTest.sent.length === 1);
  await page.waitForFunction((selector) => document.querySelector('main > chatassistant-messenger').shadowRoot
    .querySelector(selector).textContent === 'Aus Archiv holen', {}, '[data-g="archive-chat"]');
  assert.deepEqual(await page.evaluate(() => window.archiveTest.sent[0]), {
    type: 'chatassistant/messenger/archived_chats/set', module: 'signal', chat_id: 'b', archived: true, name: 'Bo', kind: 'user',
  });
  await page.click(inside('[data-g="close"]'));
  await page.click(inside('.chat-head .back'));

  // Bleibt bei neuen Nachrichten archiviert und zählt nur an der Zeile
  await page.evaluate(() => {
    window.archiveTest.emit({ type: 'message', module: 'signal', message: { id: 'n1', module: 'signal', chat_id: 'b', text: 'Neu' } });
  });
  assert.deepEqual(await names(), ['Alex', 'Chor']);
  assert.match(await row(), /^Archiviert \(1\) [1-9]/);
  assert.equal(await page.evaluate(() => window.archiveTest.totals.at(-1)), 2);
  assert.ok(await page.$eval(inside('.archived-row'), (el) => el.getBoundingClientRect().height) >= 44);
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/archiv-zeile.png` });

  // Auch wenn die Chatliste des Messengers gerade fehlt
  await page.evaluate(async () => {
    const element = document.querySelector('main > chatassistant-messenger');
    window.archiveTest.broken = true;
    await element._loadChats();
    window.archiveTest.emit({ type: 'message', module: 'signal', message: { id: 'n2', module: 'signal', chat_id: 'b', text: 'Neu' } });
  });
  assert.deepEqual(await names(), []);
  assert.match(await row(), /^Archiviert \(1\) 1/);
  assert.equal(await page.evaluate(() => window.archiveTest.totals.at(-1)), 0);
  assert.equal(await page.evaluate(() => document.querySelector('main > chatassistant-messenger')._unreadToRead().length), 0);
  await page.evaluate(async () => {
    window.archiveTest.broken = false;
    await document.querySelector('main > chatassistant-messenger')._loadChats();
  });

  // Die Namenssuche findet ihn, die Filter zeigen ihn nicht
  const search = inside('.chat-filter-input');
  await page.type(search, 'bo');
  assert.deepEqual(await names(), ['Bo']);
  assert.equal(await row(), null);
  await page.$eval(search, (el) => { el.value = ''; el.dispatchEvent(new Event('input')); });
  await page.click(inside('.chat-filter[data-cfilter="unread"]'));
  assert.deepEqual(await names(), ['Alex']);

  // Archiv öffnen und mit der Zurück-Zeile verlassen
  await page.click(inside('.archived-row'));
  assert.deepEqual(await names(), ['Bo']);
  assert.equal(await row(), 'Zurück zu allen Chats');
  assert.equal(await page.$eval(inside('.chat-filters'), (el) => getComputedStyle(el).display), 'none');
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/archiv-offen.png` });
  await page.click(inside('.archived-row'));
  await page.click(inside('.chat-filter[data-cfilter="all"]'));
  assert.deepEqual(await names(), ['Alex', 'Chor']);

  // Eine Änderung von einem anderen Gerät, danach hier zurückholen
  await page.evaluate(() => window.archiveTest.emit({ type: 'chat_archived', module: 'signal', chat_id: 'a', archived: true }));
  assert.deepEqual(await names(), ['Chor']);
  assert.match(await row(), /^Archiviert \(2\)/);
  await page.evaluate(() => window.archiveTest.emit({ type: 'chat_archived', module: 'signal', chat_id: 'a', archived: false }));
  await page.click(inside('.archived-row'));
  await page.click(inside('.chat[data-id="b"] .chat-main'));
  await page.click(inside('.info-toggle'));
  await page.waitForSelector(action, { visible: true });
  await page.click(action);
  await page.waitForFunction(() => window.archiveTest.sent.length === 2);
  await page.click(inside('[data-g="close"]'));
  await page.click(inside('.chat-head .back'));
  assert.equal(await row(), null, 'das leere Archiv schließt sich');
  assert.deepEqual((await names()).sort(), ['Alex', 'Bo', 'Chor']);
  assert.equal(await page.evaluate(() => window.archiveTest.sent[1].archived), false);
});

test('Ein archivierter Chat blitzt beim ersten Verbinden nicht auf', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.goto(`${origin}/matrix-avatar-test`);
  await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
  const result = await page.evaluate(async () => {
    const element = document.createElement('chatassistant-messenger');
    document.querySelector('main').append(element);
    const totals = [];
    const waiting = [];
    let emit;
    let incoming = 0;
    element.onUnreadChange = (total) => totals.push(total);
    element.onIncomingMessage = () => { incoming += 1; };
    const until = async (check) => {
      const end = Date.now() + 5000;
      while (!check()) {
        if (Date.now() > end) throw new Error(`timeout: ${check}`);
        await new Promise((done) => { setTimeout(done, 10); });
      }
    };
    element.hass = {
      language: 'de',
      connection: Object.assign(new EventTarget(), {
        subscribeMessage: async (listener) => { emit = listener; return () => {}; },
      }),
      async callWS(message) {
        if (message.type === 'chatassistant/messenger/modules') return [{ key: 'signal', name: 'Signal', status: 'starting' }];
        if (message.type === 'chatassistant/messenger/chats') {
          return new Promise((resolve, reject) => { waiting.push({ resolve, reject }); });
        }
        return {};
      },
    };
    element.module = 'signal';
    await until(() => emit && element._modules.length);
    const message = (id, chat) => emit({
      type: 'message', module: 'signal', message: { id, module: 'signal', chat_id: chat, text: 'Neu' },
    });
    const seen = () => ({
      rows: [...element.shadowRoot.querySelectorAll('.chat-list .chat')].map((row) => row.dataset.id),
      total: totals.at(-1) ?? 0, read: element._unreadToRead().length,
    });
    emit({ type: 'status', key: 'signal', name: 'Signal', status: 'connected' });
    await until(() => waiting.length === 1);
    message('n1', 'b');
    const before = seen();
    // Scheitert die erste Liste, holt die nächste Nachricht sie noch einmal
    waiting[0].reject(new Error('offline'));
    await until(() => element._errors.all);
    message('n2', 'b');
    message('n3', 'b');
    await until(() => waiting.length === 2);
    const failed = seen();
    waiting[1].resolve({
      chats: [{ module: 'signal', id: 'a', name: 'Alex', unread: 1 }, { module: 'signal', id: 'b', name: 'Bo', unread: 3 }],
      archived: [{ module: 'signal', id: 'b' }],
    });
    await until(() => element._chats.length === 2);
    const after = seen();
    message('n4', 'c');
    return { before, failed, after, later: seen(), incoming, requests: waiting.length };
  });
  const nothing = { rows: [], total: 0, read: 0 };
  assert.deepEqual(result, {
    before: nothing, failed: nothing, after: { rows: ['a'], total: 1, read: 1 },
    later: { rows: ['c', 'a'], total: 2, read: 2 }, incoming: 4, requests: 2,
  });
});

test('Scheitert die erste Chatliste, holt die Karte sie ohne weitere Nachricht nach', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.goto(`${origin}/matrix-avatar-test`);
  await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
  const result = await page.evaluate(async () => {
    // Nur die Wartezeit bis zum neuen Versuch verkürzen
    const later = window.setTimeout.bind(window);
    window.setTimeout = (fn, ms, ...args) => later(fn, ms === 10000 ? 100 : ms, ...args);
    const element = document.createElement('chatassistant-messenger');
    document.querySelector('main').append(element);
    const totals = [];
    const waiting = [];
    let emit;
    element.onUnreadChange = (total) => totals.push(total);
    const pause = (ms) => new Promise((done) => { later(done, ms); });
    const until = async (check) => {
      const end = Date.now() + 5000;
      while (!check()) {
        if (Date.now() > end) throw new Error(`timeout: ${check}`);
        await pause(10);
      }
    };
    element.hass = {
      language: 'de',
      connection: Object.assign(new EventTarget(), {
        subscribeMessage: async (listener) => { emit = listener; return () => {}; },
      }),
      async callWS(message) {
        if (message.type === 'chatassistant/messenger/modules') return [{ key: 'signal', name: 'Signal', status: 'connected' }];
        if (message.type === 'chatassistant/messenger/chats') {
          return new Promise((resolve, reject) => { waiting.push({ resolve, reject }); });
        }
        return {};
      },
    };
    element.module = 'signal';
    await until(() => emit && waiting.length === 1);
    for (const id of ['a', 'b']) {
      emit({ type: 'message', module: 'signal', message: { id: `n-${id}`, module: 'signal', chat_id: id, text: 'Neu' } });
    }
    const seen = () => ({
      rows: [...element.shadowRoot.querySelectorAll('.chat-list .chat')].map((row) => row.dataset.id),
      total: totals.at(-1) ?? 0, read: element._unreadToRead().length,
    });
    // Zwei Ausfälle hintereinander, dann ist Home Assistant wieder da
    waiting[0].reject(new Error('offline'));
    await until(() => waiting.length === 2);
    waiting[1].reject(new Error('offline'));
    await until(() => waiting.length === 3);
    const failed = seen();
    waiting[2].resolve({
      chats: [{ module: 'signal', id: 'a', name: 'Alex', unread: 1 }, { module: 'signal', id: 'b', name: 'Bo', unread: 1 }],
      archived: [{ module: 'signal', id: 'b' }],
    });
    await until(() => element._chats.length === 2);
    const after = seen();
    // Danach kein Nachladen mehr, auch nicht nach einem späteren Fehler
    element._loadChats();
    waiting[3].reject(new Error('offline'));
    await pause(300);
    const quiet = waiting.length;
    // Eine geschlossene Ansicht fragt nicht weiter
    element._archivedChats = null;
    element._loadChats();
    waiting[4].reject(new Error('offline'));
    await pause(0);
    element.destroy();
    await pause(300);
    return { failed, after, quiet, closed: waiting.length };
  });
  assert.deepEqual(result, {
    failed: { rows: [], total: 0, read: 0 }, after: { rows: ['a'], total: 1, read: 1 }, quiet: 4, closed: 5,
  });
});

// Shared set-up: chat lists wait until the test answers them
const chatListPage = async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.goto(`${origin}/matrix-avatar-test`);
  await page.addScriptTag({ url: `${origin}/chatassistant_card/chatassistant-card.js` });
  await page.evaluate(() => {
    const later = window.setTimeout.bind(window);
    // Nur die Wartezeit bis zum neuen Versuch verkürzen
    window.setTimeout = (fn, ms, ...args) => later(fn, ms === 10000 ? 100 : ms, ...args);
    const element = document.createElement('chatassistant-messenger');
    document.querySelector('main').append(element);
    const lists = [];
    const kit = window.kit = { element, lists, emit: null };
    kit.pause = (ms) => new Promise((done) => { later(done, ms); });
    kit.until = async (check) => {
      const end = Date.now() + 5000;
      while (!check()) {
        if (Date.now() > end) throw new Error(`timeout: ${check}`);
        await kit.pause(10);
      }
    };
    kit.rows = () => [...element.shadowRoot.querySelectorAll('.chat-list .chat')].map((row) => row.dataset.id);
    kit.status = (status) => kit.emit({ type: 'status', key: 'signal', name: 'Signal', status });
    kit.chats = (...ids) => ({ chats: ids.map((id) => ({ module: 'signal', id, name: id.toUpperCase(), unread: 0 })), archived: [] });
    element.hass = {
      language: 'de',
      connection: Object.assign(new EventTarget(), {
        subscribeMessage: async (listener) => { kit.emit = listener; return () => {}; },
      }),
      async callWS(message) {
        if (message.type === 'chatassistant/messenger/modules') return [{ key: 'signal', name: 'Signal', status: 'connected' }];
        if (message.type === 'chatassistant/messenger/chats') {
          return new Promise((resolve, reject) => { lists.push({ resolve, reject }); });
        }
        return {};
      },
    };
    element.module = 'signal';
  });
  await page.evaluate(() => kit.until(() => kit.emit && kit.lists.length === 1));
  return page;
};

test('Eine hängende Chatliste hält keine neue Abfrage auf', async (t) => {
  const page = await chatListPage(t);
  const result = await page.evaluate(async () => {
    const { element, lists, pause, until } = kit;
    // The first request never answers; the module reconnects
    kit.status('disconnected');
    kit.status('connected');
    await until(() => lists.length === 2);
    lists[1].resolve(kit.chats('a'));
    await until(() => kit.rows().length === 1);
    // The hanging one answers in the end: too old to count
    lists[0].resolve(kit.chats('old'));
    await pause(350);
    return { rows: kit.rows(), total: lists.length, timer: element._chatsRetry ?? null };
  });
  assert.deepEqual(result, { rows: ['a'], total: 2, timer: null });
});

test('Nur die neueste Chatliste zählt, eingegangene Chats bleiben', async (t) => {
  const page = await chatListPage(t);
  const result = await page.evaluate(async () => {
    const { element, lists, pause, until } = kit;
    const message = (id) => kit.emit({ type: 'message', module: 'signal', message: { id: `n-${id}`, module: 'signal', chat_id: id, text: 'Neu' } });
    lists[0].reject(new Error('offline'));
    await until(() => lists.length === 2); // the retry
    // A message after the failure asks at once, besides the retry
    message('a');
    await until(() => lists.length === 3);
    message('b');
    // The retry answers last, with a list from before both messages
    lists[2].resolve({ chats: [
      { module: 'signal', id: 'b', name: 'B', unread: 1 }, { module: 'signal', id: 'a', name: 'A', unread: 0 },
    ], archived: [] });
    await until(() => kit.rows().length === 2);
    lists[1].resolve(kit.chats('a'));
    await pause(350);
    return { rows: kit.rows(), unread: element._chats.reduce((n, c) => n + (c.unread || 0), 0), total: lists.length };
  });
  assert.deepEqual(result, { rows: ['b', 'a'], unread: 1, total: 3 });
});

test('Nach dem Schließen startet keine Chatliste mehr und keine späte Antwort zählt', async (t) => {
  const page = await chatListPage(t);
  const result = await page.evaluate(async () => {
    const { element, lists, pause, until } = kit;
    kit.status('connected');
    await until(() => lists.length === 2);
    element.destroy();
    lists[0].reject(new Error('offline'));
    lists[1].resolve(kit.chats('a'));
    await pause(350);
    return { rows: element._chats.length, total: lists.length, timer: element._chatsRetry ?? null };
  });
  assert.deepEqual(result, { rows: 0, total: 2, timer: null });
});

test('Eine verspätete alte Chatliste überschreibt die neuere nicht', async (t) => {
  const page = await chatListPage(t);
  const result = await page.evaluate(async () => {
    const { lists, pause, until } = kit;
    lists[0].resolve(kit.chats('a'));
    await until(() => kit.rows().length === 1);
    // Abfrage läuft, dann trennt sich das Modul: die Liste ist leer
    kit.status('connected');
    await until(() => lists.length === 2);
    kit.status('disconnected');
    const cleared = kit.rows();
    lists[1].resolve(kit.chats('a', 'old'));
    await pause(50);
    const late = kit.rows();
    // Wieder verbunden: eine neue Abfrage, deren Fehler die gültige Liste nicht anfasst
    kit.status('connected');
    await until(() => lists.length === 3);
    kit.status('disconnected');
    kit.status('connected');
    lists[2].reject(new Error('offline'));
    await until(() => lists.length === 4);
    lists[3].resolve(kit.chats('b'));
    await until(() => kit.rows().length === 1);
    await pause(350);
    return { cleared, late, rows: kit.rows(), total: lists.length, error: kit.element._errors.all ?? null };
  });
  assert.deepEqual(result, { cleared: [], late: [], rows: ['b'], total: 4, error: null });
});

test('Ohne Rechte wiederholt die Karte die erste Chatliste nicht, eine neue Freigabe lädt sie', async (t) => {
  const page = await chatListPage(t);
  const result = await page.evaluate(async () => {
    const { lists, pause, until } = kit;
    lists[0].reject({ code: 'unauthorized', message: 'Unauthorized' });
    // Drei Timerintervalle ohne neue Abfrage
    await pause(350);
    const refused = lists.length;
    const other = await (async () => {
      kit.status('connected');
      await until(() => lists.length === 2);
      lists[1].reject({ code: 'messenger_error', message: 'Boom' });
      await pause(350);
      return lists.length;
    })();
    // Zeitfehler des Servers und verlorene Verbindung lohnen einen neuen Versuch
    kit.status('connected');
    await until(() => lists.length === 3);
    lists[2].reject({ code: 'timeout', message: 'Timeout' });
    await until(() => lists.length === 4);
    lists[3].reject({ code: 3, message: 'Connection lost' });
    await until(() => lists.length === 5);
    lists[4].reject({ code: 'unauthorized', message: 'Unauthorized' });
    await pause(350);
    const stopped = lists.length;
    // Freigabe erteilt: das Statusereignis lädt die Liste wie bisher
    kit.status('connected');
    await until(() => lists.length === 6);
    lists[5].resolve(kit.chats('a'));
    await until(() => kit.rows().length === 1);
    return { refused, other, stopped, rows: kit.rows(), total: lists.length };
  });
  assert.deepEqual(result, { refused: 1, other: 2, stopped: 5, rows: ['a'], total: 6 });
});

test('Statistik zählt nach Rückfrage neu, bleibt nach dem Laden so und lässt sich zurücknehmen', async () => {
  const context = await browser.createBrowserContext();
  let page;
  const open = async () => {
    page = await context.newPage();
    await openMock(page, 'light', viewports.mobile, 'idle');
    await page.evaluate((host) => {
      const el = document.querySelector(host);
      const callWS = el._hass.callWS.bind(el._hass);
      const now = Date.now() / 1000;
      const call = (id, started, seconds) => ({
        id, kind: 'direct', mode: 'video', status: 'ended', started, answered: started, ended: started + seconds, caller: el._stationId,
        participants: [el._stationId, 'other'].map((station) => ({ id: station, name: station === 'other' ? 'Küche' : 'Ich', answered: true, joined: started, left: started + seconds })),
      });
      el._hass.callWS = async (msg) => (msg.type === 'chatassistant/call_log/list'
        ? { enabled: true, everything: false, retention_days: 90, records: [call('b', now, 60), call('a', now - 3 * 86400, 600)] }
        : callWS(msg));
      el._callLog = null;
      el._statsPeriod = 'month';
      el._currentTab = 'stats';
      return el._loadCallLog();
    }, card);
    await page.waitForSelector(inCard('.st-since'));
  };
  const time = () => page.$eval(inCard('.st-kpi-val'), (el) => el.textContent);
  const tap = async (selector) => { await page.waitForSelector(inCard(selector), { visible: true }); await page.tap(inCard(selector)); };
  try {
    await open();
    assert.equal(await time(), '11 min');
    const size = await page.$eval(inCard('.st-since button'), (el) => [el.offsetHeight, el.closest('.st-since').scrollWidth <= el.closest('.st-since').clientWidth]);
    assert.ok(size[0] >= 44 && size[1], String(size));
    await tap('[data-since="today"]');
    await page.waitForSelector(inCard('.ca-dialog [data-act="cancel"]'));
    if (process.env.ST_SHOT) await page.screenshot({ path: `${process.env.ST_SHOT}-1.png` });
    await tap('.ca-dialog [data-act="cancel"]');
    await page.waitForFunction((host) => !document.querySelector(host).shadowRoot.querySelector('.ca-dialog'), {}, card);
    assert.equal(await time(), '11 min');
    await tap('[data-since="today"]');
    await tap('.ca-dialog [data-act="ok"]');
    await page.waitForSelector(inCard('.st-since [data-since=""]'));
    assert.equal(await time(), '1 min');
    if (process.env.ST_SHOT) await page.screenshot({ path: `${process.env.ST_SHOT}-2.png` });
    await open();
    assert.equal(await time(), '1 min');
    await tap('.st-since [data-since=""]');
    await page.waitForSelector(inCard('[data-since="today"]'));
    assert.equal(await time(), '11 min');
  } finally {
    await context.close();
  }
});

test('Überschriften halten in jedem Reiter Abstand zum Inhalt darüber und darunter', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  for (const viewport of Object.values(viewports)) {
    const page = await context.newPage();
    await openMock(page, 'light', viewport, 'report-logs');
    await page.evaluate(async (host) => {
      const el = document.querySelector(host);
      const callWS = el._hass.callWS.bind(el._hass);
      const now = Date.now() / 1000;
      const call = (id, started, seconds) => ({
        id, kind: 'direct', mode: 'video', status: 'ended', started, answered: started, ended: started + seconds, caller: el._stationId,
        participants: [el._stationId, 'other'].map((station) => ({ id: station, name: station, answered: true, joined: started, left: started + seconds })),
      });
      el._hass.callWS = async (msg) => (msg.type === 'chatassistant/call_log/list'
        ? { enabled: true, everything: false, retention_days: 90, records: [call('b', now, 60), call('a', now - 3 * 86400, 600)] }
        : callWS(msg));
      el._statsPeriod = 'month';
      el._callLog = null;
      await el._loadCallLog();
    }, card);
    const gaps = async (tab, setTab) => {
      await page.evaluate((host, name, panel) => {
        const el = document.querySelector(host);
        el._currentTab = name;
        el._updateView();
        if (panel) el.shadowRoot.querySelector(`#setTab-${panel}`).click();
      }, card, tab, setTab);
      await page.waitForSelector(inCard('.ca-section-title'), { visible: true });
      const found = await page.$$eval(inCard('.ca-section-title:not(summary)'), (titles) => titles
        .filter((title) => title.checkVisibility())
        .map((title) => {
          const box = title.getBoundingClientRect();
          const above = title.previousElementSibling?.getBoundingClientRect();
          const below = title.nextElementSibling?.getBoundingClientRect();
          return {
            text: title.textContent.trim().slice(0, 30),
            above: above?.height ? Math.round(box.top - above.bottom) : null,
            below: below?.height ? Math.round(below.top - box.bottom) : null,
          };
        }));
      assert.ok(found.length, tab);
      return found.filter(({ above, below }) => (above !== null && above < 18) || (below !== null && below < 8))
        .map((entry) => ({ tab, ...entry }));
    };
    const tight = [];
    for (const tab of ['stations', 'history', 'phone', 'stats', 'automations']) tight.push(...await gaps(tab));
    tight.push(...await gaps('settings', 'remote'));
    assert.deepEqual(tight, [], `${viewport.width} px`);
    await page.close();
  }
});

test('Protokollsuche zeigt die Fundstelle im Gesprächstext und verwirft veraltete Antworten', async () => {
  const page = await browser.newPage();
  const search = inCard('#txSearch');
  try {
    await openMock(page, 'light', viewports.mobile, 'transcript-suggestions', { transcriptLink: '0123456789abcdef' });
    await page.waitForSelector(inCard('#tabTranscripts[aria-selected="true"]'));
    await page.evaluate((host) => {
      const el = document.querySelector(host);
      const callWS = el._hass.connection.sendMessagePromise.bind(el._hass.connection);
      window.txSearches = [];
      el._hass.connection.sendMessagePromise = (msg) => {
        if (msg.type !== 'chatassistant/transcript/search') return callWS(msg);
        return new Promise((resolve, reject) => {
          window.txSearches.push({ query: msg.query, resolve: (matches) => resolve({ matches }), reject });
        });
      };
      const get = el._hass.callWS.bind(el._hass);
      el._hass.callWS = (msg) => (msg.type === 'chatassistant/transcript/get'
        ? Promise.resolve({ text: `Paket\n\n${'[12:00:00] Mia: Zeile\n'.repeat(200)}[12:30:00] Ben: Das <b>Paket</b> ist da` })
        : get(msg));
      el._transcripts = [1, 2, 3, 4, 5].map((n) => ({ filename: `call_${n}.txt`, link_id: `id${n}`, title: `Gespräch ${n}`, lines: 1, started: 1, preview: [] }));
      el._updateView();
    }, card);
    await page.tap(search);
    await page.keyboard.type('Pak');
    await page.waitForFunction(() => window.txSearches.length === 1);
    await page.waitForSelector(inCard('#txStatus:not(:empty)'));
    await page.keyboard.type('et');
    await page.waitForFunction(() => window.txSearches.length === 2);
    const searches = await page.evaluate(() => window.txSearches.map(({ query }) => query));
    assert.deepEqual(searches, ['Pak', 'Paket']);
    await page.evaluate(() => {
      window.txSearches[1].resolve([{ link_id: 'id3', excerpt: '[12:30:00] Ben: Das <b>Paket</b> ist da' }]);
    });
    await page.waitForSelector(inCard('.ca-tx-hit'));
    await page.evaluate(() => window.txSearches[0].resolve([{ link_id: 'id1', excerpt: 'veraltet' }]));
    await page.evaluate(() => new Promise((resolve) => { setTimeout(resolve, 50); }));
    const shown = await page.evaluate((host) => {
      const root = document.querySelector(host).shadowRoot;
      const hits = [...root.querySelectorAll('.ca-tx-hit')];
      return {
        rows: [...root.querySelectorAll('#txList .ca-tx-item')].map((row) => row.dataset.file),
        text: hits[0].textContent, marks: hits[0].querySelectorAll('mark').length, injected: hits[0].querySelectorAll('b').length,
        field: [root.querySelector('#txSearch').offsetHeight >= 44, parseFloat(getComputedStyle(root.querySelector('#txSearch')).fontSize) >= 16],
        height: hits[0].getBoundingClientRect().height, wide: root.querySelector('#txList').scrollWidth <= root.querySelector('#txList').clientWidth,
        focus: root.activeElement?.id, value: root.querySelector('#txSearch').value, status: root.querySelector('#txStatus').textContent,
      };
    }, card);
    assert.deepEqual(shown.rows, ['call_3.txt']);
    assert.equal(shown.text, '[12:30:00] Ben: Das <b>Paket</b> ist da');
    assert.deepEqual([shown.marks, shown.injected], [1, 0]);
    assert.deepEqual(shown.field, [true, true]);
    assert.ok(shown.height >= 44 && shown.wide);
    assert.deepEqual([shown.focus, shown.value, shown.status], ['txSearch', 'Paket', '']);
    if (process.env.TX_SHOT) await page.screenshot({ path: `${process.env.TX_SHOT}-list.png` });

    await page.tap(inCard('.ca-tx-hit'));
    await page.waitForSelector(inCard('.ca-tx-text mark'));
    const visible = await page.$eval(inCard('.ca-tx-text'), (box) => {
      const outer = box.getBoundingClientRect();
      const inner = box.querySelector('mark').getBoundingClientRect();
      return { marks: box.querySelectorAll('mark').length, seen: inner.top >= outer.top && inner.bottom <= outer.bottom, scrolled: box.scrollTop > 0 };
    });
    assert.deepEqual(visible, { marks: 1, seen: true, scrolled: true });
    if (process.env.TX_SHOT) await page.screenshot({ path: `${process.env.TX_SHOT}-dialog.png` });
    await page.keyboard.press('Escape');

    await page.tap(search);
    await page.keyboard.type('x');
    await page.waitForFunction(() => window.txSearches.length === 3);
    await page.evaluate(() => window.txSearches[2].reject(new Error('x')));
    await page.waitForFunction((host) => /nicht durchsuchen/.test(document.querySelector(host).shadowRoot.querySelector('#txStatus').textContent), {}, card);
  } finally {
    await page.close();
  }
});

test('Protokoll-Link fokussiert das Gespräch und Vorschläge lassen sich verwerfen', async () => {
  const page = await browser.newPage();
  const filename = 'call_1767225600000_0123456789abcdef.txt';
  try {
    await openMock(page, 'light', viewports.mobile, 'transcript-suggestions', { transcriptLink: '0123456789abcdef' });
    await page.waitForSelector(inCard('#tabTranscripts[aria-selected="true"]'));
    await page.waitForFunction((host, file) => {
      const active = document.querySelector(host).shadowRoot.activeElement;
      return active?.matches('button.ca-tx-open') && active.closest('.ca-tx-item').dataset.file === file;
    }, {}, card, filename);
    const buttons = await page.$eval(inCard('[data-file="' + filename + '"]'), (row) => ({
      row: row.getAttribute('role'),
      open: row.querySelector('button.ca-tx-open')?.getAttribute('aria-label'),
      nested: row.querySelectorAll(':is(button,[role="button"]) :is(button,[role="button"])').length,
    }));
    assert.equal(buttons.row, null);
    assert.match(buttons.open, /Testgespräch öffnen/);
    assert.equal(buttons.nested, 0);
    const badge = inCard('[data-file="' + filename + '"] .ca-tx-suggestions');
    assert.equal(await page.$eval(badge, (button) => button.textContent), '2 Vorschläge');
    await page.keyboard.press('Enter');
    await page.waitForSelector(inCard('.ca-dialog-pre'), { visible: true });
    await page.keyboard.press('Escape');
    await page.focus(badge);
    await page.keyboard.press('Enter');
    await page.waitForSelector(inCard('.ca-bs [data-pick="0"]:checked'));
    await page.waitForSelector(inCard('.ca-bs [data-pick="1"]:not(:checked)'));
    await page.click(inCard('.ca-bs [data-act="discard"]:enabled'));
    await page.waitForSelector(inCard('.ca-bs'), { hidden: true });
    await page.waitForSelector(badge, { hidden: true });
    const commands = await page.evaluate(() => window.uiMock.suggestionCommands);
    assert.deepEqual(commands.map(({ type, filename: file, discard }) => [type, file, discard]), [
      ['chatassistant/brainstorm/suggestions', filename, undefined],
      ['chatassistant/brainstorm/suggestions', filename, true],
    ]);
  } finally {
    await page.close();
  }
});

test('Fehlende Abschnitte langer Gespräche stehen an Protokoll, Auswertung und Vorschlägen', async () => {
  const page = await browser.newPage();
  const note = '⚠️ 1 von 3 <b>Abschnitten</b>';
  const plain = (selector) => page.$eval(inCard(selector), (el) => [el.textContent.trim(), el.querySelector(':not(b)') === null]);
  try {
    await openMock(page, 'light', viewports.mobile, 'transcript-suggestions', { transcriptLink: '0123456789abcdef' });
    await page.waitForSelector(inCard('#tabTranscripts[aria-selected="true"]'));
    await page.evaluate((host, incomplete) => {
      const el = document.querySelector(host);
      const callWS = el._hass.callWS.bind(el._hass);
      el._hass.callWS = async (msg) => {
        if (msg.type === 'chatassistant/transcript/get') return { text: 'x'.repeat(20001) };
        if (msg.type === 'chatassistant/transcript/process') return new Promise((resolve) => { window.txDone = () => resolve({ text: `${incomplete}\n\nErgebnis` }); });
        const result = await callWS(msg);
        return msg.type === 'chatassistant/brainstorm/suggestions' ? { ...result, incomplete } : result;
      };
      el._transcripts[1].suggestion_note = incomplete;
      el._updateView();
    }, card, note);
    assert.deepEqual(await plain('.ca-tx-note'), [`Vorschläge: ${note}`, true]);
    await page.tap(inCard('.ca-tx-suggestions'));
    await page.waitForSelector(inCard('.ca-bs [data-pick="0"]'));
    assert.deepEqual(await plain('.ca-bs .ca-tx-incomplete'), [note, true]);
    await page.keyboard.press('Escape');
    await page.tap(inCard('.ca-tx-open'));
    await page.waitForSelector(inCard('.ca-tx-dialog [data-act="ai"]'));
    await page.click(inCard('.ca-tx-dialog [data-act="ai"]'));
    await page.waitForFunction(() => window.txDone);
    assert.match((await plain('.ca-tx-result pre'))[0], /in Abschnitten ausgewertet/);
    await page.evaluate(() => window.txDone());
    await page.waitForFunction((host) => /Ergebnis/.test(document.querySelector(host).shadowRoot.querySelector('.ca-tx-result pre').textContent), {}, card);
    assert.deepEqual(await plain('.ca-tx-result pre'), [`${note}\n\nErgebnis`, true]);
  } finally {
    await page.close();
  }
});

test('Protokolle-Reiter zählt nur neue Protokolle bis zum Öffnen', async () => {
  const page = await browser.newPage();
  try {
    await openMock(page, 'light', viewports.desktop, 'transcript-suggestions');
    // Earlier tests opened the tab in the same browser: start without a read mark.
    await page.evaluate(() => {
      const data = JSON.parse(localStorage.getItem('uiMockUserData') || '{}');
      delete data.chatassistant_transcripts_seen;
      localStorage.setItem('uiMockUserData', JSON.stringify(data));
      Object.keys(localStorage).filter((k) => k.startsWith('ca_transcripts_seen_')).forEach((k) => localStorage.removeItem(k));
    });
    await page.reload();
    await page.waitForSelector(inCard('#tabTranscripts'));
    const label = () => page.$eval(inCard('#tabTranscripts'), (el) => el.textContent.replace(/\s+/g, ' ').trim());
    const until = async (re, want) => {
      for (let i = 0; i < 50 && re.test(await label()) !== want; i += 1) await new Promise((r) => setTimeout(r, 100));
    };
    await until(/\(2\)/, true);
    assert.match(await label(), /\(2\)/);
    await page.click(inCard('#tabTranscripts'));
    await page.click(inCard('#tabStations'));
    await until(/\(\d+\)/, false);
    assert.doesNotMatch(await label(), /\(\d+\)/);
    const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('uiMockUserData') || '{}').chatassistant_transcripts_seen);
    assert.equal(saved, 1767225601);
  } finally {
    await page.close();
  }
});

test('Vorschläge übernehmen legt nur angehakte Einträge an', async () => {
  const page = await browser.newPage();
  try {
    await openMock(page, 'light', viewports.desktop, 'transcript-suggestions');
    await page.click(inCard('#tabTranscripts'));
    await page.click(inCard('.ca-tx-suggestions'));
    await page.waitForSelector(inCard('.ca-bs [data-act="send"]:enabled'));
    await page.click(inCard('.ca-bs [data-act="send"]:enabled'));
    await page.waitForSelector(inCard('.ca-bs'), { hidden: true });
    await page.waitForSelector(inCard('.ca-tx-suggestions'), { hidden: true });
    const calls = await page.evaluate(() => window.uiMock.suggestionCommands);
    assert.equal(calls.at(-1).type, 'chatassistant/brainstorm/add');
    assert.deepEqual(calls.at(-1).items, [
      { text: 'Werkraum aufräumen', category: 'Inbox', suggestion_id: 0 },
    ]);
  } finally {
    await page.close();
  }
});

test('Brainstorm-Vorschläge erklären den Datenschutzmodus vor der Übernahme', async () => {
  const page = await browser.newPage();
  try {
    await openMock(page, 'light', viewports.desktop, 'transcript-suggestions');
    await page.evaluate(() => window.uiMock.setBrainstormCategories([]));
    await page.click(inCard('#tabTranscripts'));
    await page.click(inCard('.ca-tx-suggestions'));
    const note = await page.waitForSelector(inCard('.ca-bs-note'));
    assert.match(await note.evaluate((el) => el.textContent), /Datenschutzmodus in Brainstorm/);
    assert.match(await note.evaluate((el) => el.textContent), /keine geeignete Zielkategorie/);
    assert.equal(await page.$eval(inCard('.ca-bs [data-act="send"]'), (el) => el.disabled), true);
    await page.click(inCard('.ca-bs [data-act="close"]'));
    await page.evaluate(() => window.uiMock.setBrainstormCategories(['Privat']));
    await page.click(inCard('.ca-tx-suggestions'));
    const category = await page.waitForSelector(inCard('.ca-bs [data-cat="0"]'));
    assert.deepEqual(await category.evaluate((el) => [...el.options].map((o) => o.value)), ['', 'Privat']);
    assert.equal(await page.$eval(inCard('.ca-bs [data-act="send"]'), (el) => el.disabled), true);
    await category.select('Privat');
    await page.waitForSelector(inCard('.ca-bs [data-act="send"]:enabled'));
  } finally {
    await page.close();
  }
});

for (const [language, notice] of [
  ['de', /Bei Raum-Anrufen sind die automatische KI-Auswertung und die automatische Suche nach Brainstorm-Vorschlägen deaktiviert/],
  ['en', /Automatic AI analysis and automatic Brainstorm suggestions are disabled for room calls/],
]) {
  test(`Raum-Mitschrift erklärt den Ausschluss von automatischer KI-Auswertung auf ${language}`, async () => {
    const page = await browser.newPage();
    try {
      await openMock(page, 'light', viewports.mobile, 'transcript-suggestions');
      await page.$eval(card, (el, language) => {
        caSetLang({ language });
        const stage = document.createElement('div');
        stage.className = 'stage';
        el.shadowRoot.append(stage);
        el._call = { is_room: true, peerName: 'Testgast' };
        el._renderTxUi = Object.getPrototypeOf(el)._renderTxUi.bind(el);
        el._broadcastSync = () => false;
        el._transcription = { prime() {} };
        el._startTranscription = () => {};
        window.testConsentCommands = [];
        el._signaling.sendTranscriptConsent = async (...args) => window.testConsentCommands.push(args);
        el._roomClient = { sendSignal: (...args) => window.testConsentCommands.push(args) };
        void el._onTxButton();
      }, language);
      const dialog = await page.waitForSelector(inCard('.ca-dialog[role="dialog"]'));
      assert.match(await dialog.evaluate((el) => el.textContent), notice);
      await page.click(inCard('.ca-dialog [data-act="cancel"]'));
      await page.$eval(card, (el) => el._onTranscriptConsent({
        action: 'request', sender_name: 'Testgast',
      }));
      const request = await page.waitForSelector(inCard('#txConsent[role="alertdialog"]'));
      assert.match(await request.evaluate((el) => el.textContent), notice);
      assert.deepEqual(await page.evaluate(() => window.testConsentCommands), []);
      await page.click(inCard('#btnTxYes'));
      assert.equal(await page.$eval(card, (el) => el._txState), 'on');
      assert.equal(await page.$(inCard('.ca-dialog[role="dialog"]')), null);
      const commands = await page.evaluate(() => window.testConsentCommands);
      assert.equal(commands.length, 1);
      assert.equal(commands[0][0], 'TX_CONSENT');
      assert.equal(commands[0][1].action, 'accept');
    } finally {
      await page.close();
    }
  });
}

test('Festnetz-Zustimmung bleibt beim Anruf, für den der Dialog geöffnet wurde', async () => {
  const page = await browser.newPage();
  try {
    await openMock(page, 'light', viewports.desktop, 'transcript-suggestions');
    await page.$eval(card, (el) => {
      const calls = [];
      window.testPhoneCommands = calls;
      const next = { state: 'active', direction: 'in', number: '5550100', started: 1005 };
      el._phone = { call: { ...next, started: 1000 }, config: { save_transcripts: true } };
      window.nextPhoneCall = next;
      el._phoneTranscriber = {
        prime() {},
        async info() { return { available: true }; },
        async start(call) { calls.push({ type: 'start', id: call.transcriptCallId }); },
      };
      el._renderPhoneOverlay = () => {};
      const callWS = el._hass.callWS.bind(el._hass);
      el._hass.callWS = async (msg) => {
        if (!msg.type.startsWith('chatassistant/phone/transcript/')) return callWS(msg);
        calls.push(msg);
        return msg.type.endsWith('/prepare') ? { call_id: `test-${msg.started}` } : { confirmed: true };
      };
      window.testPhoneToggle = el._phoneToggleTranscript();
    });
    await page.waitForSelector(inCard('.ca-dialog [data-act="ok"]'));
    await page.$eval(card, (el) => { el._phone.call = window.nextPhoneCall; });
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.evaluate(() => window.testPhoneToggle);
    assert.deepEqual(await page.evaluate(() => window.testPhoneCommands.map(({ type }) => type)), [
      'chatassistant/phone/transcript/prepare',
    ]);

    await page.$eval(card, (el) => { window.testPhoneToggle = el._phoneToggleTranscript(); });
    await page.waitForSelector(inCard('.ca-dialog [data-act="ok"]'));
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.evaluate(() => window.testPhoneToggle);
    const [, prepare, consent, start] = await page.evaluate(() => window.testPhoneCommands);
    assert.equal(prepare.started, 1005);
    assert.equal(consent.type, 'chatassistant/phone/transcript/consent');
    assert.equal(consent.call_id, 'test-1005');
    assert.deepEqual(start, { type: 'start', id: 'test-1005' });
  } finally {
    await page.close();
  }
});

test('Eigene Stichworte gehen vom Gespräch ins Protokoll und nur in die eigene Auswertung', async () => {
  const page = await browser.newPage();
  const field = inCard('#caTxKeywords');
  const close = () => page.click(inCard('.ca-tx-dialog [data-act="close"]'));
  const evaluate = async (action) => {
    await page.select(inCard('.ca-tx-action'), action);
    await page.click(inCard('.ca-tx-dialog [data-act="ai"]'));
    await page.waitForSelector(inCard('.ca-tx-dialog [data-act="dl-result"]'), { visible: true });
    return page.evaluate((host) => [window.testProcess.at(-1),
      document.querySelector(host).shadowRoot.querySelector('.ca-tx-result-head').textContent], card);
  };
  const open = (file) => page.$eval(card, (el, filename) => el._openTranscript({ transcriptFile: filename, peerName: 'Test' }), file);
  const asUser = (id) => page.$eval(card, (el, user) => { el._hass.user = { ...el._hass.user, id: user }; }, id);
  const file = 'call_1767225600000_0123456789abcdef.txt';
  try {
    await openMock(page, 'dark', viewports.mobile, 'transcript-suggestions');
    await page.$eval(card, (el) => {
      const callWS = el._hass.callWS.bind(el._hass);
      window.testProcess = [];
      window.testCalls = [];
      el._hass.callWS = async (msg) => {
        window.testCalls.push(JSON.stringify(msg));
        if (msg.type !== 'chatassistant/transcript/process') return callWS(msg);
        window.testProcess.push(msg);
        return { text: 'Ergebnis' };
      };
      el._liveTranscriptText = async () => 'Beispiel: Hallo';
      el._callStartTime = 1000;
      el._openLiveTranscript();
    });
    await asUser('anna');
    await page.$eval(card, (el) => el._openLiveTranscript());
    await page.waitForSelector(field, { visible: true });
    assert.match(await page.$eval(inCard('#caTxKeywordsHint'), (el) => el.textContent), /nur auf diesem Gerät.*KI-Assistenten.*Cloud-Dienst/);
    await page.tap(field);
    await page.keyboard.type('mute M');
    assert.equal(await page.evaluate(() => window.testCalls.some((msg) => msg.includes('mute M'))), false);
    const box = await page.$eval(inCard('.ca-tx-dialog'), (el) => [el.scrollWidth <= el.clientWidth, el.querySelector('textarea').offsetHeight >= 44]);
    assert.deepEqual(box, [true, true]);

    // The call ends, the transcript arrives while the window is still open
    await page.$eval(card, (el, filename) => el._attachTranscript({ filename, lines: 1, peer_name: 'Test' }), file);
    await page.keyboard.type('!');
    await close();
    await open(file);
    await page.waitForSelector(field);
    assert.equal(await page.$eval(field, (el) => el.value), 'mute M!');
    const [sent, head] = await evaluate('minutes');
    assert.equal(sent.keywords, 'mute M!');
    assert.equal(sent.filename, file);
    assert.match(head, /mit deinen Stichworten/);
    const [translated, plain] = await evaluate('translate');
    assert.equal('keywords' in translated, false);
    assert.doesNotMatch(plain, /Stichworten/);
    if (process.env.CA_UI_SHOTS) await page.screenshot({ path: join(process.env.CA_UI_SHOTS, 'keywords-dark.png') });
    await close();

    // Another user on the same tablet
    await asUser('ben');
    await open(file);
    await page.waitForSelector(field);
    assert.equal(await page.$eval(field, (el) => el.value), '');
    const [other] = await evaluate('summary');
    assert.equal('keywords' in other, false);
    await close();

    // Deleted transcript: the keywords go as well
    await asUser('anna');
    await page.$eval(card, (el, filename) => { void el._deleteTranscriptItem({ filename, title: 'Test' }); }, file);
    await page.waitForSelector(inCard('.ca-dialog [data-act="ok"]'));
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.waitForFunction(() => localStorage.getItem('chatassistant_tx_keywords_anna') === null);
  } finally {
    await page.close();
  }
});

test('Mitlesen: Zustimmung Dritter ersetzt die eigene in der Konferenz nicht', async (t) => {
  const page = await openMockCall(t, { variant: 'Hauskonferenz' });
  const result = await page.$eval(card, (el) => {
    const { engine } = el._rt;
    const signal = (sender, action) => engine._onSignalingEvent({
      event_type: 'transcript_consent', is_conference: true, sender_id: sender, sender_name: sender, action,
    });
    signal('A', 'request');
    signal('B', 'accept');
    return [el._txState, el._transcription._running, !!el.shadowRoot.querySelector('#btnTxYes')];
  });
  assert.deepEqual(result, ['asked', false, true]);
});

test('Mitlesen: Tastatur, ausdrückliche Zustimmung und Schalter pro Konto', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', viewports.mobile);
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('#setTab-calls'));
  const toggle = inCard('#btnCaptions');
  const pressed = () => page.$eval(toggle, (button) => button.getAttribute('aria-pressed'));
  assert.equal(await pressed(), 'false');
  assert.ok(await page.$eval(toggle, (button) => button.offsetHeight >= 44 && button.offsetWidth >= 44));
  await page.focus(toggle);
  await page.keyboard.press('Enter');
  await page.click(inCard('.ca-dialog [data-act="cancel"]'));
  assert.equal(await pressed(), 'false');
  await page.focus(toggle);
  await page.keyboard.press('Space');
  await page.click(inCard('.ca-dialog [data-act="ok"]'));
  await page.waitForSelector(inCard('#btnCaptions[aria-pressed="true"]'), { visible: true });
  assert.equal(await page.$eval(card, (el) =>
    el._captionsOn.call({ _hass: { user: { id: 'second-demo' } } })), false);
  await page.click(toggle);
  assert.equal(await pressed(), 'false');
});

async function enableMockCaptions(page) {
  await page.$eval(card, (el) => {
    localStorage.setItem(`chatassistant_captions_${el._hass.user.id}`, '1');
    window.requests = [];
    const connection = el._hass.connection;
    const send = connection.sendMessagePromise.bind(connection);
    connection.sendMessagePromise = async (msg) => {
      if (msg.type === 'chatassistant/transcript_consent') {
        window.requests.push([msg.action, msg.analysis_notice]);
        return { delivered: 1 };
      }
      if (msg.type === 'chatassistant/stt/info') throw new Error('offline');
      return send(msg);
    };
  });
}

test('Mitlesen: automatische Anfragen und Zusagen geben keine KI-Auswertung frei', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await page.$eval(card, (el) => el._rt.engine._requestCaptions(0));
  await page.waitForFunction(() => window.requests.length);
  const requests = await page.$eval(card, (el) => {
    const { engine } = el._rt;
    engine._onTranscriptConsent({ action: 'request' });
    engine._onTranscriptConsent({ action: 'request' });
    engine._onTranscriptConsent({ action: 'stop' });
    engine._onTranscriptConsent({ action: 'request' });
    el._answerTxRequest(true);
    return window.requests;
  });
  assert.deepEqual(requests, [['request', false], ['accept', false], ['accept', false], ['accept', true]]);
});

test('Mitlesen: Ausschalten und Ablehnen verhindern die vorgemerkte Anfrage', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  const result = await page.$eval(card, async (el) => {
    const { engine } = el._rt;
    const tick = () => new Promise((resolve) => setTimeout(resolve, 30));
    engine._requestCaptions(0);
    await el._toggleCaptions();
    await tick();
    engine._onTranscriptConsent({ action: 'accept' });
    const running = engine._transcription._running;
    localStorage.setItem(`chatassistant_captions_${el._hass.user.id}`, '1');
    engine._resetTranscriptConsent();
    engine._requestCaptions(0);
    engine._onTranscriptConsent({ action: 'request' });
    el._answerTxRequest(false);
    await tick();
    return [running, engine._txState, window.requests.map(([action]) => action)];
  });
  assert.deepEqual(result, [false, 'off', ['decline']]);
});

test('Mitlesen: Ausschalten zieht eine laufende automatische Anfrage zurück', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await page.$eval(card, (el) => el._rt.engine._requestCaptions(0));
  await page.waitForFunction(() => window.requests.length);
  assert.deepEqual(await page.$eval(card, async (el) => {
    await el._toggleCaptions();
    el._rt.engine._onTranscriptConsent({ action: 'accept' });
    return [el._txState, el._transcription._running, window.requests.map(([action]) => action)];
  }), ['off', false, ['request', 'stop']]);
});

test('Mitlesen: Widerruf in einem anderen Tab und verspätete Zustimmung', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  const other = await page.browserContext().newPage();
  await other.goto(`${origin}/matrix-avatar-test`);
  const key = await page.$eval(card, (el) => {
    window.browserStarts = 0;
    window.SpeechRecognition = class { start() { window.browserStarts++; } abort() {} };
    el._rt.engine._requestCaptions(0);
    return `chatassistant_captions_${el._hass.user.id}`;
  });
  await page.waitForFunction(() => window.requests.length);
  await other.evaluate((key) => localStorage.setItem(key, ''), key);
  await page.waitForFunction(() => window.requests.at(-1)?.[0] === 'stop');
  const result = await page.$eval(card, async (el, key) => {
    const { engine } = el._rt;
    engine._onTranscriptConsent({ action: 'accept' });
    // The consent message can also beat delivery of the storage event.
    localStorage.setItem(key, '1');
    await engine._requestTranscript(true);
    localStorage.removeItem(key);
    engine._onTranscriptConsent({ action: 'request' });
    await new Promise((resolve) => setTimeout(resolve, 0));
    return [engine._txState, engine._transcription._running, window.browserStarts, window.requests.map(([a]) => a)];
  }, key);
  assert.deepEqual(result, ['off', false, 0, ['request', 'stop', 'request', 'stop']]);
});

test('Mitlesen: transcription off auf der sichtbaren Karte verhindert die Anfrage der Engine', async (t) => {
  const page = await openMockCall(t, { captions: true, transcription: 'off' });
  assert.deepEqual(await page.$eval(card, async (el) => {
    const { engine } = el._rt;
    const scheduled = !!engine._captionsTimer;
    engine._requestCaptions(0);
    await new Promise((resolve) => setTimeout(resolve, 30));
    engine._onTranscriptConsent({ action: 'accept' });
    return [el._txAvailable(), engine._txAvailable(), scheduled, window.requests, engine._txState];
  }), [false, false, false, [], 'off']);
});

test('Mitlesen: Auflegen vor Zustimmung schließt den vorbereiteten Audiokontext', async (t) => {
  const page = await openMockCall(t, { captions: true });
  assert.deepEqual(await page.$eval(card, (el) => {
    const { engine } = el._rt;
    const ctx = engine._transcription._primedCtx;
    const before = ctx.state;
    engine._terminateCall(true);
    return [before, ctx.state, engine._transcription._primedCtx];
  }), ['running', 'closed', null]);
});

test('Mitlesen: bei HA-Ausfall bleibt die Browser-Spracherkennung aus', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await page.$eval(card, (el) => {
    window.browserStarts = 0;
    window.SpeechRecognition = class { start() { window.browserStarts++; } abort() {} };
    el._rt.engine._requestCaptions(0);
  });
  await page.waitForFunction(() => window.requests.length);
  await page.$eval(card, (el) => el._rt.engine._onTranscriptConsent({ action: 'accept' }));
  await page.waitForFunction((host) => document.querySelector(host)._transcription.status !== 'idle', {}, card);
  assert.deepEqual(await page.$eval(card, (el) => [el._transcription.status, window.browserStarts]), ['unavailable', 0]);
  assert.deepEqual(await page.$eval(card, (el) => {
    const tx = el._transcription;
    tx.setMuted(true);
    tx.setMuted(false);
    return [tx.mode, tx.status, tx.statusText, window.browserStarts];
  }), ['off', 'unavailable', 'Untertitel nicht verfügbar', 0]);
});

// Half a second of silence as speech output of Home Assistant.
async function mockSpeech(page) {
  await page.$eval(card, (el) => {
    const samples = 8000;
    const bytes = new DataView(new ArrayBuffer(44 + samples * 2));
    const text = (at, value) => [...value].forEach((char, i) => bytes.setUint8(at + i, char.charCodeAt(0)));
    text(0, 'RIFF'); bytes.setUint32(4, 36 + samples * 2, true); text(8, 'WAVEfmt ');
    bytes.setUint32(16, 16, true); bytes.setUint16(20, 1, true); bytes.setUint16(22, 1, true);
    bytes.setUint32(24, 16000, true); bytes.setUint32(28, 32000, true); bytes.setUint16(32, 2, true); bytes.setUint16(34, 16, true);
    text(36, 'data'); bytes.setUint32(40, samples * 2, true);
    const path = '/api/tts_proxy/demo.wav';
    const { fetch } = window;
    window.fetch = (url, ...rest) => (String(url).endsWith(path) ? Promise.resolve(new Response(bytes)) : fetch(url, ...rest));
    window.spokenTexts = [];
    window.speechCache = [];
    el._hass.states['tts.demo'] = { state: 'idle', attributes: {} };
    el._hass.callApi = async (_method, command, body) => {
      if (command !== 'tts_get_url') return {};
      window.spokenTexts.push(body.message);
      window.speechCache.push(body.cache);
      return { path };
    };
  });
}

for (const size of ['desktop', 'mobile']) {
  test(`Anrufe zum Mitlesen: einschalten, Zustimmung, große Untertitel, getippte Antwort (${size})`, async (t) => {
    const page = await openMockCall(t, { mode: size === 'mobile' ? 'audio' : 'video' });
    // Changing to touch emulation would load the page again.
    await page.setViewport({ ...viewports[size], isMobile: false, hasTouch: false });
    const shot = async (name) => process.env.CA_UI_SHOTS
      && page.screenshot({ path: join(process.env.CA_UI_SHOTS, `captions-${name}-${size}.png`) });
    assert.equal(await page.$(inCard('.ca-say')), null);
    await mockSpeech(page);
    await page.$eval(card, (el) => {
      window.consent = [];
      window.texts = [];
      const signaling = el._rt.engine._signaling;
      signaling.sendTranscriptConsent = async (action) => { window.consent.push(action); return { delivered: 1 }; };
      signaling.sendTranscription = async (_to, text, final) => { window.texts.push([text, final]); };
      void el._toggleCaptions();
    });
    await page.waitForSelector(inCard('.ca-dialog [data-act="ok"]'), { visible: true });
    assert.match(await page.$eval(inCard('.ca-dialog'), (el) => el.textContent), /fragt die Karte die anderen automatisch/);
    await page.$eval(inCard('.ca-dialog [data-act="ok"]'), (el) => el.click());
    await page.waitForSelector(inCard('.stage.is-captions .ca-say input'), { visible: true });

    // Asks at once in a running call, and by itself in a new one. Nothing is
    // written before the others agree.
    await page.waitForFunction(() => window.consent.length === 1);
    assert.equal(await page.$eval(card, (el) => Boolean(el._transcription._running)), false);
    await page.$eval(card, (el) => { window.consent.length = 0; el._rt.engine._resetTranscriptConsent(); });
    await page.waitForFunction(() => window.consent.length === 1);
    assert.deepEqual(await page.evaluate(() => window.consent), ['request']);
    assert.equal(await page.$eval(card, (el) => el._txState), 'requested');
    await page.$eval(card, (el) => {
      const { engine } = el._rt;
      engine._transcription.start = async function start() { this._running = true; this.mode = 'ha'; };
      engine._onTranscriptConsent({ action: 'accept', sender_name: 'Demo' });
      engine._transcription.addSubtitle('Demo-Werkstatt', 'Hallo, kannst du mich gut lesen?', true);
      engine._transcription.addSubtitle('Demo-Werkstatt', 'Ich bringe später noch das Werkzeug vorbei.', true);
      el._updateSubtitles();
    });
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot.querySelectorAll('.transcript-line.peer').length === 2, {}, card);
    const fontSize = await page.$eval(inCard('.transcript-line.peer'), (el) => parseFloat(getComputedStyle(el).fontSize));
    assert.ok(fontSize >= 20, `${fontSize}px`);

    // The typed answer goes into the call in place of the microphone and back.
    await page.focus(inCard('.ca-say input'));
    await page.keyboard.type('Ja, danke');
    await page.$eval(card, (el) => el._updateView());
    assert.equal(await page.$eval(inCard('.ca-say input'), (el) => el.value), 'Ja, danke');
    assert.ok(await page.$eval(inCard('.ca-say'), (form) => {
      const notices = form.getRootNode().querySelector('.ca-toasts');
      return !notices?.childElementCount || notices.getBoundingClientRect().bottom <= form.getBoundingClientRect().top;
    }), 'Statusmeldungen lassen das Antwortfeld frei');
    await shot('call');
    await page.evaluate(() => { window.screenShareMock.replacements.length = 0; });
    await page.focus(inCard('.ca-say input'));
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => window.screenShareMock.replacements.filter(({ track }) => track?.kind === 'audio').length === 2);
    const result = await page.evaluate(() => {
      const { rtc, replacements } = window.screenShareMock;
      const [spoken, back] = replacements.map(({ track }) => track);
      const microphone = rtc._localStream.getAudioTracks()[0];
      return { spoken: spoken !== microphone, back: back === microphone, texts: window.texts, said: window.spokenTexts };
    });
    assert.deepEqual(result, { spoken: true, back: true, texts: [['Ja, danke', true]], said: ['Ja, danke'] });

    // Audio paused by the browser or a call that ends: the microphone comes back.
    const broken = await page.$eval(card, async (el) => {
      const { rtc, replacements } = window.screenShareMock;
      const line = () => rtc.spokenLine();
      const spoken = el._rt.engine._spoken;
      const last = () => replacements.at(-1).track === rtc._localStream.getAudioTracks()[0];
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = () => {};
      const paused = await spoken.say(el._hass, 'Pause', line).then(() => 'gesprochen', () => 'abgebrochen');
      const first = last();
      AudioBufferSourceNode.prototype.start = start;
      const ended = spoken.say(el._hass, 'Ende', line).then(() => 'gesprochen', () => 'abgebrochen');
      setTimeout(() => spoken.stop(), 250);
      return [paused, first, await ended, last()];
    });
    assert.deepEqual(broken, ['abgebrochen', true, 'abgebrochen', true]);

    // Without speech output the answer lands in the chat.
    const messages = await page.$eval(card, async (el) => {
      const sent = [];
      el._sendChatMessage = (text) => { sent.push(text); };
      delete el._hass.states['tts.demo'];
      const others = Object.keys(el._hass.states).filter((id) => id.startsWith('tts.'));
      others.forEach((id) => { delete el._hass.states[id]; });
      await el._say('Nur Text');
      return sent;
    });
    assert.deepEqual(messages, ['Nur Text']);
  });
}

async function startMockReply(page) {
  await enableMockCaptions(page);
  await mockSpeech(page);
  await page.$eval(card, (el) => {
    const { engine } = el._rt;
    window.sent = [];
    engine._sendChatMessage = (text) => window.sent.push(text);
    window.screenShareMock.replacements.length = 0;
    window.answer = engine._say('Test');
  });
  await page.waitForFunction(() => window.screenShareMock.replacements.length > 0);
}

test('Mitlesen: Mikrofonwechsel lässt die Antwort zu Ende laufen und stellt das neue Mikrofon her', async (t) => {
  const page = await openMockCall(t, { mode: 'audio' });
  await startMockReply(page);
  const result = await page.evaluate(async () => {
    const { rtc, replacements } = window.screenShareMock;
    const old = rtc._localStream.getAudioTracks()[0];
    const { sender, track } = replacements[0];
    await rtc.switchDevice('audioinput', '');
    const mic = rtc._localStream.getAudioTracks()[0];
    const speaking = sender.track === track;
    await window.answer;
    return [mic !== old, speaking, sender.track === mic, replacements.length, window.sent];
  });
  assert.deepEqual(result, [true, true, true, 2, []]);
});

test('Mitlesen: Besetzt am Festnetz erhält Entwurf, Anfrage und Sprachausgabe der Station', async (t) => {
  const page = await openMockCall(t);
  await startMockReply(page);
  const result = await page.$eval(card, async (el) => {
    const { engine } = el._rt;
    engine._phoneInit();
    engine._requestCaptions(10000);
    const timer = engine._captionsTimer;
    engine._sayDraft = 'Entwurf';
    const listeners = {};
    let status;
    engine._phone._newSession({ originator: 'remote', session: {
      on(event, handler) { listeners[event] = handler; },
      terminate(options) { status = options.status_code; listeners.failed({ cause: 'Busy' }); },
    } });
    await window.answer;
    return [status, engine._call.state, engine._sayDraft, !!timer && timer === engine._captionsTimer, window.sent];
  });
  assert.deepEqual(result, [486, 'connected', 'Entwurf', true, []]);
});

test('Mitlesen: vier getippte Antworten bleiben zwei Minuten und ohne Zustimmung lokal', async (t) => {
  const page = await openMockCall(t);
  const lines = await page.$eval(card, (el) => {
    const tx = el._transcription;
    tx.keepLong = true;
    const sent = [];
    tx._onLocal = text => sent.push(text);
    for (let i = 1; i <= 5; i++) tx.typed(String(i));
    window.uiClockOffset = 119999;
    tx._expire();
    const visible = tx._lines.map(line => line.text);
    window.uiClockOffset = 120000;
    tx._expire();
    return [visible, tx._lines.length, sent, tx.log];
  });
  assert.deepEqual(lines, [['2', '3', '4', '5'], 0, [], []]);
});

test('Anrufe zum Mitlesen: Untertitel und Antwortfeld in der Konferenz', async (t) => {
  const page = await openMockCall(t, { variant: 'Hauskonferenz' });
  await page.$eval(card, (el) => {
    localStorage.setItem(`chatassistant_captions_${el._hass.user.id}`, '1');
    const { engine } = el._rt;
    engine._transcription.keepLong = true;
    engine._transcription._running = true;
    engine._txState = 'on';
    engine._transcription.addSubtitle('Demo-Werkstatt', 'Können mich alle lesen?', true);
    el._updateView();
  });
  await page.waitForSelector(inCard('.conference-stage.is-captions .ca-say input'), { visible: true });
  const overlap = await page.$eval(card, (el) => {
    const box = (selector) => el.shadowRoot.querySelector(selector).getBoundingClientRect();
    return box('#btnTxLog').bottom > box('.subtitles-box').top
      || box('.subtitles-box').bottom > box('.ca-say').top || box('.ca-say').bottom > box('.action-bar').top;
  });
  assert.equal(overlap, false);
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: join(process.env.CA_UI_SHOTS, 'captions-conference.png') });
});

test('Anrufe zum Mitlesen: langsames Lichtsignal nur solange es klingelt', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile);
  const flash = () => page.evaluate(() => {
    const el = document.querySelector('.ca-ring-flash');
    return el && { duration: el.getAnimations()[0]?.effect.getTiming().duration || 0, clicks: getComputedStyle(el).pointerEvents };
  });
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'no-preference' }]);
  const ring = () => page.$eval(card, (el) => { el._rt.engine._initModules(); el._rt.engine._playIncomingRing('call'); });
  await ring();
  assert.equal(await flash(), null);
  await page.$eval(card, (el) => localStorage.setItem(`chatassistant_captions_${el._hass.user.id}`, '1'));
  await ring();
  assert.deepEqual(await flash(), { duration: 1600, clicks: 'none' });
  await page.$eval(card, (el) => el._audioSynth.stop());
  assert.equal(await flash(), null);
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
  await ring();
  assert.deepEqual(await flash(), { duration: 0, clicks: 'none' });
  await page.$eval(card, (el) => el._audioSynth.stop());
});

test('Mitlesen: erneute Anmeldung beendet ein verpasstes Klingeln', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile);
  await enableMockCaptions(page);
  const result = await page.$eval(card, async (el) => {
    const { engine } = el._rt;
    const caller = 'ui_demo_workshop';
    engine._onSignalingEvent({ event_type: 'incoming_call', caller_id: caller, call_mode: 'audio', sdp: {} });
    const connection = el._hass.connection;
    const send = connection.sendMessagePromise.bind(connection);
    let inCall = true;
    connection.sendMessagePromise = async (msg) => {
      const result = await send(msg);
      if (msg.type === 'chatassistant/register') result.in_call = inCall;
      return result;
    };
    const reconnect = async () => {
      connection.dispatchEvent(new Event('ready'));
      await engine._signaling.init();
      return [engine._call?.state || null, !!engine._pendingOffer, !!document.querySelector('.ca-ring-flash')];
    };
    const ringing = await reconnect();
    inCall = false;
    return [ringing, await reconnect()];
  });
  assert.deepEqual(result, [['ringing', true, true], [null, false, false]]);
});

test('Mitlesen: Rechteentzug beendet Raumgespräch und Sprachausgabe', async (t) => {
  const page = await openMockCall(t, { variant: 'Raum' });
  await enableMockCaptions(page);
  await mockSpeech(page);
  const result = await page.$eval(card, async (el) => {
    const { engine } = el._rt;
    engine._hass.user.is_admin = false;
    el._rt.setAreas(['calls', 'chat']);
    const visible = () => !!el.shadowRoot.querySelector('[data-say]');
    const before = visible();
    window.screenShareMock.replacements.length = 0;
    const queued = el._say('Eins');
    engine._onSignalingEvent({ event_type: 'access_updated', areas: ['chat'] });
    await Promise.all([queued, el._say('Zwei')]);
    return [before, engine._may('calls'), !!engine._call, visible(), window.spokenTexts, window.screenShareMock.replacements.length];
  });
  assert.deepEqual(result, [true, false, false, false, [], 0]);
});

for (const mode of ['ha', 'off']) {
  test(`Mitlesen: kein zusätzlicher Protokolleintrag im Konferenzchat (${mode})`, async (t) => {
    const page = await openMockCall(t, { variant: 'Hauskonferenz' });
    await enableMockCaptions(page);
    const result = await page.$eval(card, async (el, mode) => {
      const { engine } = el._rt;
      const sent = [];
      const connection = el._hass.connection;
      const send = connection.sendMessagePromise.bind(connection);
      connection.sendMessagePromise = async (msg) => {
        if (msg.type === 'chatassistant/stt/info') return { available: true, call_mode: mode };
        if (['chatassistant/transcription', 'chatassistant/chat_message'].includes(msg.type)) {
          sent.push([msg.type, msg.text]);
          return {};
        }
        return send(msg);
      };
      for (const id of Object.keys(el._hass.states)) if (id.startsWith('tts.')) delete el._hass.states[id];
      await el._say('Vorher');
      engine._onTranscriptConsent({ action: 'request' });
      el._answerTxRequest(true);
      await new Promise((resolve) => setTimeout(resolve, 50));
      await el._say('Nachher');
      return sent;
    }, mode);
    assert.deepEqual(result, mode === 'ha' ? [['chatassistant/transcription', 'Nachher']] : []);
  });
}

for (const variant of ['recvonly', 'no packets', 'sendrecv']) {
  test(`Mitlesen: Festnetzansage über lokales WebRTC / ${variant}`, async (t) => {
    const page = await openMockCall(t, { variant, mode: 'audio' });
    await enableMockCaptions(page);
    await mockSpeech(page);
    const direction = await page.$eval(card, (el, variant) => {
      // Reuse the two connected local peers as the SIP media leg.
      const { engine } = el._rt;
      const { pc } = engine._webrtc._peers.get('p2p_default');
      const channel = pc.getTransceivers().find((item) => item.sender.track?.kind === 'audio');
      if (variant === 'no packets') {
        channel.sender.getStats = async () => new Map([
          ['audio', { type: 'outbound-rtp', kind: 'audio', packetsSent: 42 }],
        ]);
      }
      engine._call = null;
      engine._updateView();
      engine._phoneInit();
      const phone = engine._phone;
      phone.call = { state: 'active', direction: 'in', answered: Date.now() };
      phone._session = { connection: pc };
      phone._remoteStream = new MediaStream([channel.receiver.track]);
      engine._onPhoneCall(phone.call);
      const tx = engine._phoneTranscriber;
      tx.info = tx._remote._loadInfo = async () => ({ available: true });
      return channel.currentDirection;
    }, variant);
    assert.equal(direction, variant === 'recvonly' ? 'recvonly' : 'sendrecv');
    await page.click(inCard('#phRead'));
    await page.waitForSelector(inCard('.ca-dialog-pre'), { visible: true });
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.waitForFunction((host) => {
      const el = document.querySelector(host);
      return el._phoneTranscriber.active || el.shadowRoot.querySelector('.ca-dialog')?.textContent.includes('Ansage nicht möglich');
    }, {}, card);
    const sent = variant === 'sendrecv';
    assert.deepEqual(await page.$eval(card, (el) => {
      const tx = el._phoneTranscriber;
      return [tx.active, tx._remote._running];
    }), [sent, sent]);
    if (!sent) {
      await page.click(inCard('.ca-dialog [data-act="ok"]'));
      await page.waitForFunction((host) => document.querySelector(host)._phoneTranscriber.active, {}, card);
    }
  });
}

test('Mitlesen: kurzes Halten unterbricht die Festnetzansage', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile);
  await enableMockCaptions(page);
  await mockSpeech(page);
  await page.$eval(card, (el) => {
    const { engine } = el._rt;
    engine._phoneInit();
    const phone = engine._phone;
    phone.call = { state: 'active', direction: 'in', answered: Date.now(), held: false, muted: false };
    const mic = { kind: 'audio', enabled: true };
    const sender = {
      track: mic,
      getStats: async () => new Map(),
      async replaceTrack(track) {
        this.track = track;
        if (track === mic) return;
        setTimeout(() => {
          phone.toggleHold();
          window.held = !track.enabled;
          phone.toggleHold();
          window.resumed = track.enabled;
        }, 250);
      },
    };
    phone._session = {
      hold: () => false, unhold: () => false,
      connection: {
        connectionState: 'connected', getSenders: () => [sender], getReceivers: () => [],
        getTransceivers: () => [{ sender, currentDirection: 'sendrecv' }],
      },
    };
    phone.audioStreams = () => ({});
    engine._onPhoneCall(phone.call);
    engine._phoneTranscriber.info = async () => ({ available: true });
  });
  await page.click(inCard('#phRead'));
  await page.waitForSelector(inCard('.ca-dialog-pre'), { visible: true });
  await page.click(inCard('.ca-dialog [data-act="ok"]'));
  await page.waitForFunction((host) => {
    const el = document.querySelector(host);
    return el._phoneTranscriber.active || el.shadowRoot.querySelector('.ca-dialog')?.textContent.includes('Ansage nicht möglich');
  }, {}, card);
  assert.deepEqual(await page.$eval(card, (el) => [window.held, window.resumed, el._phoneTranscriber.active]), [true, true, false]);
});

async function openPhoneCaptions(t, available = true) {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile);
  await enableMockCaptions(page);
  await page.$eval(card, async (el, available) => {
    const { engine } = el._rt;
    const call = { state: 'active', direction: 'in', answered: Date.now() };
    const remote = new AudioContext().createMediaStreamDestination().stream;
    engine._phone = { call, config: {}, audioStreams: () => ({ remote }) };
    engine._onPhoneCall(call);
    const tx = engine._phoneTranscriber;
    tx.info = async () => ({ available: true });
    tx._remote._loadInfo = async () => ({ available });
    await tx.start(call, engine._phone, { captionsOnly: true });
  }, available);
  await page.waitForFunction((host) => document.querySelector(host)._phoneTranscriber._remote.status !== 'idle', {}, card);
  return page;
}

test('Mitlesen: Rechteentzug entfernt das sichtbare Festnetz-Overlay auch ohne SIP-Endereignis', async (t) => {
  const page = await openPhoneCaptions(t);
  assert.deepEqual(await page.$eval(card, (el) => {
    const { engine } = el._rt;
    engine._hass.user.is_admin = false;
    el._rt.setAreas(['phone', 'calls']);
    engine._phone.stop = () => {};
    engine._phoneTranscriber._record('Gegenstelle', 'Test', true);
    const visible = () => el.shadowRoot.querySelector('#phCaptions')?.textContent.includes('Test') || false;
    const before = visible();
    el._rt.setAreas(['calls']);
    return [before, visible(), engine._phoneTranscriber.active, engine._phoneTranscriber.lines];
  }), [true, false, false, 0]);
});

test('Mitlesen: ein verlorenes STT-Ergebnis blockiert nach Wiederverbindung keine weiteren Zeilen', async (t) => {
  const page = await openPhoneCaptions(t);
  const result = await page.$eval(card, (el) => {
    const { engine } = el._rt;
    const tx = engine._phoneTranscriber;
    const remote = tx._remote;
    const segment = () => {
      const item = new window.ChatAssistantStt.CaSttSegment(remote, ++remote._seq);
      remote._segments.add(item);
      return item;
    };
    const lost = segment();
    lost.end();
    segment()._onEvent({ type: 'result', text: 'Zwei' });
    const before = tx.lines;
    engine._onSignalingEvent({ event_type: 'signaling_resumed' });
    lost._onEvent({ type: 'result', text: 'Alt' });
    segment()._onEvent({ type: 'result', text: 'Drei' });
    return [before, tx.recent(4).map((line) => line.text), remote._segments.size, remote._results.size];
  });
  assert.deepEqual(result, [0, ['Zwei', 'Drei'], 0, 0]);
});

test('Mitlesen: Ausschalten während der STT-Abfrage verhindert einen verspäteten Start', async (t) => {
  const page = await openPhoneCaptions(t);
  const state = await page.$eval(card, async (el) => {
    const tx = el._phoneTranscriber;
    let resume;
    tx.info = () => new Promise((resolve) => { resume = resolve; });
    const pending = tx.start(el._phone.call, el._phone, { captionsOnly: true });
    await el._toggleCaptions();
    resume({ available: true });
    await pending;
    return [tx.active, tx._remote._running, !!el.shadowRoot.querySelector('#phRead')];
  });
  assert.deepEqual(state, [false, false, false]);
});

test('Mitlesen: Festnetztext hinterlässt nach dem Auflegen keinen Verlauf', async (t) => {
  const page = await openPhoneCaptions(t);
  const result = await page.$eval(card, (el) => {
    const { engine } = el._rt;
    const tx = engine._phoneTranscriber;
    for (let seq = 1; seq <= 5; seq++) tx._remote._segmentResult({ seq }, String(seq));
    const before = tx.recent(5).map((line) => line.text);
    const ended = engine._phone.call;
    engine._phone.call = null;
    engine._onPhoneCall(null, ended);
    return [before, tx.lines, tx._remote.log, tx._remote._lines];
  });
  assert.deepEqual(result, [['2', '3', '4', '5'], 0, [], []]);
});

test('Mitlesen: offene Sätze beim Auflegen bleiben aus dem nächsten Telefonat heraus', async (t) => {
  const page = await openPhoneCaptions(t);
  const result = await page.$eval(card, async (el) => {
    const { engine } = el._rt;
    const tx = engine._phoneTranscriber;
    const remote = tx._remote;
    const segment = () => {
      const item = new window.ChatAssistantStt.CaSttSegment(remote, ++remote._seq);
      remote._segments.add(item);
      return item;
    };
    const pending = segment();
    const ended = engine._phone.call;
    engine._phone.call = null;
    engine._onPhoneCall(null, ended);
    engine._phone.call = { ...ended };
    engine._onPhoneCall(engine._phone.call);
    await tx.start(engine._phone.call, engine._phone, { captionsOnly: true });
    pending._onEvent({ type: 'result', text: 'Alt' });
    segment()._onEvent({ type: 'result', text: 'Neu' });
    return tx.recent(4).map((line) => line.text);
  });
  assert.deepEqual(result, ['Neu']);
});

test('Mitlesen: Ausfall der Festnetz-Spracherkennung ist sichtbar', async (t) => {
  const page = await openPhoneCaptions(t, false);
  assert.match(await page.$eval(inCard('#phCaptions'), (el) => el.textContent), /Untertitel nicht verfügbar/);
});

test('Mitlesen: Antworten werden ohne TTS-Dateicache angefordert', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await mockSpeech(page);
  assert.deepEqual(await page.$eval(card, async (el) => {
    await el._say('Test');
    return window.speechCache;
  }), [false]);
});

test('Mitlesen: bei angehaltener Audioausgabe kommt das Mikrofon sofort zurück', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await mockSpeech(page);
  const result = await page.$eval(card, async (el) => {
    const spoken = new window.ChatAssistantStt.CaSpokenReply();
    spoken.prime();
    const tracks = [];
    const line = () => [{
      sender: { replaceTrack: async () => {
        tracks.push('spoken');
        setTimeout(() => spoken._ctx.suspend(), 50);
      } },
      restore: async () => tracks.push('mic'),
    }];
    const complete = await spoken.say(el._hass, 'Test', line).then(() => true, () => false);
    spoken.stop();
    return [complete, tracks];
  });
  assert.deepEqual(result, [false, ['spoken', 'mic']]);
});

test('Mitlesen: Auflegen verwirft wartende Antworten vor der Sprachausgabe', async (t) => {
  const page = await openMockCall(t);
  await enableMockCaptions(page);
  await mockSpeech(page);
  const sent = await page.$eval(card, async (el) => {
    const jobs = [el._say('Eins'), el._say('Zwei')];
    await Promise.resolve();
    el._rt.engine._terminateCall();
    await Promise.all(jobs);
    return window.spokenTexts;
  });
  assert.deepEqual(sent, ['Eins']);
});

test('Festnetz mitlesen: erst Ansage, dann nur die Gegenseite, nichts wird gespeichert', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile);
  await mockSpeech(page);
  await page.$eval(card, (el) => {
    localStorage.setItem(`chatassistant_captions_${el._hass.user.id}`, '1');
    const { engine } = el._rt;
    window.tracks = [];
    const microphone = { enabled: true };
    let packetsSent = 0;
    const sender = {
      track: microphone,
      getStats: async () => new Map([['audio', { type: 'outbound-rtp', kind: 'audio', packetsSent: ++packetsSent }]]),
      async replaceTrack(track) {
        this.track = track;
        window.tracks.push(track === microphone ? 'mic' : 'spoken');
      },
    };
    const pc = { connectionState: 'connected', getTransceivers: () => [{ sender, currentDirection: 'sendrecv' }] };
    window.testCall = { state: 'active', direction: 'in', number: '5550100', started: Date.now(), answered: Date.now(), muted: true };
    window.microphone = microphone;
    window.saved = [];
    engine._savePhoneTranscript = (...args) => window.saved.push(args);
    engine._phone = {
      call: window.testCall, config: { save_transcripts: false },
      audioStreams: () => ({}),
      spokenLine: () => [{ pc, sender, restore: async () => { microphone.enabled = !window.testCall.muted; await sender.replaceTrack(microphone); } }],
    };
    engine._initPhoneTranscriber();
    engine._phoneTranscriber.info = async () => ({ available: true, call_mode: 'auto', engine_name: 'Demo-STT' });
    engine._renderPhoneOverlay();
  });
  await page.waitForSelector(inCard('#phRead'), { visible: true });
  await page.click(inCard('#phRead'));
  await page.waitForSelector(inCard('.ca-dialog-pre'), { visible: true });
  assert.equal(await page.$eval(card, (el) => el._phoneTranscriber.active), false);
  await page.click(inCard('.ca-dialog [data-act="ok"]'));
  await page.waitForFunction((host) => document.querySelector(host)._phoneTranscriber.active, {}, card);
  assert.deepEqual(await page.evaluate(() => [window.tracks, window.microphone.enabled]), [['spoken', 'mic'], false]);
  assert.match((await page.evaluate(() => window.spokenTexts))[0], /lese mit.*nicht gespeichert/);

  await page.focus(inCard('.ph-card .ca-say input'));
  await page.keyboard.type('Moment');
  await page.$eval(card, (el) => {
    const remote = { getAudioTracks: () => [{}] };
    const transcriber = el._phoneTranscriber;
    const started = [];
    transcriber._local.start = async () => { started.push('local'); };
    transcriber._remote.start = async () => { started.push('remote'); };
    transcriber.setStreams({ local: remote, remote });
    window.started = started;
    transcriber._record('Gegenstelle', 'Guten Tag, hier ist die Praxis.', true);
  });
  assert.deepEqual(await page.evaluate(() => window.started), ['remote']);
  await page.waitForFunction((host) => document.querySelector(host).shadowRoot.getElementById('phCaptions').textContent.includes('Praxis'), {}, card);
  // New text does not take the typed answer away.
  assert.equal(await page.$eval(inCard('.ph-card .ca-say input'), (el) => el.value === 'Moment' && el.getRootNode().activeElement === el), true);
  assert.equal(await page.$eval(inCard('.ph-card'), (el) => el.getBoundingClientRect().right <= innerWidth && el.scrollWidth <= el.clientWidth), true);
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: join(process.env.CA_UI_SHOTS, 'captions-phone.png') });
  await page.$eval(card, (el) => {
    const { engine } = el._rt;
    const ended = { ...window.testCall };
    engine._phone.call = null;
    engine._onPhoneCall(null, ended);
  });
  assert.deepEqual(await page.evaluate(() => window.saved), []);
  assert.equal(await page.$eval(card, (el) => el._phoneTranscriber.lines), 0);
});

test('Festnetz mitlesen: ohne hörbare Ansage wird nichts mitgelesen', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', viewports.mobile);
  await mockSpeech(page);
  await page.$eval(card, (el) => {
    localStorage.setItem(`chatassistant_captions_${el._hass.user.id}`, '1');
    const { engine } = el._rt;
    const call = { state: 'active', direction: 'in', number: '5550100', started: Date.now(), answered: Date.now() };
    // Put on hold while the announcement runs: it stays silent.
    const sender = { replaceTrack: async (track) => { if (track) track.enabled = false; } };
    engine._phone = {
      call, config: {}, audioStreams: () => ({}),
      spokenLine: () => [{ sender, restore: async () => {} }],
    };
    engine._initPhoneTranscriber();
    engine._phoneTranscriber.info = async () => ({ available: true, call_mode: 'auto', engine_name: 'Demo-STT' });
    engine._renderPhoneOverlay();
  });
  await page.waitForSelector(inCard('#phRead'), { visible: true });
  await page.click(inCard('#phRead'));
  await page.waitForSelector(inCard('.ca-dialog-pre'), { visible: true });
  await page.click(inCard('.ca-dialog [data-act="ok"]'));
  await page.waitForFunction((host) => document.querySelector(host).shadowRoot.querySelector('.ca-dialog')
    ?.textContent.includes('Ansage nicht möglich'), {}, card);
  assert.equal(await page.$eval(card, (el) => el._phoneTranscriber.active), false);
  await page.click(inCard('.ca-dialog [data-act="cancel"]'));
  await page.waitForSelector(inCard('.ca-dialog'), { hidden: true });
  assert.equal(await page.$eval(card, (el) => el._phoneTranscriber.active), false);
});

test('Stichworte im Telefonat landen beim Telefonprotokoll, auch nach dem Auflegen', async () => {
  const page = await browser.newPage();
  const stored = () => page.evaluate(() => JSON.parse(localStorage.getItem('chatassistant_tx_keywords_anna') || '{}'));
  const write = async (text) => {
    const area = await page.waitForSelector(inCard('.ca-dialog textarea'));
    await area.type(text);
  };
  try {
    await openMock(page, 'light', viewports.mobile, 'transcript-suggestions');
    await page.$eval(card, (el) => {
      el._hass.user = { ...el._hass.user, id: 'anna' };
      el._loadTranscripts = () => {};
      const callWS = el._hass.callWS.bind(el._hass);
      el._hass.callWS = async (msg) => (msg.type === 'chatassistant/phone/transcript/save' ? { saved: true, filename: 'phone.txt' } : callWS(msg));
      window.testCall = { state: 'active', direction: 'in', number: '5550100', started: 1000 };
      el._phone = { call: window.testCall, config: { save_transcripts: true } };
      void el._phoneKeywords();
    });
    await write('Angebot');
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.waitForFunction(() => window.testCall.keywords === 'Angebot');
    assert.deepEqual(await stored(), {});
    await page.$eval(card, (el) => { void el._phoneKeywords(); });
    await write(' bis Freitag');
    await page.$eval(card, (el) => el._savePhoneTranscript(window.testCall, [{ text: 'Hallo' }]));
    assert.equal((await stored())['phone.txt'].text, 'Angebot');
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.waitForFunction(() => localStorage.getItem('chatassistant_tx_keywords_anna')?.includes('Angebot bis Freitag'));
    // Cancel keeps what was there
    await page.$eval(card, (el) => { void el._phoneKeywords(); });
    await write('x');
    await page.click(inCard('.ca-dialog [data-act="cancel"]'));
    assert.equal((await stored())['phone.txt'].text, 'Angebot bis Freitag');
  } finally {
    await page.close();
  }
});

test('friend QR image without BarcodeDetector and prefilled invitation link', async () => {
  const page = await browser.newPage();
  try {
    await page.evaluateOnNewDocument(() => { delete window.BarcodeDetector; });
    await page.setViewport(viewports.mobile);
    await page.goto(origin);
    await waitForStart(page);
    await page.$eval(card, (el) => { el._addFriend(); });
    const ok = inCard('.ca-dialog [data-act="ok"]');
    await page.select(inCard('.ca-dialog select'), 'scan');
    await page.click(ok);
    const input = await page.waitForSelector(inCard('.ca-dialog input[type="file"]'));
    await input.uploadFile(join(import.meta.dirname, 'camera-poster.png'));
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot
      .querySelector('.ca-dialog [role="status"]')?.textContent.includes('Kein Einladungs-QR-Code'), {}, card);
    await input.uploadFile(join(import.meta.dirname, 'friend-qr.png'));
    await waitForCard(page, '.ca-dialog select');
    await page.click(ok);
    await waitForCard(page, '.ca-dialog input[placeholder*="PIN"]');
    await page.keyboard.press('Escape');
    await page.evaluate(() => { location.hash = 'ca_invite=CAF1.demo'; });
    const selector = '.ca-dialog[aria-label="Einladung annehmen"] input';
    await waitForCard(page, selector);
    const field = await page.$(inCard(selector));
    assert.equal(await field.evaluate((el) => el.value), 'CAF1.demo');
    assert.equal(new URL(page.url()).hash, '');
  } finally {
    await page.close();
  }
});

test('friend invitation scrolls on a phone and copying keeps code and PIN open', async () => {
  const page = await browser.newPage();
  try {
    await page.setViewport({ ...viewports.mobile, height: 560 });
    await page.goto(origin);
    await waitForStart(page);
    await page.$eval(card, (el) => {
      const real = el._hass.callWS.bind(el._hass);
      el._hass.callWS = async (msg) => (msg.type === 'chatassistant/friends/invite'
        ? { code: `CAF2.${'a1B2'.repeat(120)}`, pin: '123456789012', qr: 'data:image/svg+xml,'
          + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600"/>') }
        : real(msg));
      window.copied = [];
      Object.defineProperty(navigator, 'clipboard', { configurable: true,
        value: { writeText: async (text) => { window.copied.push(text); } } });
      el._addFriend();
    });
    const ok = inCard('.ca-dialog [data-act="ok"]');
    await page.click(ok);
    await waitForCard(page, '.ca-dialog select option[value="shared"]');
    await page.click(ok);
    await waitForCard(page, '.ca-invite-share');
    const box = await (await page.$(inCard('.ca-dialog'))).evaluate((el) => {
      const rect = el.getBoundingClientRect();
      return { top: rect.top, bottom: rect.bottom, scrolls: el.scrollHeight > el.clientHeight, height: window.innerHeight };
    });
    assert.ok(box.top >= 0 && box.bottom <= box.height, JSON.stringify(box));
    assert.ok(box.scrolls, JSON.stringify(box));
    for (const button of await page.$$(inCard('.ca-invite-share button'))) await button.click();
    assert.deepEqual(await page.evaluate(() => window.copied.map((text) => text.slice(0, 5))), ['CAF2.', '12345']);
    await page.click(ok); // scrolled into view by the click itself
    await page.waitForFunction((host) => !document.querySelector(host).shadowRoot.querySelector('.ca-dialog'), {}, card);
  } finally {
    await page.close();
  }
});

test('friend QR link on page load and local camera fallback', async () => {
  const page = await browser.newPage();
  try {
    await page.evaluateOnNewDocument(() => { delete window.BarcodeDetector; });
    await page.goto(origin + '/#ca_invite=CAF2.demo');
    await waitForStart(page);
    const selector = '.ca-dialog[aria-label="Einladung annehmen"] input';
    await waitForCard(page, selector);
    const field = await page.$(inCard(selector));
    assert.equal(await field.evaluate((el) => el.value), 'CAF2.demo');
    await page.click(inCard('.ca-dialog [data-act="cancel"]'));
    await page.evaluate(async () => {
      const img = new Image();
      img.src = '/assets/friend-qr.png';
      await img.decode();
      navigator.mediaDevices.getUserMedia = async () => {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = img.width;
        const stream = canvas.captureStream(5);
        const timer = setInterval(() => {
          if (stream.active) canvas.getContext('2d').drawImage(img, 0, 0);
          else clearInterval(timer);
        }, 200);
        window.qrTrack = stream.getVideoTracks()[0];
        return stream;
      };
    });
    await page.$eval(card, (el) => { el._addFriend(); });
    await page.select(inCard('.ca-dialog select'), 'scan');
    await page.click(inCard('.ca-dialog [data-act="ok"]'));
    await page.click(inCard('.ca-dialog [data-act="camera"]'));
    await waitForCard(page, '.ca-dialog select');
    assert.equal(await page.evaluate(() => window.qrTrack.readyState), 'ended');
  } finally {
    await page.close();
  }
});

for (const [size, viewport] of Object.entries(viewports)) {
  test(`Kopieren im Nachrichtenmenü / ${size}`, async (t) => {
    const page = await openMessengerChat(t, 'telegram', 'light', viewport, 'deletions');
    await mockVoiceMessage(page);
    const trigger = inMessenger('.msg.out .msg-actions');
    const copy = inMessenger('.msg-menu [data-act="copy"]');
    const activate = (selector) => viewport.hasTouch ? page.tap(selector) : page.click(selector);
    await activate(trigger);
    assert.equal(await page.$(copy), null);
    await page.keyboard.press('Escape');
    await page.evaluate(() => {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true, value: { writeText: async (text) => { window.copied = text; } },
      });
    });
    const check = async (message, expected) => {
      await page.$eval(trigger, (el, data) => {
        const chat = el.getRootNode().host;
        chat._messages[1] = { ...chat._messages[1], ...data };
        if (data.transcript) chat._hiddenTranscripts.add(chat._messages[1]);
        chat._renderMessages(true);
        window.copied = null;
      }, message);
      await activate(trigger);
      assert.equal(await page.$eval(copy, (el) => el.textContent.trim()), 'Kopieren');
      await activate(copy);
      const toast = await page.waitForSelector(inMessenger('.ca-toast.info span'), { visible: true });
      assert.equal(await toast.evaluate((el) => el.textContent), 'Kopiert');
      assert.equal(await page.evaluate(() => window.copied), expected);
      assert.ok(await page.$eval(trigger, (el) => el.getRootNode().activeElement === el));
      await page.click(inMessenger('.ca-toast.info button'));
    };
    const text = '  Erste Zeile\n\n' + 'Weiter 📝 '.repeat(60) + '\nEnde  ';
    await check({ media: null, text }, text);
    await check({ media: 'photo', text: 'Am See' }, 'Am See');
    await check({ text: '', link: { url: 'https://example.org/bild' } }, 'https://example.org/bild');
    await page.evaluate(() => {
      Object.defineProperty(navigator, 'clipboard', { value: undefined });
      document.addEventListener('copy', (event) => {
        event.preventDefault();
        window.copied = window.getSelection().toString();
      }, { once: true });
    });
    await check({ media: 'voice', link: null, text: 'Audio', transcript: 'Bin\ngleich da.' },
      'Bin\ngleich da.');
    assert.equal(await page.$('body > textarea'), null);
    await page.evaluate(() => { document.execCommand = () => false; });
    await activate(trigger);
    await activate(copy);
    await page.waitForSelector(inMessenger('.ca-toast.error'), { visible: true });
    assert.equal(await page.$(inMessenger('.ca-toast.info')), null);
  });

  test(`Nachrichtenmenü für Sprachnachrichten / ${size}`, async (t) => {
    const page = await openMessengerChat(t, 'telegram', 'light', viewport, 'deletions');
    await mockVoiceMessage(page);
    const trigger = inMessenger('.msg.out .msg-actions');
    const menu = inMessenger('.msg-menu');
    const transcript = inMessenger('.msg.out .transcript');
    const open = async () => {
      if (viewport.hasTouch) await page.tap(trigger);
      else {
        await page.focus(trigger);
        await page.keyboard.press('Space');
      }
      await page.waitForSelector(menu, { visible: true });
    };
    const choose = async (act) => {
      const selector = `${menu} [data-act="${act}"]`;
      if (viewport.hasTouch) await page.tap(selector);
      else {
        await page.focus(selector);
        await page.keyboard.press('Enter');
      }
    };
    assert.deepEqual(await page.$$eval(inMessenger('.msg.out button'), (buttons) =>
      buttons.map((el) => el.className)), ['play', 'msg-actions']);
    assert.ok(await page.$eval(trigger, (el) => {
      const r = el.getBoundingClientRect();
      return r.width >= 44 && r.height >= 44 && r.right <= el.closest('.msg').getBoundingClientRect().left
        && el.getAttribute('aria-label') === 'Nachrichtenmenü';
    }));
    await open();
    assert.ok(await page.$$eval(`${menu} button`, (buttons) =>
      buttons.every((el) => el.offsetWidth >= 44 && el.offsetHeight >= 44)));
    await page.keyboard.press('Escape');
    assert.ok(await page.$eval(trigger, (el) => el.getRootNode().activeElement === el
      && el.getAttribute('aria-expanded') === 'false'));
    await page.$eval(trigger, (el) => {
      const chat = el.getRootNode().host;
      const hass = chat._hass;
      window.attempts = 0;
      chat._hass = { ...hass, callWS: async (req) => {
        if (req.type !== 'chatassistant/messenger/transcribe') return hass.callWS(req);
        if (++window.attempts === 1) throw new Error('test');
        return { text: 'In zehn Minuten.' };
      } };
    });
    await open();
    await choose('transcript');
    await page.waitForSelector(transcript + '.error');
    await open();
    assert.equal(await page.$eval(menu + ' [data-act="transcript"]', (el) => el.textContent.trim()),
      'Transkription erneut versuchen');
    await choose('transcript');
    for (const visible of [true, false]) {
      if (visible) assert.equal(await page.$eval(transcript, (el) => el.textContent.trim()), 'In zehn Minuten.');
      else assert.equal(await page.$(transcript), null);
      await open();
      await choose('transcript');
    }
    await page.waitForSelector(transcript, { visible: true });
    assert.equal(await page.evaluate(() => window.attempts), 2);
    await open();
    await choose('arrival');
    await page.waitForFunction(() => window.uiMock.xploraCalls.some((req) => req.type === 'chatassistant/xplora/threads'));
    await page.$eval(trigger, (el) => {
      const chat = el.getRootNode().host;
      chat._hass = { ...chat._hass, user: { is_admin: false } };
      chat._open.kind = 'channel';
    });
    await open();
    assert.equal(await page.$(menu + ' [data-act="arrival"], .msg-menu [data-act="reply"]'), null);
  });

  test(`Telegram-Fotoalbum über Seitengrenze / ${size}`, async (t) => {
    const page = await openMessengerChat(t, 'telegram', 'light', viewport, 'deletions');
    const own = await page.waitForSelector(inMessenger('.msg[data-id="own"]'));
    const ids = () => page.$$eval(inMessenger('.album .msg'), (rows) => rows.map((row) => row.dataset.id));
    const reply = inMessenger('.msg[data-id="3"] .msg-actions');
    await own.evaluate(async (row) => {
      const chat = row.getRootNode().host;
      const photo = (id, album_id = 'series') => ({
        module: 'telegram', chat_id: chat._open.id, id, sort: id, text: '', out: true,
        album_id, media: 'photo', delete_allowed: true,
      });
      chat._signedMedia = async () => '/assets/camera-poster.png';
      chat._messages = [photo(3)];
      chat._noMore = false;
      chat._renderMessages(true);
      const hass = chat._hass;
      chat._hass = { ...hass, callWS: async (req) => {
        if (req.before !== 3) throw new Error('Unerwarteter Cursor');
        return { messages: [photo(-2, null), photo(-1, null), photo(0, 'other'),
          { ...photo(1), chat_id: 'other-chat' }, photo(2), photo(3)] };
      } };
      try {
        await chat._loadOlder();
      } finally {
        chat._hass = hass;
      }
    });
    assert.deepEqual(await ids(), ['2', '3']);
    await page.$eval(inMessenger('.msgs'), (box) => {
      const chat = box.getRootNode().host;
      chat._appendMessage({ ...chat._messages.at(-1), id: 4, sort: 4 });
    });
    assert.deepEqual(await ids(), ['2', '3', '4']);
    const buttons = await page.$$eval(inMessenger('.album button'), (nodes) =>
      nodes.map((el) => [el.offsetWidth, el.offsetHeight]));
    assert.equal(buttons.length, 9, 'photo, menu and forward for each');
    assert.ok(buttons.every(([w, h]) => w >= 44 && h >= 44));
    const activate = async (selector) => {
      if (viewport.hasTouch) await page.tap(selector);
      else {
        await page.focus(selector);
        await page.keyboard.press('Enter');
      }
    };
    await activate(inMessenger('.msg[data-id="3"] .album-photo'));
    assert.match(await page.$eval(inMessenger('.ca-dialog-img'), (img) => img.src), /camera-poster\.png$/);
    await activate(inMessenger('.ca-dialog [data-act="ok"]'));
    await activate(reply);
    await activate(inMessenger('.msg-menu [data-act="reply"]'));
    assert.equal(await page.$eval(reply, (el) => el.getRootNode().host._reply.id), 3);
    await activate(inMessenger('.msg[data-id="4"] .msg-actions'));
    await activate(inMessenger('.msg-menu [data-act="delete"]'));
    const ok = inMessenger('.ca-dialog [data-act="ok"]');
    await page.waitForSelector(ok, { visible: true });
    await activate(ok);
    await page.waitForSelector(inMessenger('.msg[data-id="4"].deleted'));
    assert.deepEqual(await ids(), ['2', '3']);
    assert.deepEqual(await page.evaluate(() => window.uiMock.deleteCommands.map((m) => m.message_id)), ['4']);
    await page.$eval(reply, (el) => {
      const chat = el.getRootNode().host;
      chat._onMessageDelete({ module: 'telegram', chat_id: chat._open.id, message_id: 2 });
    });
    assert.deepEqual(await ids(), []);
    assert.ok(await page.$(reply));
  });
}

test('Mehrfachauswahl prüft Rechte, bestätigt Löschen und behält nur Fehlschläge', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'batch');
  const row = (id) => inMessenger(`.msg[data-id="${id}"]`);
  const remove = inMessenger('[data-batch="delete"]');
  await page.waitForSelector(row('second'), { visible: true });
  await page.focus(row('second') + ' .msg-actions');
  await page.keyboard.press('Enter');
  await page.click(inMessenger('[data-act="select"]'));
  assert.ok(await page.$eval(row('second'), (el) => el.getRootNode().activeElement === el));
  await page.waitForSelector(row('second') + ' .msg-actions', { hidden: true });
  await page.focus(row('foreign'));
  await page.keyboard.press('Space');
  assert.equal(await page.$eval(remove, (button) => button.disabled), true);
  await page.keyboard.press('Space');
  await page.click(row('first'));
  await page.click(remove);
  await page.click(inMessenger('.ca-dialog [data-act="cancel"]'));
  assert.deepEqual(await page.evaluate(() => window.uiMock.deleteCommands), []);
  await page.click(remove);
  await page.click(inMessenger('.ca-dialog [data-act="ok"]'));
  await page.waitForSelector(row('first') + '.deleted');
  assert.deepEqual(await page.evaluate(() => window.uiMock.deleteCommands), [{
    type: 'chatassistant/messenger/delete_many', module: 'telegram', chat_id: 'demo-chat',
    message_ids: ['first', 'second'],
  }]);
  assert.equal(await page.$eval(row('second'), (el) => el.getAttribute('aria-checked')), 'true');
  await page.keyboard.press('Escape');
  await page.waitForSelector(inMessenger('.selection-bar'), { hidden: true });
});

test('Mehrfachauswahl leitet mobil in Verlaufsreihenfolge weiter', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'batch');
  const row = await page.waitForSelector(inMessenger('.msg[data-id="foreign"]'), { visible: true });
  const point = await (await row.$('.msg-text')).clickablePoint();
  await page.touchscreen.touchStart(point.x, point.y);
  await page.waitForSelector(inMessenger('.msg.pressing'), { visible: true });
  await page.touchscreen.touchEnd();
  await page.tap(inMessenger('[data-act="select"]'));
  await page.tap(inMessenger('.msg[data-id="first"]'));
  await page.tap(inMessenger('[data-batch="forward"]'));
  await page.type(inMessenger('.ca-choice-dialog input'), 'Discord');
  await page.tap(inMessenger('.ca-choice-list button:not([hidden])'));
  await page.tap(inMessenger('.ca-choice-dialog [data-act="ok"]'));
  await page.waitForSelector(inMessenger('.selection-bar'), { hidden: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.forwardCommands), [{
    type: 'chatassistant/messenger/forward_many', module: 'telegram', chat_id: 'demo-chat',
    message_ids: ['first', 'foreign'], target_module: 'discord', target_chat_id: 'demo-chat',
  }]);
});

test('Mitglieds-Tag für Telegram-Admins setzen, sicher anzeigen und entfernen', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'dark', viewports.mobile, 'tags');
  await page.locator(inMessenger('.info-toggle')).click();
  await page.locator(inMessenger('#chatInfoPanel-members')).click();
  const edit = inMessenger('[data-g="member-tag"]');
  await page.waitForSelector(edit, { visible: true });
  assert.equal((await page.$$(edit)).length, 1);
  assert.equal(await page.$eval(edit, (el) => el.textContent), 'Edit member tag');
  const input = inMessenger('.ca-dialog input');
  const save = inMessenger('.ca-dialog [data-act="ok"]');
  await page.click(edit);
  assert.equal(await page.$eval(input, (el) => el.maxLength), 32);
  await page.type(input, '<Team>');
  await page.click(save);
  const tag = inMessenger('.member-tag');
  await page.waitForSelector(tag, { visible: true });
  assert.equal(await page.$eval(tag, (el) => el.textContent), '<Team>');
  assert.equal(await page.$(inMessenger('.msg[data-id="tag-event"]')), null);
  await page.click(edit);
  assert.equal(await page.$eval(input, (el) => el.value), '<Team>');
  await page.locator(input).fill('');
  await page.click(save);
  await page.waitForSelector(tag, { hidden: true });
  assert.deepEqual(await page.evaluate(() => window.uiMock.groupCommands), ['<Team>', ''].map((tag) => ({
    type: 'chatassistant/messenger/group_member_tag', module: 'telegram', chat_id: 'demo-chat',
    member_id: 'demo-admin', tag,
  })));
});

test('WhatsApp bietet nur den eigenen Mitglieds-Tag an, auch ohne Adminrechte in der Gruppe', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.mobile, 'tags');
  await page.locator(inMessenger('.info-toggle')).click();
  await page.locator(inMessenger('#chatInfoPanel-members')).click();
  await page.waitForSelector(inMessenger('[data-g="member-tag"]'), { visible: true });
  const actions = (canManage) => page.$eval(inMessenger('.info-toggle'), (button, manage) => {
    const el = button.getRootNode().host;
    el._modules = [{ key: 'whatsapp', status: 'connected', capabilities: ['member_tags'] }];
    el._chatInfo.chat = { module: 'whatsapp', id: 'demo-group', name: 'Demo' };
    el._chatInfo.data = { kind: 'group', can_manage: manage, is_admin: manage,
      members: [{ id: 'me', name: 'Ich', self: true }, { id: 'other', name: 'Andere', admin: true }] };
    el._renderChatInfo();
    return [...el.shadowRoot.querySelectorAll('.g-members [data-g]')].map((node) => `${node.dataset.member}:${node.dataset.g}`);
  }, canManage);
  assert.deepEqual(await actions(false), ['me:member-tag']);
  assert.deepEqual(await actions(true), ['me:member-tag', 'me:member-admin', 'me:member-remove', 'other:member-admin', 'other:member-remove']);
});

test('Mehrfachauswahl begrenzt auf 50 und prüft Löschereignisse vor Bestätigung', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.desktop, 'batch');
  const first = await page.waitForSelector(inMessenger('.msg[data-id="first"]'), { visible: true });
  const selected = await first.evaluate((row) => {
    const chat = row.getRootNode().host;
    chat._messages = Array.from({ length: 51 }, (_, i) => ({ ...chat._messages[0], id: String(i) }));
    chat._renderMessages(true);
    chat._toggleSelection(chat._messages[0]);
    const root = chat.shadowRoot;
    for (const el of [...root.querySelectorAll('.msgs .msg')].slice(1)) el.click();
    return root.querySelectorAll('.msg[aria-checked="true"]').length;
  });
  assert.equal(selected, 50);
  await page.click(inMessenger('[data-batch="delete"]'));
  await page.evaluate(() => window.uiMock.emitDelete('3'));
  await page.click(inMessenger('.ca-dialog [data-act="ok"]'));
  assert.deepEqual(await page.evaluate(() => window.uiMock.deleteCommands), []);
  assert.equal((await page.$$(inMessenger('.msg[aria-checked="true"]'))).length, 49);
  await page.locator(inMessenger('.chat[data-module="telegram"]')).click();
  assert.equal(await page.$eval(inMessenger('.selection-bar'), (bar) => bar.hidden), true);
});

test('Chromium erzeugt vier unterscheidbare Sprachbitraten mit einem synthetischen Mikrofon', async (t) => {
  const page = await openMessengerChat(t, 'discord');
  const results = await page.$eval(inCard('chatassistant-messenger'), async (chat) => {
    const audio = new AudioContext({ sampleRate: 48000 });
    await audio.resume();
    const signal = audio.createBuffer(2, audio.sampleRate, audio.sampleRate);
    let seed = 42;
    for (const channel of [0, 1]) {
      const samples = signal.getChannelData(channel);
      for (let i = 0; i < samples.length; i++) {
        seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
        const phase = 2 * Math.PI * i / audio.sampleRate;
        samples[i] = 0.2 * Math.sin((220 + channel * 11) * phase + 12 * Math.sin(phase * 5))
          + 0.1 * Math.sin(phase * 830) + (seed / 2 ** 32 - 0.5) * 0.05;
      }
    }
    const source = audio.createBufferSource();
    source.buffer = signal;
    source.loop = true;
    source.start();
    const dest = audio.createMediaStreamDestination();
    source.connect(dest);
    navigator.mediaDevices.getUserMedia = async () => dest.stream.clone();
    const results = [];
    for (const rate of [24000, 32000, 64000, 128000]) {
      localStorage.setItem('ca_voice_quality_' + chat._hass.user.id, String(rate));
      const uploaded = new Promise((resolve) => { chat._upload = resolve; });
      await chat._startRec();
      await new Promise((resolve) => setTimeout(resolve, 6000));
      chat._stopRec(false);
      const file = await uploaded;
      const decoded = await audio.decodeAudioData(await file.arrayBuffer());
      results.push({ rate, duration: decoded.duration, bytes: file.size,
        bps: Math.round(file.size * 8 / decoded.duration), type: file.type });
    }
    await audio.close();
    return results;
  });
  t.diagnostic(JSON.stringify(results));
  for (const [i, row] of results.entries()) {
    // Includes WebM framing, variable bitrate and partial first/last Opus frames.
    assert.ok(row.duration > 5.5);
    assert.ok(Math.abs(row.bps / row.rate - 1) < 0.20);
    if (i) {
      assert.ok(row.bps > results[i - 1].bps * 1.1);
      assert.ok(row.bytes > results[i - 1].bytes);
    }
  }
});

test('Signal zeigt bei gleicher Zeitgrenze den gemessenen Upload statt der Zielbitrate', async (t) => {
  const page = await openMessengerChat(t, 'signal', 'light', viewports.mobile, 'forwards');
  const readings = await page.$eval(inCard('chatassistant-messenger'), async chat => {
    chat._modules.find(m => m.key === 'signal').capabilities.push('voice_send');
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class {
      static isTypeSupported(type) { return type === 'audio/mp4'; }
      constructor(stream, options) { this.target = options.audioBitsPerSecond; }
      start() { this.state = 'recording'; }
      stop() { this.state = 'inactive'; this.onstop(); }
    };
    const results = [];
    for (const size of [5000, 20000]) {
      await chat._startRec();
      const rec = chat._rec;
      for (let second = 1; second <= 60; second++) {
        rec.start = performance.now() - second * 1000;
        rec.recorder.ondataavailable({ data: new Blob([new Uint8Array(size)]) });
      }
      const bar = chat.shadowRoot.querySelector('.rec-time [role=progressbar]');
      results.push([rec.recorder.target, bar.ariaLabel, Number(bar.ariaValueNow)]);
      chat._stopRec(true);
    }
    return results;
  });
  assert.deepEqual(readings, [
    [32000, 'Noch ca. 4:00 · 40 kbit/s', 1.91],
    [32000, 'Noch ca. 4:00 · 160 kbit/s', 7.64],
  ]);
});

test('Matrix-Limit steuert Dateivorschau, Farbschwellen und Stopp nach gemessenen Chunks', async (t) => {
  const page = await openMessengerChat(t, 'matrix', 'dark', viewports.mobile, 'messenger-gruppe-anlegen');
  const result = await page.$eval(inCard('chatassistant-messenger'), async (chat) => {
    const root = chat.shadowRoot;
    chat._modules.find((m) => m.key === 'matrix').capabilities.push('media_send', 'voice_send');
    chat._open.upload_max_bytes = 100000;
    const previews = [74000, 75000, 88000, 100000, 100001].map((size) => {
      chat._setAttach(new File([new Uint8Array(size)], 'test.pdf'));
      const bar = root.querySelector('.attach-bar [role=progressbar]');
      return [bar.firstElementChild.style.background, root.querySelector('.send').disabled, bar.ariaLabel];
    });
    chat._setAttach(null);
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class {
      static isTypeSupported() { return true; }
      start(slice) { this.slice = slice; this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable({ data: new Blob([new Uint8Array(10000)]) });
        this.onstop();
      }
    };
    let sent = 0;
    chat._upload = (file) => { sent = file.size; };
    await chat._startRec();
    const rec = chat._rec;
    const readings = [];
    for (let i = 1; i <= 9; i++) {
      rec.start = performance.now() - i * 1000;
      rec.recorder.ondataavailable({ data: new Blob([new Uint8Array(10000)]) });
      readings.push(root.querySelector('.rec-time').textContent.trim());
      if (!chat._rec) break;
    }
    return { previews, readings, sent, slice: rec.recorder.slice, hidden: root.querySelector('.rec-bar').hidden };
  });
  assert.deepEqual(result.previews.map(([color]) => color.match(/--(\w+)-color/)[1]),
    ['primary', 'warning', 'warning', 'warning', 'error']);
  assert.deepEqual(result.previews.map(([, disabled]) => disabled), [false, false, false, false, true]);
  assert.match(result.previews.at(-1)[2], /Zu groß/);
  assert.match(result.readings[0], /Noch ca. 0:08/);
  assert.equal(result.slice, 1000);
  assert.equal(result.sent, 100000);
  assert.equal(result.hidden, true);
});

test('Direktchat zeigt Restzeit und prüft verschlüsselte Medien vor dem Senden', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, '');
  await page.click(inCard(peerActions));
  await page.click(inCard(peerChat));
  await page.waitForSelector(inCard('#chatDrawer.open'));
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class {
      static isTypeSupported() { return true; }
      start() { this.state = 'recording'; }
      stop() { this.state = 'inactive'; this.onstop(); }
    };
  });
  await page.click(inCard('#btnVoice'));
  const progress = inCard('#callVoiceMeter [role=progressbar]');
  await page.waitForSelector(progress, { visible: true });
  assert.match(await page.$eval(progress, (bar) => bar.ariaLabel), /Noch ca. (3:00|2:59)/);
  await page.click(inCard('#btnVoice'));
  await page.waitForSelector(progress, { hidden: true });
  const limits = await page.$eval(card, (el) => {
    const target = el._chatTarget();
    const local = el._callMediaLimit();
    const station = el._stations.find((item) => item.station_id === target.id);
    station.is_remote = true;
    const remote = el._callMediaLimit();
    target.room = true;
    const room = el._callMediaLimit();
    const transfer = new DataTransfer();
    transfer.items.add(new File([new Uint8Array(room + 1)], 'clip.mp4', { type: 'video/mp4' }));
    const input = el.shadowRoot.getElementById('fileInput');
    input.files = transfer.files;
    input.dispatchEvent(new Event('change'));
    return [local, remote, room];
  });
  assert.deepEqual(limits, [20, 8, 1.5].map((n) => n * 1024 ** 2 - 16));
  const preview = inCard('.ca-dialog .ca-upload-meter');
  await page.waitForSelector(preview, { visible: true });
  assert.match(await page.$eval(preview, (el) => el.textContent), /Zu groß/);
  assert.equal(await page.$eval(inCard('.ca-dialog [data-act=ok]'), (el) => el.textContent), 'Schließen');
});

/** This page got the request to reload; nothing really reloads in here. */
async function openReload(t) {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile);
  await page.$eval(card, (el) => {
    window.reports = [];
    window.reloads = 0;
    const { callWS } = el._hass;
    el._hass.callWS = async (message) => {
      if (message.type !== 'chatassistant/card_reload/report') return callWS.call(el._hass, message);
      window.reports.push([message.state, message.reason || null]);
      return null;
    };
    el._rt.pageReload.reload = () => { window.reloads += 1; };
    window.ask = (target) => el._rt.engine._onSignalingEvent({ event_type: 'card_reload', target });
  });
  return page;
}

const reloads = (page) => page.evaluate(() => window.reloads);

async function openReloadTabs(t, options) {
  const pages = await openStationTabs(t, options);
  for (const page of pages) {
    await page.evaluate(() => {
      const rt = window.__caRuntime;
      window.reloads = 0;
      window.reports = [];
      rt.pageReload.reload = () => { window.reloads++; };
      const hass = rt.state._hass;
      const call = hass.callWS.bind(hass);
      hass.callWS = (msg) => {
        if (msg.type !== 'chatassistant/card_reload/report') return call(msg);
        window.reports.push(msg.state);
        return Promise.resolve();
      };
    });
  }
  return pages;
}

test('Neuladen aus der Ferne: alle Tabs erhalten den Auftrag und warten unabhängig', async (t) => {
  const [leader, other] = await openReloadTabs(t);
  await other.evaluate(() => history.replaceState(null, '', '/?edit=1'));
  await leader.evaluate(() => window.__caRuntime.engine._onSignalingEvent({ event_type: 'card_reload', target: '9.9.9' }));
  await other.waitForFunction(() => window.__caRuntime.pageReload.reason === 'editor');
  await leader.waitForFunction(() => window.reloads === 1, { timeout: 15000 });
  assert.equal(await reloads(other), 0);
  await other.evaluate(() => history.replaceState(null, '', '/'));
  await other.waitForFunction(() => window.reloads === 1, { timeout: 15000 });
  assert.deepEqual(await leader.evaluate(() => window.reports), ['waiting', 'reloading']);
  assert.deepEqual(await other.evaluate(() => window.reports), []);
  for (const page of [leader, other]) {
    assert.equal(await page.evaluate(() => sessionStorage.getItem('chatassistant_reload_tried')), '9.9.9');
  }
});

for (const options of [{ locks: false }, { enabled: false }]) {
  test(`Neuladen aus der Ferne: getrennte Tabs ohne ${options.enabled === false ? 'globale Erreichbarkeit' : 'Web Locks'}`, async t => {
    const [first, second] = await openReloadTabs(t, options);
    for (const page of [first, second]) {
      await page.evaluate(() => history.replaceState(null, '', '/?edit=1'));
    }
    await first.evaluate(() => window.__caRuntime.engine._onSignalingEvent({ event_type: 'card_reload', target: '9.9.9' }));
    await second.waitForFunction(() => window.__caRuntime.pageReload.reason === 'editor');
    assert.deepEqual(await first.evaluate(() => window.reports), ['waiting']);
    assert.deepEqual(await second.evaluate(() => window.reports), []);
  });
}

test('Neuladen aus der Ferne: ein freier Tab wartet auf das Gespräch der Station', async (t) => {
  const [owner, idle] = await openReloadTabs(t, { locks: false });
  await owner.evaluate(() => {
    const rt = window.__caRuntime;
    rt.state._call = { state: 'connected' };
    rt.engine._onSignalingEvent({ event_type: 'card_reload', target: '9.9.9' });
  });
  await idle.waitForFunction(() => window.__caRuntime.pageReload.target === '9.9.9');
  await new Promise(resolve => setTimeout(resolve, 6000));
  assert.equal(await reloads(idle), 0);
  await owner.evaluate(() => { window.__caRuntime.state._call = null; });
  await idle.waitForFunction(() => window.reloads === 1, { timeout: 15000 });
  assert.equal(await reloads(owner), 1);
});

test('Neuladen aus der Ferne: der wartende Tab übernimmt nach einem echten Seitenwechsel', async (t) => {
  const [leader, other] = await openReloadTabs(t);
  await other.evaluate(() => history.replaceState(null, '', '/?edit=1'));
  const navigation = leader.waitForNavigation({ timeout: 15000 });
  await leader.evaluate(() => {
    const rt = window.__caRuntime;
    rt.pageReload.reload = () => location.reload();
    rt.engine._onSignalingEvent({ event_type: 'card_reload', target: '9.9.9' });
  });
  await navigation;
  await other.waitForFunction(() => window.uiMock.connected && window.reports.includes('waiting'));
  assert.equal(await other.evaluate(() => window.__caRuntime.pageReload.reason), 'editor');
  assert.equal(await reloads(other), 0);
  await other.evaluate(() => history.replaceState(null, '', '/'));
  await other.waitForFunction(() => window.reloads === 1, { timeout: 15000 });
  assert.equal(await other.evaluate(() => window.reports.at(-1)), 'reloading');
});

test('Neuladen aus der Ferne: Statusabfrage bestätigt nur einen laufenden Auftrag', async (t) => {
  const page = await openReload(t);
  assert.deepEqual(await page.$eval(card, (el) => {
    const check = () => el._rt.engine._onSignalingEvent({ event_type: 'card_reload', check_only: true });
    check();
    history.replaceState(null, '', '/?edit=1');
    window.ask('9.9.9');
    check();
    return window.reports;
  }), [['waiting', 'editor'], ['waiting', 'editor']]);
});

test('Neuladen aus der Ferne: Xplora schützt die Aufnahme und ungesendete Anhänge', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'xplora');
  await page.click(inCard('#tabXplora'));
  await page.waitForFunction(host => document.querySelector(host)._xploraChat?.controller?.room, {}, card);
  const seen = await page.$eval(card, async (el) => {
    const chat = el._xploraChat;
    chat.controller.room.chatActions = true;
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class {
      static isTypeSupported() { return true; }
      start() { this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable({ data: new Blob(['clip']) });
        this.onstop();
      }
    };
    const busy = () => el._rt.pageReload.busy();
    await chat.recordVoice();
    const reasons = [busy()];
    chat.stopRecording();
    reasons.push(busy());
    chat.setAttachment(chat.controller.selected, new Blob(['photo'], { type: 'image/jpeg' }));
    reasons.push(busy());
    chat.clearAttachment();
    return [...reasons, busy()];
  });
  assert.deepEqual(seen, ['recording', 'text', 'text', '']);
});

test('Neuladen aus der Ferne: Direktchat wartet bis Upload und Zustellung beendet sind', async (t) => {
  const page = await openReload(t);
  await page.click(inCard(peerActions));
  await page.click(inCard(peerChat));
  await page.waitForSelector(inCard('#chatDrawer.open'));
  const seen = await page.$eval(card, async (el) => {
    const uploading = Promise.withResolvers();
    const uploaded = Promise.withResolvers();
    const sending = Promise.withResolvers();
    const sent = Promise.withResolvers();
    el._prepareDirectChat = async () => ({});
    el._chatCrypto.encryptBlob = async (_, blob) => ({ blob });
    el._signaling.uploadCallMedia = () => { uploading.resolve(); return uploaded.promise; };
    el._deliverChatPayload = () => { sending.resolve(); return sent.promise; };
    const task = el._sendChatMedia(new Blob(['voice'], { type: 'audio/webm' }), { voice: true });
    await uploading.promise;
    window.ask('9.9.9');
    const reasons = [el._rt.pageReload.busy()];
    uploaded.resolve({ id: 'clip' });
    await sending.promise;
    reasons.push(el._rt.pageReload.busy());
    sent.resolve();
    await task;
    return [...reasons, el._rt.pageReload.busy(), window.reports];
  });
  assert.deepEqual(seen, ['text', 'text', '', [['waiting', 'text']]]);
});

test('Neuladen aus der Ferne: Babyphone-Menü, Türklingel-Assistent und Live-Kamera', async (t) => {
  const page = await openReload(t);
  const seen = await page.$eval(card, async (el) => {
    const dialog = () => [...document.body.children].map(host => host.shadowRoot?.querySelector('dialog[open]')).find(Boolean);
    const busy = () => el._rt.pageReload.busy();
    await el._babyphoneController().menu({});
    dialog().querySelector('input[type=checkbox]').click();
    const reasons = [busy()];
    dialog().close();
    await el._openDoorbellSetup();
    reasons.push(busy());
    dialog().close();
    return [...reasons, busy()];
  });
  assert.deepEqual(seen, ['dialog', 'dialog', '']);
  await page.click(inCard(peerActions));
  await page.click(inCard(peerChat));
  await page.waitForSelector(inCard('#chatDrawer.open'));
  assert.deepEqual(await page.$eval(card, (el) => {
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    el.shadowRoot.getElementById('btnLiveCam').click();
    const before = el._rt.pageReload.busy();
    el.shadowRoot.querySelector('[data-cam=cancel]').click();
    return [before, el._rt.pageReload.busy()];
  }), ['dialog', '']);
});

test('Neuladen aus der Ferne: Sammelaktion teilt 201 Stationen an der Schema-Grenze', async (t) => {
  const page = await openReload(t);
  const batches = await page.$eval(card, async (el) => {
    const calls = [];
    el._hass.callWS = async ({ station_ids }) => { calls.push(station_ids); return { stations: {} }; };
    await el._reloadStations(Array.from({ length: 201 }, (_, i) => ({ station_id: 'st_' + i })));
    return calls;
  });
  assert.deepEqual(batches.map(batch => batch.length), [200, 1]);
  assert.deepEqual(batches.flat(), Array.from({ length: 201 }, (_, i) => 'st_' + i));
});

test('Neuladen aus der Ferne: freie Seite lädt genau einmal je Version', async (t) => {
  const page = await openReload(t);
  assert.equal(await page.$eval(card, (el) => el._rt.pageReload.busy()), '');
  await page.evaluate(() => window.ask('9.9.9'));
  await page.waitForFunction(() => window.reports.length === 1);
  assert.equal(await reloads(page), 0, 'not at once: a call may just be ending');
  await page.waitForFunction(() => window.reloads === 1, { timeout: 12000 });
  assert.deepEqual(await page.evaluate(() => window.reports), [['waiting', null], ['reloading', null]]);
  // The page came back with the old card and is asked again
  await page.$eval(card, (el) => { el._rt.pageReload.leaving = false; el._rt.pageReload.target = null; window.ask('9.9.9'); });
  await page.waitForFunction(() => window.reports.at(-1)[0] === 'failed');
  await new Promise((resolve) => setTimeout(resolve, 7000));
  assert.equal(await reloads(page), 1);
});

test('Neuladen aus der Ferne: wartet bei Anruf, Babyphone, Tür, Aufnahme, Text, Fenster und Einstellungen', async (t) => {
  const page = await openReload(t);
  const reasons = await page.$eval(card, async (el) => {
    const { pageReload, state, engine } = el._rt;
    const seen = {};
    const during = async (name, start, stop) => {
      const undo = await start();
      seen[name] = pageReload.busy();
      await (stop || undo)?.();
      if (pageReload.busy()) seen[name] += `, still ${pageReload.busy()}`;
    };
    const type = (field, value) => { field.value = value; return () => field.remove(); };
    await during('call', () => { state._call = { state: 'ringing' }; }, () => { state._call = null; });
    await during('conference', () => { state._isConference = true; }, () => { state._isConference = false; });
    const phone = state._phone;
    await during('phone', () => { state._phone = { call: {} }; }, () => { state._phone = phone; });
    const baby = el._babyphoneController();
    await during('sender', () => { baby.resumeToken = 'x'; }, () => { baby.resumeToken = null; });
    await during('viewer', () => { baby.views.set('cam', {}); }, () => { baby.views.delete('cam'); });
    const sign = el._rt.doorSign;
    await during('door', () => { el._rt.doorSign = { active: true }; }, () => { el._rt.doorSign = sign; });
    const view = el._cameraView;
    await during('camera', () => { el._cameraView = {}; }, () => { el._cameraView = view; });
    const messenger = state._messengerEl;
    await during('attachment', () => { state._messengerEl = { _attach: {} }; }, () => { state._messengerEl = messenger; });
    await during('dialog', () => {
      const back = document.createElement('div');
      back.className = 'ca-dialog-backdrop';
      el.shadowRoot.append(back);
      return () => back.remove();
    });
    await during('draft', () => el.shadowRoot.appendChild(document.createElement('textarea')) && type(el.shadowRoot.lastElementChild, 'Hallo'));
    await during('elsewhere', () => {
      const field = document.body.appendChild(document.createElement('input'));
      field.focus();
      return type(field, 'Notiz');
    });
    const url = location.href;
    await during('edit', () => history.replaceState(null, '', '/?edit=1'), () => history.replaceState(null, '', url));
    await during('config', () => history.replaceState(null, '', '/config/automation/edit/1'), () => history.replaceState(null, '', url));
    return seen;
  });
  assert.deepEqual(reasons, {
    call: 'call', conference: 'call', phone: 'call', sender: 'babyphone', viewer: 'babyphone', door: 'door', camera: 'door',
    attachment: 'text', dialog: 'dialog', draft: 'text', elsewhere: 'text', edit: 'editor', config: 'editor',
  });

  await page.$eval(card, (el) => { el._rt.state._isConference = true; window.ask('9.9.9'); });
  await new Promise((resolve) => setTimeout(resolve, 7000));
  assert.equal(await reloads(page), 0);
  assert.deepEqual(await page.evaluate(() => window.reports), [['waiting', 'call']]);
  await page.$eval(card, (el) => { el._rt.state._isConference = false; });
  await page.waitForFunction(() => window.reloads === 1, { timeout: 12000 });
});

test('Neuladen aus der Ferne: eine laufende Sprachaufnahme wird nicht abgebrochen', async (t) => {
  const page = await openReload(t);
  await page.click(inCard(peerActions));
  await page.click(inCard(peerChat));
  await page.waitForSelector(inCard('#chatDrawer.open'));
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class extends EventTarget {
      static isTypeSupported() { return true; }
      start() { this.state = 'recording'; this.dispatchEvent(new Event('start')); }
      stop() { this.state = 'inactive'; this.onstop(); }
    };
  });
  await page.click(inCard('#btnVoice'));
  await page.waitForFunction((host) => document.querySelector(host)._rt.pageReload.busy() === 'recording', {}, card);
});

test('Stationsliste: Administrator sieht veraltete Karten und lädt sie neu', async (t) => {
  for (const theme of ['light', 'dark']) {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    await openMock(page, theme, viewports.mobile, 'reload-stations');
    await page.$eval(card, (el) => {
      window.asked = [];
      const { callWS } = el._hass;
      el._hass.callWS = async (message) => {
        if (message.type !== 'chatassistant/card_reload') return callWS.call(el._hass, message);
        window.asked.push(message.station_ids);
        return { stations: Object.fromEntries(message.station_ids.map((id) => [id, id === 'st_b' ? 'offline' : 'sent'])) };
      };
      const station = (id, name, extra) => ({
        station_id: id, name, status: 'idle', online: true, last_seen: 1, version: '1.0.0', protocol: 1,
        card_outdated: true, card_reload: null, card_reload_reason: null, ...extra,
      });
      el._rt.engine._onSignalingEvent({ event_type: 'stations_updated', stations: [
        station('st_a', 'Küche'), station('st_b', 'Flur'),
        station('st_c', 'Kinderzimmer', { card_reload: 'waiting', card_reload_reason: 'babyphone' }),
        station('st_d', 'Büro', { card_reload: 'failed' }), station('st_e', 'Gäste', { card_reload: 'no_answer' }),
        station('st_f', 'Werkstatt', { status: 'offline', online: false }),
        station('st_g', 'Neu', { card_outdated: false }),
      ] });
    });
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot.textContent.includes('Werkstatt'), {}, card);
    const seen = await page.$eval(card, (el) => ({
      note: el.shadowRoot.querySelector('.ca-outdated span')?.textContent,
      buttons: [...el.shadowRoot.querySelectorAll('[data-reload-station]')].map((b) => b.dataset.reloadStation),
      rows: [...el.shadowRoot.querySelectorAll('.ca-reload-row span')].map((row) => row.textContent),
      small: [...el.shadowRoot.querySelectorAll('.ca-reload-row button,.ca-outdated button')].some((b) => b.offsetHeight < 44),
      wide: el.shadowRoot.querySelector('.ca-list').scrollWidth > el.shadowRoot.querySelector('.ca-list').clientWidth,
    }));
    assert.match(seen.note, /^5 Stationen/);
    assert.deepEqual(seen.buttons, ['st_a', 'st_b', 'st_e']);
    assert.match(seen.rows[2], /Babyphone/);
    assert.match(seen.rows[3], /am Gerät selbst/);
    assert.match(seen.rows[4], /Keine Antwort/);
    assert.deepEqual([seen.small, seen.wide], [false, false]);
    if (process.env.CA_UI_SHOTS) {
      await (await page.$(card)).screenshot({ path: `${process.env.CA_UI_SHOTS}/reload-list-${theme}.png` });
    }
    await page.tap(inCard('[data-layout="tiles"]'));
    await page.waitForSelector(inCard('.ca-contact-tiles [data-reload-station="st_a"]'), { visible: true });
    assert.equal(await page.$eval(inCard('.ca-contact-tiles'), el => el.scrollWidth <= el.clientWidth), true);
    await page.focus(inCard('[data-reload-station="st_a"]'));
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => window.asked.length === 1);
    await page.$eval(card, (el) => el.shadowRoot.getElementById('btnReloadOutdated').click());
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot.textContent.includes('Nicht erreichbar: Flur'), {}, card);
    assert.deepEqual(await page.evaluate(() => window.asked), [['st_a'], ['st_a', 'st_b', 'st_e']]);
    assert.deepEqual(await page.$eval(card, (el) => {
      el._hass.user.is_admin = false;
      return [el._outdatedNote(el._stations), ...el._stations.map((s) => el._outdatedRow(s))].filter(Boolean);
    }), [], 'only administrators see it');
  }
});

test('Matrix blocks an oversized image and a delayed final recording chunk before upload', async (t) => {
  const page = await openMessengerChat(t, 'matrix', 'light', viewports.mobile, 'messenger-gruppe-anlegen-en');
  const result = await page.$eval(inCard('chatassistant-messenger'), async (chat) => {
    chat._modules.find((m) => m.key === 'matrix').capabilities.push('media_send', 'voice_send');
    chat._open.upload_max_bytes = 65536;
    const root = chat.shadowRoot;
    const file = new File([new Uint8Array(65537)], 'photo.jpg', { type: 'image/jpeg' });
    chat._setAttach(file);
    const preview = root.querySelector('.attach-bar [role=progressbar]').ariaLabel;
    chat._setAttach(null);
    const errors = [];
    let requests = 0;
    chat._toast = (message) => errors.push(message);
    chat._hass.fetchWithAuth = async () => { requests++; };
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
    window.MediaRecorder = class {
      static isTypeSupported() { return true; }
      start() { this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable({ data: new Blob([new Uint8Array(65537)]) });
        this.onstop();
      }
    };
    await chat._startRec();
    const label = root.querySelector('.rec-time [role=progressbar]').ariaLabel;
    chat._stopRec(false);
    return { preview, label, errors, requests };
  });
  assert.match(result.preview, /Too large.*64 KB/);
  assert.match(result.label, /About .* left/);
  assert.equal(result.requests, 0);
  assert.deepEqual(result.errors, ['The file is too large (at most 64 KB).']);
});

test('Fehler melden schützt die Vorschau und öffnet GitHub nur auf Wunsch', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.setUserAgent('Home Assistant/2026.1 (private) Chrome/133.0.0.1');
  await openMock(page, 'dark', viewports.mobile, '');
  await page.$eval(card, (el) => {
    window.opened = [];
    window.open = (url) => window.opened.push(url);
    navigator.clipboard.writeText = async (text) => { window.copied = text; };
    const call = el._hass.callWS.bind(el._hass);
    el._hass.callWS = (msg) => msg.type === 'chatassistant/error_report'
      ? Promise.resolve({ ha_version: '2026.1', logs: [] }) : call(msg);
    const filename = location.origin + '/chatassistant_card/chatassistant-card.js?token=private';
    for (let i = 1; i <= 12; i++) {
      dispatchEvent(new ErrorEvent('error', {
        filename, lineno: i, error: new TypeError('private message +49123456789'),
      }));
    }
    dispatchEvent(new ErrorEvent('error', { filename: 'other.js', lineno: 999 }));
    const reason = new Error('private');
    reason.stack = 'private\n    at send (' + filename + ':123:4)';
    dispatchEvent(new PromiseRejectionEvent('unhandledrejection', { reason, promise: Promise.resolve() }));
  });
  await page.click(inCard('#tabSettings'));
  await page.locator(inCard('#setTab-help')).click();
  await page.click(inCard('#btnErrorReport'));
  const field = inCard('.ca-dialog textarea');
  await page.waitForSelector(field);
  const preview = await page.$eval(field, (el) => el.value);
  assert.doesNotMatch(preview, /private|49123456789|token|other.js/);
  const data = JSON.parse(preview.split('```json')[1].split('```')[0]);
  assert.equal(data.ha_version, '2026.1');
  assert.equal(data.client, 'Companion App · Chrome/133');
  assert.deepEqual(data.js.map((entry) => entry.line), [4, 5, 6, 7, 8, 9, 10, 11, 12, 123]);
  assert.equal(data.js.at(-1).event, 'unhandledrejection');
  await page.focus(field);
  await page.keyboard.down('Control');
  await page.keyboard.press('Enter');
  await page.keyboard.up('Control');
  await page.$eval(field, (el, text) => { el.value = text; }, preview);
  await page.click(inCard('.ca-dialog [data-copy]'));
  assert.equal(await page.evaluate(() => window.copied), preview);
  assert.deepEqual(await page.evaluate(() => window.opened), []);
  const open = inCard('.ca-dialog [data-act="ok"]');
  await page.$eval(field, (el) => { el.value = 'Geändert & geprüft #1'; });
  await page.click(open);
  const url = new URL(await page.evaluate(() => window.opened[0]));
  assert.equal(url.searchParams.get('body'), 'Geändert & geprüft #1');
  assert.ok(url.searchParams.get('title'));
  await page.$eval(field, (el) => { el.value = 'ü'.repeat(500); });
  await page.click(open);
  assert.equal(await page.evaluate(() => window.copied), 'ü'.repeat(500));
  assert.equal(await page.evaluate(() => window.opened[1]), 'https://github.com/nukleuz80/ha_chatassistant/issues/new');
  await page.evaluate(() => {
    navigator.clipboard.writeText = async () => { throw new Error('blocked'); };
    document.execCommand = () => false;
  });
  await page.click(open);
  await page.waitForSelector(inCard('.ca-toast.error'));
  assert.equal(await page.evaluate(() => window.opened.length), 2);
  assert.equal(await page.$eval(field, (el) => el.value), 'ü'.repeat(500));
});

test('Fehler melden nach Sendefehler übernimmt weder Nachricht noch Fehlermeldung', async (t) => {
  const page = await openMessengerChat(t, 'telegram', 'light', viewports.mobile);
  await page.$eval(inCard('chatassistant-messenger'), async (el) => {
    window.reports = 0;
    const call = el._hass.callWS.bind(el._hass);
    el._hass.callWS = async (msg) => {
      if (msg.type === 'chatassistant/messenger/send') throw new Error('privateToken');
      if (msg.type === 'chatassistant/error_report') {
        window.reports++;
        return { logs: [] };
      }
      return call(msg);
    };
    el.shadowRoot.querySelector('textarea').value = 'privateMessage';
    await el._send();
  });
  assert.equal(await page.evaluate(() => window.reports), 0);
  await page.click(inMessenger('.ca-toast .ca-report'));
  const field = await page.waitForSelector(inMessenger('.ca-dialog textarea'));
  assert.doesNotMatch(await field.evaluate((el) => el.value), /privateToken|privateMessage/);
  assert.equal(await page.evaluate(() => window.reports), 1);
  await page.keyboard.press('Escape');
  assert.equal(await page.$(inMessenger('.ca-dialog')), null);
});

test('Fehler melden ist nur für Administratoren sichtbar', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.desktop, 'xplora-viewer');
  await page.click(inCard('#tabSettings'));
  await page.focus(inCard('#setTab-privacy'));
  await page.keyboard.press('ArrowRight');
  await assertSettingsTab(page, 'help', true);
  await page.waitForSelector(inCard('#setPanel-help a'), { visible: true });
  assert.equal(await page.$(inCard('#btnErrorReport')), null);
  await page.$eval(card, el => {
    el._callHistory = [{ timestamp: Date.now(), mode: 'audio', status: 'missed' }];
  });
  await page.click(inCard('#tabHistory'));
  await waitForCard(page, '.history-item');
  assert.equal(await page.$(inCard('.ca-report-list, .ca-report-entry')), null);
});

test('Auch Admins sehen keine Meldelinks in Protokollen und Anruflisten', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'report-logs');
  const check = async selector => {
    await page.waitForSelector(inCard(selector), { visible: true });
    assert.equal(await page.$(inCard('.ca-report-list, .ca-report-entry, [aria-label*="Fehler melden"]')), null);
  };
  await page.$eval(card, el => {
    el._callHistory = [{ timestamp: Date.now(), mode: 'audio', status: 'missed' }];
  });
  await page.click(inCard('#tabHistory'));
  await check('.history-item');
  await page.click(inCard('#tabPhone'));
  await page.$eval(card, el => {
    el._callLog = { enabled: true, records: [{
      kind: 'phone', started: 1767225600, direction: 'out', status: 'answered',
      participants: [{ id: 'tel:demo', number: '123', name: 'Demo' }],
    }] };
    el._updateView();
  });
  await check('[data-phone-dial]');
  await page.click(inCard('#tabTranscripts'));
  await page.$eval(card, el => {
    el._transcripts = [{ filename: 'demo', title: 'Testgespräch', lines: 1, preview: [] }];
    el._updateView();
  });
  await check('.ca-tx-item');
  await page.click(inCard('#tabStations'));
  await check('.ca-tx-item');
  await page.click(inCard('[id="cam:demo_front"]'));
  await page.click(inCard('#cameraHistoryTitle'));
  await check('.ca-camera-events td');
});

test('Nachricht vom Telefon-Türsteher steht im Anrufbuch und im Telefon-Reiter', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  for (const theme of ['light', 'dark']) {
    const page = await context.newPage();
    await openMock(page, theme, viewports.mobile, 'report-logs');
    const note = 'Frau Beispiel: möchte den Termin am Dienstag auf Donnerstag verschieben <b>x</b>';
    const show = async (tab, selector) => {
      await page.click(inCard(tab));
      await page.$eval(card, (el, summary) => {
        const call = (id, extra) => ({
          id, kind: 'phone', started: 1767225600, ended: 1767225660, answered: null, direction: 'in', status: 'missed',
          caller: 'tel:0301234', participants: [{ id: 'tel:0301234', number: '0301234', name: '0301234', remote: true }], ...extra,
        });
        el._callLog = { enabled: true, everything: true, records: [call('a', { summary }), call('b', { started: 1767220000, ended: 1767220010 })] };
        el._updateView();
      }, note);
      await page.waitForSelector(inCard(selector), { visible: true });
      const found = await page.$$eval(inCard(selector), (els) => els.map((el) => ({
        text: el.textContent.trim(), fits: el.scrollWidth <= el.clientWidth + 1, html: Boolean(el.querySelector('b')),
      })));
      assert.deepEqual(found, [{ text: note, fits: true, html: false }]);
      if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/phone-guard-${tab.slice(1)}-${theme}.png` });
    };
    await show('#tabHistory', '.ca-summary-text');
    assert.match(await page.$eval(inCard('.ca-summary-badge'), (el) => el.textContent), /Telefon-Türsteher/);
    await show('#tabPhone', '.ph-note');
    await page.close();
  }
});

test('QR-Klingel klingelt in der Karte, lässt sich einrichten und zeigt Nachrichten', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'report-logs');
  await page.$eval(card, el => {
    const callWS = el._hass.callWS.bind(el._hass);
    window.doorCalls = [];
    el._hass.callWS = async (msg) => {
      if (!msg.type.startsWith('chatassistant/door_sign/')) return callWS(msg);
      window.doorCalls.push(msg);
      if (msg.type.endsWith('/messages')) return { messages: [{ id: 'm', sign_name: 'Haustür', created: 1767225600, text: 'Paket steht nebenan', voice: false }] };
      return { signs: [], relay_only: false };
    };
    el._rt.state._hass = el._hass;
  });
  const says = (text) => page.waitForFunction((value) => [...document.querySelectorAll('body > div')].some((el) => el.shadowRoot?.textContent.includes(value)), {}, text);
  const press = (text) => page.evaluate((value) => {
    [...document.querySelectorAll('body > div')].flatMap((el) => [...(el.shadowRoot?.querySelectorAll('button') || [])])
      .find((button) => button.textContent === value).click();
  }, text);
  const ring = (action, id) => page.evaluate((event) => window.uiMock.emit(event), { event_type: 'door_sign', action, visit_id: id, name: 'Haustür', media: 'audio' });
  await ring('ringing', 'a');
  await says('Jemand klingelt per QR-Code');
  await press('Ablehnen');
  await page.waitForFunction(() => window.doorCalls.some((msg) => msg.action === 'end' && msg.visit_id === 'a' && msg.station_id));
  await ring('ringing', 'b');
  await says('Jemand klingelt per QR-Code');
  await ring('ended', 'b');
  await page.waitForFunction(() => ![...document.querySelectorAll('body > div')].some((el) => el.shadowRoot?.textContent.includes('Jemand klingelt')));
  // Busy with a visitor: no second call from this device
  const started = await page.$eval(card, async (el) => {
    el._rt.doorSign.visit = { accepted: true };
    await el._startCall('other', 'Other', 'audio');
    const call = el._call;
    el._rt.doorSign.visit = null;
    return Boolean(call);
  });
  assert.equal(started, false);
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="door"]'));
  await page.click(inCard('#btnDoorSigns'));
  await says('Neues Schild');
  await press('Schließen');
  await page.click(inCard('#tabHistory'));
  await page.$eval(card, el => {
    el._callLog = { enabled: true, records: [{
      id: 'r', kind: 'door_sign', started: 1767225600, ended: 1767225660, answered: null, status: 'missed',
      participants: [{ id: 'ext:door_sign', name: 'Haustür', remote: true }],
    }] };
    el._updateView();
  });
  await page.waitForSelector(inCard('.history-item'));
  await page.click(inCard('#btnDoorMessages'));
  await says('Paket steht nebenan');
});

test('Wandtablet-Zuordnung schlägt den eigenen Browser vor und speichert', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'report-logs');
  await page.click(inCard('#tabSettings'));
  // Browser Mod is optional: without it there is no row
  assert.equal(await page.$(inCard('#btnTabletWake')), null);
  await page.$eval(card, el => {
    const callWS = el._hass.callWS.bind(el._hass);
    window.browser_mod = { browserID: 'wall-1' };
    window.saved = [];
    el._hass.config = { ...el._hass.config, components: [...(el._hass.config?.components || []), 'browser_mod'] };
    el._hass.callWS = async (msg) => {
      if (msg.type === 'chatassistant/tablet_wake/get') return { browser: '', back: true, browsers: { 'wall-1': '<i>Flur</i>', 'wall-2': 'Bad' } };
      if (msg.type !== 'chatassistant/tablet_wake/save') return callWS(msg);
      window.saved.push(msg);
      return null;
    };
    el._updateView();
  });
  await page.click(inCard('[data-set-tab="device"]'));
  await page.click(inCard('#btnTabletWake'));
  await page.waitForSelector('>>> #tabletWakeBrowser');
  assert.deepEqual(await page.$eval('>>> #tabletWakeBrowser', (el) => [el.value, el.selectedOptions[0].textContent]), ['wall-1', '<i>Flur</i> (dieses Gerät)']);
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/tablet.png` });
  await page.click('>>> #tabletWakeBack');
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.saved.length);
  const [saved] = await page.evaluate(() => window.saved);
  assert.deepEqual([saved.browser, saved.back, Boolean(saved.station_id)], ['wall-1', false, true]);
});

test('Automatische Antwort: der Kartenstart zeigt den geladenen Zustand', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.evaluateOnNewDocument(() => {
    window.awayState = { chat: { enabled: true, mode: 'away', text: 'Weg.' }, revisions: { chat: 'initial' } };
  });
  await openMock(page, 'light', viewports.desktop, '');
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="device"]'));
  assert.equal(await page.$eval(inCard('#btnAwayActive'), (el) => el.hidden), false);
  assert.match(await page.$eval(inCard('#btnAwaySettings'), (el) => el.parentElement.innerText), /An: Eigener Chat/);
});

test('Automatische Antwort: Rechteentzug blendet den Status auch bei verspäteter Antwort aus', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    window.awayState = { chat: { enabled: true }, revisions: { chat: 'initial' } };
  });
  await openMock(page, 'dark', viewports.mobile, 'bereiche');
  await waitForCard(page, '#btnAwayActive:not([hidden])');
  await page.$eval(card, (el) => {
    const callWS = el._hass.callWS.bind(el._hass);
    el._hass.callWS = (msg) => {
      if (msg.type !== 'chatassistant/away_reply/get') return callWS(msg);
      el._hass.callWS = callWS;
      return new Promise((resolve) => { window.finishRead = () => resolve(window.awayState); });
    };
    window.loading = el._loadAwayReply();
    window.uiMock.setAreas(['calls']);
  });
  await waitForCard(page, '#btnAwayActive[hidden]');
  await page.evaluate(async () => { window.finishRead(); await window.loading; });
  assert.equal(await page.$eval(card, (el) => el._away), null);
  await page.evaluate(() => window.uiMock.setAreas(['chat']));
  await waitForCard(page, '#btnAwayActive:not([hidden])');
});

test('Automatische Antwort: Zeitraum und ausgewählte Gruppe im englischen Dialog', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    window.awayState = { modules: ['telegram'], revisions: { chat: 'a', telegram: 'b' } };
  });
  await openMock(page, 'dark', viewports.mobile, 'messenger-suche-info-en');
  await page.$eval(card, (el) => {
    const callWS = el._hass.callWS.bind(el._hass);
    el._hass.callWS = async (msg) => {
      if (msg.type === 'chatassistant/messenger/chats' && msg.module === 'telegram') {
        return { chats: [{ id: 'group', name: 'Team', kind: 'group' }] };
      }
      if (msg.type !== 'chatassistant/away_reply/set') return callWS(msg);
      window.savedReply = msg;
      return { setting: msg.setting };
    };
  });
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="device"]'));
  await page.click(inCard('#btnAwaySettings'));
  await page.waitForSelector('>>> .ca-dialog select');
  await page.select('>>> .ca-dialog select', 'telegram');
  await page.click('>>> [data-act="ok"]');
  await page.waitForSelector('>>> .ca-away-form');
  assert.match(await page.$eval('>>> .ca-dialog h3', (el) => el.innerText), /Automatic reply: Telegram/);
  assert.equal(await page.$eval('>>> .ca-away-period', (el) => el.hidden), true);
  for (const name of ['enabled', 'everyone', 'groups']) {
    assert.equal(await page.$eval(`>>> [data-away="${name}"]`, (el) => el.checked), false);
  }
  await page.click('>>> [data-away="enabled"]');
  await page.click('>>> [value="period"]');
  await page.waitForSelector('>>> .ca-away-period', { visible: true });
  await page.$eval('>>> [data-away="start"]', (el) => { el.value = '2027-01-02T08:30'; });
  await page.$eval('>>> [data-away="end"]', (el) => { el.value = '2027-01-02T11:00'; });
  await page.click('>>> [data-away="groups"]');
  await page.click('>>> [data-away-contact="group"]');
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.savedReply);
  const { target, revision, setting } = await page.evaluate(() => window.savedReply);
  assert.deepEqual([target, revision, setting.groups, setting.everyone, setting.contacts],
    ['telegram', 'b', true, false, ['group']]);
  assert.deepEqual([setting.mode, setting.start, setting.end],
    ['period', '2027-01-02T08:30:00+01:00', '2027-01-02T11:00:00+01:00']);
});

test('Automatische Antwort: keine Einrichtung mit altem Backend', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.evaluateOnNewDocument(() => { window.awayState = null; });
  await openMock(page, 'light', viewports.desktop, '');
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="device"]'));
  assert.equal(await page.$(inCard('#btnAwaySettings')), null);
});

test('Automatische Antwort: nur neue Nachrichten erlauben eine Antwort', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await openMock(page, 'light', viewports.desktop, '');
  await page.click(inCard(peerChat));
  await page.waitForSelector(inCard('#chatDrawer.open'));
  const flags = await page.$eval(card, async (el) => {
    const target = el._chatTarget();
    const flags = [];
    const send = el._hass.connection.sendMessagePromise;
    el._hass.connection.sendMessagePromise = async (msg) => {
      if (msg.type === 'chatassistant/chat_message') flags.push(Boolean(msg.meta?.away_reply));
      return send(msg);
    };
    for (const payload of [{ act: 'typing' }, { edit: { mid: '1', text: 'changed' } }, { text: ' 🤖 Auto' }, { text: 'Hello' }]) {
      await el._deliverChatPayload(payload, target);
    }
    return flags;
  });
  assert.deepEqual(flags, [false, false, false, true]);
  await page.evaluate(() => window.uiMock.emit({
    event_type: 'chat_auto_reply', sender_id: 'ui_demo_workshop', sender_name: 'Werkstatt',
    text: '🤖 Automatische Antwort: Bis morgen.', auto: true,
  }));
  await page.waitForSelector(inCard('.chat-sender .msg-auto'), { visible: true });
  assert.equal(await page.$$eval(inCard('.chat-sender .msg-auto'), (badges) => badges.length), 1);
});

for (const view of ['desktop', 'mobile']) {
  test(`Automatische Antwort: einrichten, 🤖 in der Kopfzeile, per Tipp aus / ${view}`, async (t) => {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    await page.evaluateOnNewDocument(() => {
      window.awayState = { revisions: { chat: 'initial' }, chat: null, people: [{ id: 'u2', name: 'Oma' }], active: [] };
    });
    await openMock(page, 'light', viewports[view], '');
    await page.$eval(card, (el) => {
      const callWS = el._hass.callWS.bind(el._hass);
      const fields = ['enabled', 'text', 'mode', 'start', 'end', 'contacts', 'everyone', 'groups'];
      window.awaySaved = [];
      el._hass.callWS = async (msg) => {
        if (msg.type !== 'chatassistant/away_reply/set') return callWS(msg);
        if (msg.revision !== window.awayState.revisions.chat) throw new Error('stale setting');
        window.awayState.revisions.chat = 'changed';
        // Same rule as the backend: unknown keys are refused
        const extra = Object.keys(msg.setting).filter((k) => !fields.includes(k));
        if (extra.length) throw new Error(`extra keys not allowed: ${extra}`);
        window.awaySaved.push(msg);
        window.awayState.chat = msg.setting;
        window.awayState.active = msg.setting.enabled ? ['chat'] : [];
        return { setting: msg.setting };
      };
    });
    assert.equal(await page.$eval(inCard('#btnAwayActive'), (el) => el.hidden), true);
    await page.click(inCard('#tabSettings'));
    await page.click(inCard('[data-set-tab="device"]'));
    await page.click(inCard('#btnAwaySettings'));
    await page.waitForSelector('>>> .ca-away-form');
    // Every line is a full touch target
    const heights = await page.$$eval('>>> .ca-away-line', (lines) => lines.map((l) => l.getBoundingClientRect().height));
    assert.ok(heights.length && heights.every((h) => h >= 44), String(heights));
    await page.click('>>> [data-away="enabled"]');
    await page.$eval('>>> [data-away="text"]', (el) => { el.value = 'Bin gleich zurück.'; });
    await page.click('>>> [data-away-contact="u2"]');
    if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/away-${view}.png` });
    await page.click('>>> [data-act="ok"]');
    await page.waitForFunction(() => window.awaySaved.length === 1);
    const [saved] = await page.evaluate(() => window.awaySaved);
    assert.deepEqual([saved.target, saved.setting.enabled, saved.setting.text, saved.setting.contacts], ['chat', true, 'Bin gleich zurück.', ['u2']]);
    await page.waitForSelector(inCard('#btnAwayActive:not([hidden])'), { visible: true });
    await page.click(inCard('#btnAwayActive'));
    await page.click('>>> [data-act="ok"]');
    await page.waitForFunction(() => window.awaySaved.length === 2);
    assert.equal((await page.evaluate(() => window.awaySaved))[1].setting.enabled, false);
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot.getElementById('btnAwayActive').hidden, {}, card);
  });
}

test('Automatische Antwort: fehlende und nicht geladene Kontakte bleiben gewählt', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    const base = { enabled: true, text: 'Weg.', mode: 'away', everyone: false };
    window.awaySaved = [];
    window.awayState = {
      revisions: { chat: 'initial', telegram: 'initial' },
      chat: { ...base, contacts: ['u2', 'gone'], groups: false },
      messengers: { telegram: { ...base, contacts: ['c1', 'g1'], groups: true } },
      modules: ['telegram'], people: [{ id: 'u2', name: 'Oma' }], active: ['chat', 'telegram'],
    };
  });
  await openMock(page, 'light', viewports.desktop, '');
  await page.$eval(card, (el) => {
    const callWS = el._hass.callWS.bind(el._hass);
    el._hass.callWS = async (msg) => {
      if (msg.type === 'chatassistant/messenger/chats') {
        if (window.awayOffline) throw new Error('offline');
        return { chats: [], errors: { telegram: 'offline' } };
      }
      if (msg.type !== 'chatassistant/away_reply/set') return callWS(msg);
      window.awaySaved.push(msg);
      return { setting: msg.setting };
    };
  });
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="device"]'));
  const open = async (target) => {
    await page.click(inCard('#btnAwaySettings'));
    await page.waitForSelector('>>> .ca-dialog select');
    await page.select('>>> .ca-dialog select', target);
    await page.click('>>> [data-act="ok"]');
    await page.waitForSelector('>>> .ca-away-form');
  };
  // Own chat: a person whose station is hidden right now stays chosen and can be removed
  await open('chat');
  assert.equal(await page.$eval('>>> [data-away-contact="gone"]', (el) => el.checked), true);
  assert.match(await page.$eval('>>> .ca-away-contacts', (el) => el.textContent), /gone \(nicht gefunden\)/);
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.awaySaved.length === 1);
  assert.deepEqual((await page.evaluate(() => window.awaySaved))[0].setting.contacts, ['u2', 'gone']);
  await page.evaluate(() => {
    window.awayState.messengers.telegram.enabled = false;
    window.awayState.revisions.telegram = 'changed';
  });
  // Messenger list fails: a notice, both saved contacts kept, also with groups off and on again
  await open('telegram');
  assert.equal(await page.$eval('>>> [data-away="enabled"]', (el) => el.checked), false);
  assert.match(await page.$eval('>>> .ca-away-contacts', (el) => el.textContent), /nicht geladen/);
  await page.click('>>> [data-away="groups"]');
  await page.click('>>> [data-away="groups"]');
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.awaySaved.length === 2);
  const [, saved] = await page.evaluate(() => window.awaySaved);
  assert.equal(saved.revision, 'changed');
  assert.deepEqual([saved.target, saved.setting.contacts.sort(), saved.setting.groups], ['telegram', ['c1', 'g1'], true]);
  await page.evaluate(() => { window.awayOffline = true; });
  await open('telegram');
  assert.match(await page.$eval('>>> .ca-away-contacts', (el) => el.textContent), /nicht geladen/);
});

for (const [theme, view] of [['light', 'desktop'], ['dark', 'mobile']]) {
  test(`Messenger-Parität: Anruf, Ablaufzeit, einmal ansehen und Status / ${view}`, async (t) => {
    const page = await openMessengerChat(t, 'telegram', theme, viewports[view], 'parity');
    const snap = (name) => process.env.CA_SHOTS && page.screenshot({ path: `${process.env.CA_SHOTS}/${name}-${view}.png` });
    const commands = () => page.evaluate(() => window.uiMock.parityCommands.splice(0));

    await page.locator(inMessenger('.info-toggle')).click();
    const timer = inMessenger('[data-g="chat-timer"]');
    await page.waitForSelector(timer, { visible: true });
    assert.equal(await page.$eval(timer, (el) => el.textContent), 'Ablaufzeit: 24 Stunden');
    await page.locator(timer).click();
    const select = inMessenger('.ca-dialog-backdrop select');
    assert.equal(await page.$eval(select, (el) => el.value), '86400');
    await snap('timer');
    await page.$eval(select, (el) => { el.value = '604800'; });
    await page.locator(inMessenger('.ca-dialog-backdrop [data-act="ok"]')).click();
    await page.waitForFunction(() => window.uiMock.parityCommands.length);
    assert.equal((await commands())[0].seconds, 604800);
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot.querySelector('chatassistant-messenger')
      .shadowRoot.querySelector('[data-g="chat-timer"]')?.textContent.includes('7 Tage'), {}, card);
    await snap('info');
    await page.locator(inMessenger('.gallery [data-g="close"]')).click();

    const messenger = await page.$(inCard('chatassistant-messenger'));
    await messenger.evaluate((el) => el._setAttach(new File(['x'], 'foto.png', { type: 'image/png' })));
    const once = inMessenger('.once-btn');
    assert.equal(await page.$eval(once, (el) => el.textContent.trim()), 'Einmal ansehen');
    assert.equal(await page.$eval(inMessenger('.attach-bar'), (el) => el.scrollWidth <= el.clientWidth), true);
    await page.locator(once).click();
    assert.equal(await page.$eval(once, (el) => el.getAttribute('aria-pressed')), 'true');
    await snap('einmal');
    await page.locator(inMessenger('.send')).click();
    await page.waitForFunction(() => window.uiMock.parityCommands.length);
    assert.ok((await commands())[0].fields.includes('view_once'));
    await messenger.evaluate((el) => el._setAttach(new File(['x'], 'a.pdf', { type: 'application/pdf' })));
    assert.equal(await page.$(once), null);
    await messenger.evaluate((el) => el._setAttach(new File(['x'], 'b.png', { type: 'image/png' })));
    assert.equal(await page.$eval(once, (el) => el.getAttribute('aria-pressed')), 'false', 'nicht für das nächste Foto merken');
    await messenger.evaluate((el) => el._setAttach(null));

    // One-time text: drawn as a photo, sent as view once, kept nowhere
    await page.locator(inMessenger('.attach')).click();
    await page.locator(inMessenger('[data-loc="once-text"]')).click();
    const textDialog = inMessenger('.rich-attachment');
    const secret = 'Il1O0-Demo https://example.invalid/secret';
    await messenger.evaluate((el, secret) => {
      const sync = el._syncDraftLink.bind(el);
      el._syncDraftLink = (text) => {
        if (text.includes(secret)) el.leakedDraft = true;
        sync(text);
      };
    }, secret);
    const checkDraft = async () => assert.equal(await messenger.evaluate((el) =>
      !el.leakedDraft && !el._draftLink && el.shadowRoot.querySelector('.draft-link-preview').hidden), true);
    await page.type(`${textDialog} textarea`, '   ');
    await page.click(`${textDialog} [type="submit"]`);
    const textError = `${textDialog} .rich-attachment-error`;
    await page.waitForFunction((el) => el.textContent === 'Gib einen Text ein.', {}, await page.$(textError));
    await page.$eval(`${textDialog} textarea`, (el) => { el.value = 'a\n'.repeat(40); });
    await page.click(`${textDialog} [type="submit"]`);
    await page.waitForFunction((el) => el.textContent === 'Der Text hat zu viele Zeilen.', {}, await page.$(textError));
    assert.equal((await commands()).length, 0, 'nothing sent yet');
    const fillSecret = (value) => page.$eval(`${textDialog} textarea`, (el, text) => {
      el.value = text;
      el.dispatchEvent(new Event('input', { bubbles: true }));
    }, value);
    await fillSecret('x'.repeat(501));
    await page.click(`${textDialog} [type="submit"]`);
    await page.waitForFunction((el) => el.textContent.includes('500'), {}, await page.$(textError));
    assert.equal((await commands()).length, 0);
    await fillSecret(secret);
    // Losing the capability must never downgrade an open picture dialog.
    const caps = await messenger.evaluate((el) => {
      const module = el._modules.find(({ key }) => key === 'telegram');
      const previous = module.capabilities;
      module.capabilities = ['delete_for_all'];
      return previous;
    });
    await page.click(`${textDialog} [type="submit"]`);
    await page.waitForFunction((el) => el.textContent.includes('nicht unterstützt'), {}, await page.$(textError));
    assert.deepEqual(await commands(), []);
    await messenger.evaluate((el, previous) => {
      el._modules.find(({ key }) => key === 'telegram').capabilities = previous;
    }, caps);
    await fillSecret(secret);
    assert.ok(await page.$$eval(`${textDialog} button`, (buttons) => buttons.every((b) => b.offsetHeight >= 44)));
    await snap('einmal-text');
    await messenger.evaluate((el) => {
      el.testUpload = el._upload;
      el._upload = async (file, options) => {
        const picture = await createImageBitmap(file);
        const canvas = Object.assign(document.createElement('canvas'), { width: picture.width, height: picture.height });
        const ctx = canvas.getContext('2d');
        ctx.drawImage(picture, 0, 0);
        const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
        let dark = 0;
        for (let i = 0; i < data.length; i += 4) if (data[i] < 128) dark += 1;
        el.testPhoto = { type: file.type, name: file.name, width: picture.width, height: picture.height, dark: dark > 2000,
          once: options.once, caption: options.caption };
        return el.testUpload(file, options);
      };
    });
    await page.click(`${textDialog} [type="submit"]`);
    await page.waitForFunction(() => window.uiMock.parityCommands.length);
    assert.ok((await commands())[0].fields.includes('view_once'));
    await page.waitForFunction((el) => !el.open && !el.childElementCount, {}, await page.$(textDialog));
    assert.deepEqual(await messenger.evaluate((el) => { el._upload = el.testUpload; return el.testPhoto; }),
      { type: 'image/png', name: 'text.png', width: 1080, height: 540, dark: true, once: true });
    await checkDraft();
    assert.equal(await page.evaluate((value) => JSON.stringify({ ...localStorage, ...sessionStorage }).includes(value), secret), false);

    // Without view once: a normal message that is deleted for everyone later
    const abilities = await messenger.evaluate((el) => {
      const module = el._modules.find(({ key }) => key === 'telegram');
      const before = { capabilities: module.capabilities, kind: el._open.kind, timer: module.send_once_text };
      module.send_once_text = true;
      module.capabilities = [...before.capabilities, 'delete_for_all'];
      el._open.kind = 'group';
      return before;
    });
    await page.locator(inMessenger('.attach')).click();
    await page.locator(inMessenger('[data-loc="once-text"]')).click();
    const minutes = `${textDialog} [name="minutes"]`;
    assert.deepEqual(await page.$eval(minutes, (el) => [el.value, ...[...el.options].map((o) => o.textContent)]),
      ['5', '1 Minute', '5 Minuten', '15 Minuten', '60 Minuten']);
    await page.type(`${textDialog} textarea`, secret);
    await page.select(minutes, '15');
    await snap('einmal-text-loeschen');
    await page.click(`${textDialog} [type="submit"]`);
    await page.waitForFunction(() => window.uiMock.parityCommands.length);
    assert.deepEqual(await commands(), [{ type: 'chatassistant/messenger/send_once_text', module: 'telegram',
      chat_id: 'demo-chat', text: secret, minutes: 15 }]);
    await page.waitForFunction((el) => !el.open && !el.childElementCount, {}, await page.$(textDialog));
    await checkDraft();
    await messenger.evaluate((el, before) => {
      const module = el._modules.find(({ key }) => key === 'telegram');
      module.capabilities = before.capabilities;
      module.send_once_text = before.timer;
      el._open.kind = before.kind;
    }, abilities);

    // Straight from the paperclip menu
    const pick = async (name) => {
      await page.locator(inMessenger('.attach')).click();
      await page.waitForSelector(inMessenger('[data-loc="once"]'), { visible: true });
      await snap('einmal-menue');
      const [chooser] = await Promise.all([page.waitForFileChooser(), page.click(inMessenger('[data-loc="once"]'))]);
      await chooser.accept([join(import.meta.dirname, name)]);
    };
    await pick('package.json');
    assert.equal(await messenger.evaluate((el) => el._attach), null, 'never as a permanent file');
    // The notice sits above the field and may cover the paperclip: close it first
    const notice = await page.waitForSelector(inMessenger('.ca-toast.error'), { visible: true });
    assert.equal(await notice.$eval('span', (el) => el.textContent), 'Einmal ansehen geht nur mit Fotos und Videos.');
    await page.click(inMessenger('.ca-toast.error button'));
    await page.waitForSelector(inMessenger('.ca-toast.error'), { hidden: true });
    await pick('friend-qr.png');
    await page.waitForSelector(once);
    assert.equal(await page.$eval(once, (el) => el.getAttribute('aria-pressed')), 'true');
    // The proxy refuses the photo, a smaller JPEG follows by itself
    const sent = await messenger.evaluate(async (el) => {
      const hass = el._hass;
      const canvas = Object.assign(document.createElement('canvas'), { width: 1000, height: 1000 });
      const ctx = canvas.getContext('2d');
      const noise = ctx.createImageData(1000, 1000);
      noise.data.forEach((_, i) => { noise.data[i] = i % 4 === 3 ? 255 : Math.random() * 255; });
      ctx.putImageData(noise, 0, 0);
      const photo = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
      const files = [];
      el._hass = { fetchWithAuth: async (_url, { body }) => {
        const file = body.get('file');
        files.push([file.type, file.size <= 900 * 1024, body.get('view_once')]);
        return new Response('{}', { status: files.length === 1 ? 413 : 200 });
      } };
      const ok = await el._upload(new File([photo], 'gross.png', { type: 'image/png' }), { once: true });
      el._hass = hass;
      return { ok, files };
    });
    assert.deepEqual(sent, { ok: true, files: [['image/png', false, '1'], ['image/jpeg', true, '1']] });
    await messenger.evaluate((el) => { el._setAttach(null); el._closeChat(); });

    const call = { type: 'call', module: 'telegram', id: 'c1', chat_id: '1', name: 'Anna <Demo>', video: true, can_reject: true };
    await page.evaluate((event) => window.uiMock.emitMessenger(event), { ...call, state: 'ringing' });
    const reject = inMessenger('.call-reject');
    await page.waitForSelector(reject, { visible: true });
    await snap('anruf');
    await page.locator(reject).click();
    assert.deepEqual(await commands(), [{ type: 'chatassistant/messenger/call_reject', module: 'telegram', call_id: 'c1' }]);
    await page.evaluate((event) => window.uiMock.emitMessenger(event), { ...call, state: 'ended' });
    await page.waitForSelector(reject, { hidden: true });

    await page.locator(inMessenger('.status-btn')).click();
    await page.waitForSelector(inMessenger('.status-item'), { visible: true });
    assert.deepEqual(await page.$$eval(inMessenger('.status-group h4 > span:last-child'), (els) => els.map((el) => el.textContent)),
      ['Mein Status', 'Anna <Demo>']);
    await page.waitForFunction((host) => document.querySelector(host).shadowRoot.querySelector('chatassistant-messenger')
      .shadowRoot.querySelector('.status-item img')?.naturalWidth > 0, {}, card);
    const statusPhoto = inMessenger('.status-item .ca-chat-photo');
    await checkPhotoViewer(page, statusPhoto, inMessenger('.status-dialog .ca-dialog-backdrop .ca-dialog'), viewports[view].hasTouch);
    assert.ok(await page.$(inMessenger('.status-dialog[open] .ca-chat-photo:focus')));
    assert.equal(await messenger.evaluate((chat) => {
      const row = document.createElement('div');
      row.innerHTML = chat._msgHtml({ module: 'telegram', chat_id: 'demo', id: 'once', media: 'photo',
        album_id: 'private', view_once: true });
      return !!row.querySelector('[data-media], [data-album], .ca-chat-photo, .msg-forward');
    }), false, 'view-once photos must not load, open, group or forward');
    await snap('status');
    await page.locator(inMessenger('[data-status="new"]')).click();
    await page.type(inMessenger('.status-form textarea'), 'Hallo');
    await page.locator(inMessenger('[data-status="publish"]')).click();
    assert.equal(await page.$eval(inMessenger('.status-error'), (el) => el.textContent), 'Telegram braucht ein Foto.');
    const file = await page.$(inMessenger('.status-form input'));
    await file.uploadFile(join(import.meta.dirname, 'camera-poster.png'));
    await snap('status-neu');
    await page.locator(inMessenger('[data-status="publish"]')).click();
    await page.waitForSelector(inMessenger('.status-dialog .ca-dialog-backdrop'), { visible: true });
    await snap('status-frage');
    assert.deepEqual(await commands(), [], 'vor der Bestätigung nichts senden');
    await page.locator(inMessenger('.status-dialog .ca-dialog-backdrop [data-act="ok"]')).click();
    await page.waitForFunction(() => window.uiMock.parityCommands.length);
    assert.deepEqual((await commands())[0].fields, ['file', 'caption', 'status']);
    await page.waitForSelector(inMessenger('[data-status="delete"]'), { visible: true });
    await page.locator(inMessenger('[data-status="delete"]')).click();
    await page.locator(inMessenger('.status-dialog .ca-dialog-backdrop [data-act="ok"]')).click();
    await page.waitForFunction(() => window.uiMock.parityCommands.length);
    assert.equal((await commands())[0].status_id, '9');
  });
}

test('Babyphone auf dem Handy: ohne Ton vom Mikrofon heilt es selbst, warnt ehrlich und startet neu', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', viewports.mobile, '');
  await waitForStart(page);
  page.setDefaultTimeout(20000);
  const baby = selector => `body > div >>> dialog.baby-sender ${selector}`;
  // A worklet that delivers nothing, like the stuck iOS graph. The clock runs
  // eight times faster, so each stage and the warning come within seconds.
  await page.evaluate(() => {
    const now = performance.now.bind(performance);
    performance.now = () => now() * 8;
    window.uiDeliver = false;
    window.uiCaptures = 0;
    window.uiNodes = [];
    window.AudioWorkletNode = function (ctx) {
      const node = ctx.createGain();
      let timer;
      node.port = { postMessage() {}, close() { clearInterval(timer); }, onmessage: null };
      timer = setInterval(() => {
        if (window.uiDeliver) node.port.onmessage?.({ data: new Float32Array(16000) });
      }, 125);
      window.uiNodes.push(ctx);
      return node;
    };
    window.Worker = class {
      constructor() { setTimeout(() => this.onmessage?.({ data: { ready: true } }), 10); }
      postMessage() {}
      terminate() {}
    };
    const canvas = document.createElement('canvas');
    window.uiVideo = canvas.captureStream(5).getVideoTracks()[0];
    navigator.mediaDevices.getUserMedia = async constraints => {
      window.uiCaptures++;
      const audio = new AudioContext();
      const tone = audio.createOscillator();
      const out = audio.createMediaStreamDestination();
      tone.connect(out);
      tone.start();
      return new MediaStream([...out.stream.getAudioTracks(), ...(constraints.video ? [window.uiVideo] : [])]);
    };
    const button = document.createElement('button');
    button.id = 'uiBaby';
    button.textContent = 'Babyphone';
    document.body.prepend(button);
  });
  const start = await page.$(card);
  await page.$eval('#uiBaby', (button, el) => {
    button.onclick = () => el._babyphoneController().start(
      { sensitivity: 60, duration: 1, cooldown: 5, detect: ['baby'] }, new AudioContext());
  }, start);
  await page.click('#uiBaby');
  await page.waitForFunction(() => {
    const host = [...document.body.children].find(el => el.shadowRoot?.querySelector('dialog.baby-sender'));
    return host?.shadowRoot.querySelector('[data-state]')?.textContent.includes('kein Ton vom Mikrofon');
  });
  const panel = await page.evaluate(() => {
    const root = [...document.body.children].find(el => el.shadowRoot?.querySelector('dialog.baby-sender')).shadowRoot;
    const restart = root.querySelector('[data-restart]');
    const box = restart.getBoundingClientRect();
    return {
      pill: root.querySelector('[data-pill]').textContent,
      restart: !restart.hidden && restart.textContent, width: box.width, height: box.height, right: box.right,
      audio: root.querySelector('[data-audio]').textContent,
      contexts: new Set(window.uiNodes).size, nodes: window.uiNodes.length, captures: window.uiCaptures,
      video: root.querySelector('[data-preview]').srcObject?.getVideoTracks()[0] === window.uiVideo,
    };
  });
  assert.equal(panel.pill, 'Pausiert');
  assert.equal(panel.restart, 'Neu starten');
  assert.ok(panel.height >= 36 && panel.right <= viewports.mobile.width, JSON.stringify(panel));
  assert.match(panel.audio, /^Audio: running · Audiouhr läuft · \d+ Hz · letztes Fenster noch keins$/);
  // The repair reached a new context and a new microphone. A standing audio
  // clock may skip the rebuild on the old context. The camera stayed.
  assert.ok(panel.nodes >= 3 && panel.contexts >= 2 && panel.captures >= 2, JSON.stringify(panel));
  assert.equal(panel.video, true);
  // Sound comes back with the tap, not before it: the card would then notice
  // by itself and take the button away.
  await page.$eval(baby('[data-restart]'), button =>
    button.addEventListener('click', () => { window.uiDeliver = true; }, { capture: true, once: true }));
  await page.tap(baby('[data-restart]'));
  await page.waitForFunction(() => {
    const root = [...document.body.children].find(el => el.shadowRoot?.querySelector('dialog.baby-sender'))?.shadowRoot;
    return root?.querySelector('[data-pill]').textContent === 'Aktiv' && root.querySelector('[data-restart]').hidden;
  });
  await page.waitForFunction(() => /letztes Fenster vor \d+ s$/.test([...document.body.children]
    .find(el => el.shadowRoot?.querySelector('dialog.baby-sender')).shadowRoot.querySelector('[data-audio]').textContent));
  await page.$eval(card, el => el._babyphoneController().close());
});

test('Startseite zeigt laufende Babyphones als Kachel und öffnet sie mit einem Tipp', async (t) => {
  for (const theme of themes) {
    for (const [view, viewport] of Object.entries(viewports)) {
      const context = await browser.createBrowserContext();
      t.after(() => context.close());
      const page = await context.newPage();
      await openMock(page, theme, viewport, 'startseite');
      const event = (action) => page.$eval(card, (el, action) => el._babyphoneController()
        .event({ action, source: 'ui_demo_workshop', token: 'demo' }), action);
      const tile = inCard('[data-baby-live="ui_demo_workshop"]');
      assert.equal(await page.$(tile), null);
      await event('online');
      await page.waitForSelector(tile, { visible: true });
      const read = () => page.$eval(tile, (el) => {
        const box = el.getBoundingClientRect(), outer = el.parentElement.getBoundingClientRect();
        return { text: el.textContent.replace(/\s+/g, ' ').trim(), live: el.classList.contains('live'),
          height: box.height, wide: box.width >= outer.width - 40, inside: box.right <= innerWidth };
      });
      let state = await read();
      assert.match(state.text, /^Babyphone läuft · .+ Tippen zum Ansehen und Hören$/);
      assert.ok(state.live && state.wide && state.inside && state.height >= 44, JSON.stringify(state));
      assert.match(await page.$eval(inCard(`.ca-row:has(${peerActions})`), el => el.textContent), /· Babyphone läuft/);
      if (process.env.CA_UI_TILE_DIR) await page.screenshot({ path: join(process.env.CA_UI_TILE_DIR, `${view}-${theme}.png`) });
      await event('offline');
      state = await read();
      assert.match(state.text, /Verbindung unterbrochen$/);
      assert.equal(state.live, false);
      await event('online');
      await page.$eval(card, (el) => { el._babyphoneController().watch = (...args) => { window.uiWatched = args; }; });
      await page.click(tile);
      assert.deepEqual(await page.evaluate(() => window.uiWatched), ['ui_demo_workshop', 'demo']);
      await event('stop');
      assert.equal(await page.$(tile), null);
    }
  }
});

for (const theme of themes) {
  test(`Reolink camera talk / mobile / ${theme}`, async (t) => {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    await openMock(page, theme, { ...viewports.mobile, width: 360 }, 'kameras');
    await page.locator(inCard('[id="cam:demo_yard"]')).click();
    await page.$eval(card, el => {
      const room = window.room = { starts: [], stops: 0, tracks: [] };
      const hass = el._hass;
      const subscribe = hass.connection.subscribeMessage.bind(hass.connection);
      hass.connection.subscribeMessage = async (update, message, options) => {
        if (message.type !== 'chatassistant/camera_talk') return subscribe(update, message, options);
        room.starts.push(message);
        if (room.busy) throw { code: 'busy' };
        room.update = update;
        update({ phase: 'live' });
        return async () => { room.stops++; };
      };
      const call = hass.callWS.bind(hass);
      hass.callWS = async message => {
        if (message.type !== 'chatassistant/camera_talk_audio') return call(message);
        room.bytes = atob(message.pcm).length;
      };
      navigator.mediaDevices.getUserMedia = async () => {
        if (room.denied) throw new DOMException('Denied', 'NotAllowedError');
        const stream = new AudioContext().createMediaStreamDestination().stream;
        room.tracks.push(stream.getAudioTracks()[0]);
        return stream;
      };
      el._rt.cameras.find(c => c.id === 'demo_yard').can_talk = true;
      el._syncCameraTabs();
    });
    const talk = inCard('#cameraTalk');
    const half = inCard('#cameraHalfDuplex');
    const sound = inCard('#cameraSound');
    const input = inCard('#cameraSay input');
    const send = inCard('#cameraSay button');
    const video = inCard('ha-camera-stream >>> ha-web-rtc-player >>> video');
    const click = selector => page.$eval(selector, el => el.click());
    const muted = () => page.$eval(video, el => el.muted);
    const value = () => page.$eval(input, el => el.value);
    await page.waitForSelector(half, { visible: true });
    await page.waitForSelector(video);
    await page.$eval(video, el => el.mock.playing());
    for (const selector of [talk, half, sound, input, send]) {
      assert.ok(await page.$eval(selector, el => {
        const { width, height, left, right } = el.getBoundingClientRect();
        return width >= 44 && height >= 44 && left >= 0 && right <= innerWidth
          && document.documentElement.scrollWidth <= innerWidth;
      }), selector);
    }
    const setHalf = checked => page.$eval(half, (el, active) => {
      el.checked = active;
      el.dispatchEvent(new Event('change'));
    }, checked);
    await setHalf(true);
    await page.tap(sound);
    assert.equal(await muted(), false);
    await page.tap(talk);
    await page.waitForFunction(() => window.room.bytes === 4096);
    assert.equal(await muted(), true);
    assert.equal(await page.$eval(talk, el => el.getAttribute('aria-pressed')), 'true');
    await setHalf(false);
    assert.equal(await muted(), false);
    await setHalf(true);
    assert.equal(await muted(), true);
    await page.$eval(video, el => { el.muted = false; el.dispatchEvent(new Event('volumechange')); });
    assert.equal(await muted(), true);
    await click(sound);
    await click(sound);
    assert.equal(await muted(), true);
    await click(talk);
    assert.equal(await muted(), false);
    assert.deepEqual(await page.evaluate(() => [room.stops, room.tracks[0].readyState]), [1, 'ended']);

    await page.evaluate(() => { room.denied = true; });
    await click(talk);
    await page.waitForFunction(() => document.querySelector('chatassistant-card')._uiRoot()
      .textContent.includes('Mikrofon nicht verfügbar'));
    assert.equal(await page.evaluate(() => room.starts.length), 1);
    await page.evaluate(() => { room.denied = false; room.busy = true; });
    await page.type(input, 'Guten Tag');
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => document.querySelector('chatassistant-card')._uiRoot()
      .textContent.includes('An dieser Kamera spricht gerade jemand.'));
    assert.equal(await value(), 'Guten Tag');
    await page.evaluate(() => { room.busy = false; });
    await click(send);
    assert.equal(await muted(), true);
    await page.evaluate(() => room.update({ phase: 'failed' }));
    assert.equal(await value(), 'Guten Tag');
    await click(send);
    await page.$eval(card, el => el._hass.connection.dispatchEvent(new Event('disconnected')));
    assert.equal(await value(), 'Guten Tag');
    assert.equal(await muted(), false);
    await click(send);
    await page.evaluate(() => room.update({ phase: 'ended' }));
    assert.equal(await value(), '');
    assert.equal(await page.evaluate(() => room.tracks.length), 1);

    await click(talk);
    await waitForCard(page, '#cameraTalk[aria-pressed="true"]');
    await page.$eval(card, el => el._hass.connection.dispatchEvent(new Event('disconnected')));
    assert.equal(await page.evaluate(() => room.tracks.at(-1).readyState), 'ended');
    await click(talk);
    await waitForCard(page, '#cameraTalk[aria-pressed="true"]');
    await page.evaluate(() => window.uiStopCamera());
    assert.equal(await page.evaluate(() => room.tracks.at(-1).readyState), 'ended');
    assert.ok(await page.$eval(talk, el => el.disabled));
    assert.ok(await page.$eval(send, el => el.disabled));
    await click(inCard('#cameraResume'));
    assert.ok(await page.$eval(talk, el => !el.disabled));
    assert.deepEqual(errors, []);
  });
}

test('Übersetzen an der Tür in Kameraansicht und Klingelfenster', async (t) => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'uebersetzen');
  const talking = () => page.evaluate(() => window.uiMock.subscribed('chatassistant/door_translate'));
  const run = async (at) => {
    await page.waitForSelector(at('#cameraTranslateOpen'), { visible: true });
    await page.$eval(at('#cameraTranslateOpen'), (el) => el.click());
    await page.waitForSelector(at('#cameraTranslate [data-language=pl]'), { visible: true });
    await page.$eval(at('#cameraTranslate [data-language=pl]'), (el) => el.click());
    await page.waitForFunction(() => window.uiMock.subscribed('chatassistant/door_translate'));
    assert.match(await page.$eval(at('.ca-translate-log'), (el) => el.innerText), /Ich habe ein Paket/);
    assert.ok(await page.$eval(at('#cameraQuick button'), (el) => el.disabled), 'Kurzantworten warten so lange');
  };
  await page.locator(inCard('[id="cam:demo_front"]')).click();
  await run(inCard);
  await page.click(inCard('#tabStations'));
  await page.waitForFunction(() => !window.uiMock.subscribed('chatassistant/door_translate'));

  await page.evaluate(() => { window.uiMock.leaveCard(); window.uiMock.ringDoorbell(); });
  await run(inDock);
  // A second ring keeps the conversation, closing the window ends it.
  await page.evaluate(() => window.uiMock.ringDoorbell());
  assert.ok(await talking());
  assert.match(await page.$eval(inDock('.ca-translate-log'), (el) => el.innerText), /Ich habe ein Paket/);
  await page.$eval(inDock('#doorbellClose'), (el) => el.click());
  await page.waitForFunction(() => !window.uiMock.subscribed('chatassistant/door_translate'));
});

for (const [size, viewport] of Object.entries(viewports)) {
  for (const theme of themes) {
    test(`shared chat sensors / ${size} / ${theme}`, async (t) => {
      const context = await browser.createBrowserContext();
      t.after(() => context.close());
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await openMock(page, theme, viewport, 'chat-tiles');
      const mobile = size === 'mobile';
      const press = async selector => {
        const target = inCard(selector);
        await page.waitForSelector(target, { visible: true });
        const box = await page.$eval(target, el => {
          const { width, height, left, right } = el.getBoundingClientRect();
          return { width, height, left, right };
        });
        assert.ok(box.width >= 44 && box.height >= 44 && box.left >= 0 && box.right <= viewport.width,
          selector + JSON.stringify(box));
        await (mobile ? page.tap(target) : page.click(target));
      };
      const shot = async name => {
        assert.ok(await page.$eval(card, el => document.documentElement.scrollWidth <= innerWidth
          && [...el.shadowRoot.querySelectorAll('.ca-contacts, .ca-row, .ca-dialog, .ca-sensor-list')]
            .every(node => node.scrollWidth <= node.clientWidth + 1)));
        if (process.env.CA_UI_SHOTS) {
          await page.evaluate(() => window.scrollTo(0, 0));
          await page.evaluate(() => document.fonts.ready);
          await page.screenshot({ path: join(process.env.CA_UI_SHOTS, `chat-${name}-${size}-${theme}.png`), fullPage: true });
        }
      };
      const values = selector => page.$$eval(inCard(selector + ' [data-reading]'), els => els.map(el => el.textContent));
      const popup = '.ca-sensor-list';
      const tile = '.ca-readings';
      const cancel = '.ca-dialog [data-act=cancel]';
      const save = '.ca-dialog [data-act=ok]';
      await waitForCard(page, '[data-layout=list][aria-pressed=true]');
      if (mobile) await press('[data-row-more=friend_home]');
      await shot('list');
      await press('[data-friend-menu=home]');
      await page.select(inCard('.ca-dialog select'), 'sensors');
      await press(save);
      await waitForCard(page, popup);
      assert.deepEqual(await values(popup), ['21 °C', '45 %', 'Aus', 'Nicht verfügbar']);
      await press(cancel);
      if (mobile) await press('[data-row-more=friend_home]');
      await press('[data-layout=tiles]');
      await waitForCard(page, tile);
      assert.equal((await page.$$(inCard(tile))).length, 1);
      assert.deepEqual(await values(tile), ['21 °C', '45 %', 'Aus']);
      await shot('tiles');
      await press(tile);
      await shot('popup');
      await press('.ca-sensor-row:nth-child(4) [data-step="-1"]');
      await page.keyboard.press('ArrowUp');
      await page.$eval(card, el => {
        const hass = el.hass || el._hass;
        el.hass = { ...hass, states: { ...hass.states, 'sensor.ui_demo_temperature': { state: '22', attributes: { unit_of_measurement: '°C' } } } };
      });
      assert.deepEqual(await values(popup), ['22 °C', 'Nicht verfügbar', '45 %', 'Aus']);
      assert.deepEqual(await values(tile), ['22 °C', '45 %', 'Aus']);
      assert.equal(await page.$eval(card, el => el.shadowRoot.activeElement.closest('[data-index]').dataset.index), '1');
      await press(save);
      await page.waitForFunction(() => {
        const root = document.querySelector('chatassistant-card').shadowRoot;
        return root.activeElement === root.querySelector('.ca-readings')
          && root.activeElement?.innerText.includes('Wassertank');
      });
      await page.reload();
      await waitForCard(page, tile);
      assert.deepEqual(await values(tile), ['21 °C', 'Nicht verfügbar', '45 %']);
      await press(tile);
      await page.evaluate(() => window.uiMock.clearSensors());
      await page.waitForSelector(inCard(popup), { hidden: true });
      await page.waitForSelector(inCard(tile), { hidden: true });
      await press('[data-layout=list]');
      await waitForCard(page, '[data-layout=list][aria-pressed=true]');
      assert.deepEqual(errors, []);
    });
  }
}

test('shared chat sensors / chat-only access at 320px, English and revocation', async t => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'dark', { ...viewports.mobile, width: 320 }, 'chat-only');
  const action = inCard('[data-sensors=home]');
  await page.tap(inCard('[data-row-more=friend_home]'));
  await page.waitForSelector(action, { visible: true });
  assert.equal(await page.$(inCard('[data-friend-menu]')), null);
  assert.equal(await page.$eval(action, el => el.title), 'Shared sensors');
  await page.tap(action);
  await waitForCard(page, '.ca-sensor-list');
  assert.equal(await page.$(inCard('[data-step]')), null);
  assert.match(await page.$eval(inCard('.ca-sensor-list'), el => el.innerText), /Unavailable/);
  const fits = () => page.$eval(card, el => document.documentElement.scrollWidth <= innerWidth
    && [...el.shadowRoot.querySelectorAll('.ca-contacts, .ca-row, .ca-readings, .ca-dialog, .ca-sensor-list')]
      .every(node => node.scrollWidth <= node.clientWidth + 1));
  assert.ok(await fits());
  await page.keyboard.press('Escape');
  await page.tap(inCard('[data-layout=tiles]'));
  await waitForCard(page, '.ca-readings');
  assert.ok(await fits());
  await page.tap(action);
  await waitForCard(page, '.ca-sensor-list');
  await page.evaluate(() => window.uiMock.setAreas(['babyphone']));
  await page.waitForSelector(inCard('.ca-sensor-list'), { hidden: true });
  assert.equal(await page.$(inCard('[data-reading]')), null);
});

test('shared chat controls / mobile tiles, popup, keyboard, real state and failure', async t => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await openMock(page, 'dark', { ...viewports.mobile, width: 320 }, 'chat-only');
  await page.tap(inCard('[data-layout=tiles]'));
  await waitForCard(page, '.ca-readings');
  await page.$eval(card, el => {
    const hass = el._hass;
    const callWS = hass.callWS.bind(hass);
    window.commands = [];
    hass.callWS = async msg => {
      if (msg.type !== 'chatassistant/friends/control') return callWS(msg);
      window.commands.push(msg);
      if (msg.operation === 'stop') throw new Error('failed');
    };
    el._friends.find(friend => friend.friend_id === 'home').sensors = [
      { name: 'Lamp <1>', key: '1'.repeat(32), entity_id: 'switch.test', control: 'switch' },
      { name: 'Blind', key: '2'.repeat(32), entity_id: 'cover.test', control: 'cover', actions: ['open', 'close', 'stop'] },
      { name: 'Read only', key: '3'.repeat(32), entity_id: 'binary_sensor.test' },
      { name: 'Temperature', key: '4'.repeat(32), entity_id: 'sensor.test' },
    ];
    el.hass = { ...hass, states: { ...hass.states, 'switch.test': { state: 'off' },
      'cover.test': { state: 'closed' } } };
    el._updateView();
  });
  const tile = '.ca-readings ';
  const popup = '.ca-sensor-list ';
  const on = '[data-operation="on"]';
  await waitForCard(page, tile + on);
  assert.equal(await page.$eval(inCard(tile + on), el => el.getAttribute('aria-label')), 'Lamp <1> · Turn on');
  assert.equal(await page.$(inCard('.ca-readings button button')), null);
  const check = async selector => {
    const targets = await page.$$eval(inCard(selector + '[data-operation]'), buttons =>
      buttons.map(el => {
        const { width, height, left, right } = el.getBoundingClientRect();
        return width >= 44 && height >= 44 && left >= 0 && right <= innerWidth;
      }));
    assert.deepEqual(targets, Array(5).fill(true));
  };
  await check(tile);
  await page.tap(inCard(tile + on));
  assert.equal(await page.$(inCard('.ca-sensor-list')), null);
  assert.equal(await page.$eval(inCard(tile + '[data-reading]'), el => el.textContent), 'Off');
  await page.tap(inCard(tile + '[data-sensors]'));
  await waitForCard(page, popup + on);
  await check(popup);
  const focused = () => page.$eval(card, el => el.shadowRoot.activeElement.dataset.step);
  assert.equal(await focused(), '1');
  await page.focus(inCard(popup + '.ca-sensor-row:nth-child(2) [data-step="-1"]'));
  await page.keyboard.press('ArrowUp');
  assert.equal(await focused(), '1');
  await page.keyboard.press('ArrowDown');
  await page.focus(inCard(popup + '[data-operation="stop"]'));
  await page.keyboard.press('Enter');
  await waitForCard(page, '.ca-toast.error');
  assert.match(await page.$eval(inCard('.ca-toast.error'), el => el.innerText), /not confirmed/);
  assert.deepEqual(await page.evaluate(() => window.commands), [
    { type: 'chatassistant/friends/control', friend_id: 'home', key: '1'.repeat(32), operation: 'on' },
    { type: 'chatassistant/friends/control', friend_id: 'home', key: '2'.repeat(32), operation: 'stop' },
  ]);
  await page.$eval(card, el => {
    el.hass = { ...el._hass, states: { ...el._hass.states, 'switch.test': { state: 'on' },
      'cover.test': { state: 'unavailable' } } };
  });
  for (const selector of [tile, popup]) {
    assert.equal(await page.$eval(inCard(selector + '[data-reading]'), el => el.textContent), 'On');
    assert.equal((await page.$$(inCard(selector + '[data-operation]:disabled'))).length, 3);
  }
  assert.deepEqual(errors, []);
});

test('shared chat controls / cover actions match the source in tiles and popup', async t => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, 'light', viewports.mobile, 'chat-only');
  await page.tap(inCard('[data-layout=tiles]'));
  await waitForCard(page, '.ca-readings');
  await page.$eval(card, el => {
    el._friends.find(friend => friend.friend_id === 'home').sensors = [
      { name: 'Shade', key: '1'.repeat(32), entity_id: 'cover.test', control: 'cover', actions: ['open', 'close'] },
    ];
    el.hass = { ...el._hass, states: { ...el._hass.states, 'cover.test': { state: 'closed' } } };
    el._updateView();
  });
  const actions = async selector => {
    await waitForCard(page, selector + ' [data-operation]');
    return page.$$eval(inCard(selector + ' [data-operation]'), buttons => buttons.map(el => el.dataset.operation));
  };
  assert.deepEqual(await actions('.ca-readings'), ['open', 'close']);
  await page.tap(inCard('.ca-readings [data-sensors]'));
  assert.deepEqual(await actions('.ca-sensor-list'), ['open', 'close']);
});

for (const theme of themes) test(`Ring picture at 360 px in ${theme}`, async t => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, theme, { ...viewports.mobile, width: 360 }, 'kameras');
  await page.evaluate(() => { window.ringPhoto = '/api/chatassistant/snapshot/door_demo.jpg'; });
  await page.click(inCard('[id="cam:demo_front"]'));
  await waitForCard(page, '.ca-ring-photo img[src]');
  await page.$eval(inCard('#cameraHistoryTitle'), el => el.click());
  assert.ok(await page.$eval(inCard('.ca-camera-events'), el => el.getBoundingClientRect().right <= 360));
  assert.match(await page.$eval(inCard('.ca-camera-events'), el => el.textContent), /Chat 2 · Fehlgeschlagen/);
  await page.$eval(inCard('.ca-ring-photo'), el => { el.scrollIntoView(); el.focus(); });
  await page.keyboard.press('Enter');
  await waitForCard(page, '.ca-dialog-img');
  await page.$eval(inCard('.ca-dialog-img'), img => img.decode());
  await page.click(inCard('.ca-dialog [data-act="cancel"]'));
  assert.equal(await page.evaluate(() => window.deletedRing), undefined);
  await page.click(inCard('.ca-ring-photo'));
  await page.click(inCard('.ca-dialog [data-act="ok"]'));
  await page.waitForFunction(() => window.deletedRing === 'door_demo.jpg');
  await page.waitForSelector(inCard('.ca-ring-photo'), { hidden: true });
});

for (const theme of themes) test(`Ring link at 360 px in ${theme}`, async t => {
  const context = await browser.createBrowserContext();
  t.after(() => context.close());
  const page = await context.newPage();
  await openMock(page, theme, { ...viewports.mobile, width: 360 }, 'kameras');
  const base = page.url();
  const open = (id, ring) => page.goto(`${base}&ca_tab=cam%3A${id}&ca_ring=${ring}`);
  const unlocks = () => page.evaluate(() => window.uiMock.cameraCommands.filter(
    cmd => cmd.type === 'chatassistant/camera_unlock').length);
  await open('demo_front', 'a');
  await page.waitForSelector(inCard('.ca-camera-events tr[aria-current="true"]'), { visible: true });
  assert.equal(await unlocks(), 0);
  await page.click(inCard('#cameraUnlock'));
  await page.waitForSelector(inCard('.ca-dialog [data-act="cancel"]'), { visible: true });
  assert.equal(await unlocks(), 0);
  await page.click(inCard('.ca-dialog [data-act="cancel"]'));
  assert.equal(await unlocks(), 0);

  const navigate = ring => page.evaluate(value => {
    const url = new URL(location.href);
    url.searchParams.set('ca_ring', value);
    history.pushState(null, '', url);
    window.dispatchEvent(new Event('location-changed'));
  }, ring);
  await navigate('b');
  await page.waitForFunction(host => document.querySelector(host).shadowRoot
    .querySelector('.ca-camera-events [aria-current] td:last-child')?.textContent === '3', {}, card);
  await navigate('expired');
  await page.waitForSelector(inCard('.ca-camera-events tr[aria-current]'), { hidden: true });
  await navigate('a');
  await page.waitForSelector(inCard('.ca-camera-events tr[aria-current="true"]'), { visible: true });
  assert.equal(await unlocks(), 0);

  await open('demo_front', 'expired');
  await waitForCard(page, '.ca-camera-events td');
  await waitForCard(page, '.doorbell-player webrtc-camera');
  assert.equal(await page.$(inCard('.ca-camera-events tr[aria-current]')), null);
  assert.equal(await page.$eval(inCard('.ca-camera-history'), history => history.open), false);
  assert.equal(await unlocks(), 0);

  await open('unknown', 'a');
  await waitForCard(page, '[id="cam:demo_front"]');
  assert.equal(await page.$(inCard('.ca-camera-view')), null);
  assert.equal(await unlocks(), 0);
});

for (const [label, viewport] of [['mobile', { width: 390, height: 844 }], ['desktop', { width: 1280, height: 800 }]]) {
  test(`Door visit view with the backend feed / ${label}`, async t => {
    const context = await browser.createBrowserContext();
    t.after(() => context.close());
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await openMock(page, 'light', { ...viewport, deviceScaleFactor: 1 }, 'kameras');
    await page.$eval(card, el => {
      const hass = el._hass;
      const original = hass.callWS;
      const subscribe = hass.connection.subscribeMessage.bind(hass.connection);
      const camera = {
        id: 'demo_front', kind: 'doorbell', name: 'Haustür', enabled: true,
        mode: 'autonomous', talkback: true, can_talk: true, quick: ['Gleich da'],
      };
      window.visitActions = [];
      hass.callWS = async request => {
        if (request.type === 'chatassistant/door_flow') {
          if (request.action === 'list') return [camera];
          return [{ id: camera.id, name: camera.name, mode: camera.mode, missing: '', missing_all: [] }];
        }
        if (request.type === 'chatassistant/cameras') return { cameras: [camera] };
        if (request.type === 'chatassistant/door_visit') window.visitActions.push(request.action);
        return original(request);
      };
      hass.connection.subscribeMessage = async (receive, request) => {
        if (request.type === 'chatassistant/door_visit') {
          window.visit = receive;
          return async () => { window.visit = null; };
        }
        if (request.type === 'chatassistant/camera_prepare') {
          window.visitActions.push([request.talkback, request.index]);
          return async () => {};
        }
        return subscribe(receive, request);
      };
      // The full state DoorVisit.publish() sends to a watching station.
      window.feed = over => window.visit({
        phase: 'autonomous', owner: false, peer: false, speaking: false, can_talk: false,
        lines: [], quick: camera.quick, kind: 'unknown', choices: [], route_failed: false,
        chat_failed: false, activity: 'play', outcome: 'unanswered', transcript_consent: false, ...over,
      });
      window.rings = 0;
      window.doRing = () => {
        const rt = window.__caRuntime;
        rt.cameras = [camera];
        rt.showDoorbell({
          event_id: String(++window.rings), profile_id: camera.id, title: camera.name,
          camera_entity: 'camera.demo_front', adapter: 'eufy', door_assistant: true,
        });
      };
    });
    const status = inDock('#dockDoorbell .doorbell-clock');
    const said = inDock('#doorVisit [role=status]');
    const take = inDock('#doorVisit [data-take]');
    const text = selector => page.$eval(selector, el => el.textContent);
    const ring = async () => {
      await page.evaluate(() => window.doRing());
      await page.waitForFunction(() => !!window.visit);
      await page.evaluate(() => window.feed({}));
    };
    await ring();
    for (const [activity, words] of [['play', 'spricht'], ['listen', 'hört zu'], ['busy', 'denkt nach']]) {
      await page.evaluate(activity => window.feed({ activity }), activity);
      assert.equal(await text(status), `Assistent ${words}`);
      assert.equal(await text(said), '');
    }

    // The sentence shows only with consent, as text, and goes with the consent.
    const sentence = 'Hallo, ich bringe ein Paket für die Nachbarn <img src=x onerror="window.injected=1"> '
      + 'und warte gern noch einen Moment vor der Tür, falls jemand kommt.';
    await page.evaluate(sentence => window.feed({
      activity: 'listen', outcome: 'visitor', transcript_consent: true, visitor_sentence: sentence,
    }), sentence);
    assert.equal(await text(said), `Besuch · ${sentence}`);
    assert.equal(await page.$(inDock('#doorVisit img')), null);
    assert.equal(await page.evaluate(() => window.injected), undefined);
    const panel = inDock('#dockDoorbell .doorbell-panel');
    assert.equal(await page.$eval(panel, el => el.scrollWidth <= el.clientWidth), true);
    assert.ok(await page.$eval(said, el => el.getBoundingClientRect().right <= innerWidth));
    await page.evaluate(sentence => window.feed({
      activity: 'busy', outcome: 'visitor', transcript_consent: false, visitor_sentence: sentence,
    }), sentence);
    assert.equal(await text(said), '');
    await page.evaluate(() => window.feed({ activity: 'listen', outcome: 'visitor', transcript_consent: true }));
    assert.equal(await text(said), '');

    // Takeover: the assistant stops talking, the result stays "visitor".
    for (const selector of [take, inDock('#doorVisit [data-end]')]) {
      assert.ok(await page.$eval(selector, el => el.offsetWidth >= 44 && el.offsetHeight >= 44));
    }
    await page.click(take);
    await page.waitForFunction(() => window.visitActions.length === 1);
    assert.deepEqual(await page.evaluate(() => window.visitActions), [['live', null]]);
    await page.evaluate(() => window.feed({ phase: 'accepted', activity: '', outcome: 'visitor' }));
    assert.equal(await text(status), 'Gespräch übernommen');
    assert.equal(await page.$(take), null);
    assert.equal(await page.$(said), null);

    for (const [outcome, words] of Object.entries({
      parcel: 'Paket', visitor: 'Besuch', message: 'Nachricht', unanswered: 'Niemand hat geantwortet',
    })) {
      await ring();
      await page.evaluate(() => window.feed({ activity: 'listen', transcript_consent: true, visitor_sentence: 'Hallo' }));
      await page.evaluate(outcome => window.feed({ phase: 'ended', activity: '', outcome }), outcome);
      assert.equal(await text(status), words);
      assert.equal(await page.$(take), null);
      assert.equal(await page.$(said), null);
    }
    assert.deepEqual(errors, []);
  });
}

for (const width of [320, 768]) {
  for (const theme of themes) {
    test(`Door assistant / ${width} / ${theme}`, async t => {
      const context = await browser.createBrowserContext();
      t.after(() => context.close());
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await openMock(page, theme, { width, height: 844, deviceScaleFactor: 1 }, 'kameras');
      await page.$eval(card, el => {
        const hass = el._hass;
        const original = hass.callWS;
        const subscribe = hass.connection.subscribeMessage.bind(hass.connection);
        const camera = {
          id: 'demo_front', kind: 'doorbell', name: 'Haustür', enabled: true,
          mode: 'autonomous', talkback: true, can_talk: true, quick: ['Gleich da', 'Morgen bitte'],
        };
        window.testCalls = [];
        window.visitActions = [];
        window.hasAccess = false;
        hass.callWS = async request => {
          if (request.type === 'chatassistant/door_flow') {
            if (request.action === 'list') return [camera];
            return [{ name: camera.name, mode: camera.mode, missing: '', missing_all: [] }];
          }
          if (request.type === 'chatassistant/cameras') return { cameras: window.hasAccess ? [camera] : [] };
          if (request.type === 'chatassistant/door_visit') window.visitActions.push(request.action);
          return original(request);
        };
        hass.callService = async (...args) => {
          window.testCalls.push(args);
          if (window.testCalls.length > 1) throw Error('private');
        };
        hass.connection.subscribeMessage = async (receive, request) => {
          if (request.type === 'chatassistant/door_visit') {
            window.visit = receive;
            return async () => { window.visit = null; };
          }
          if (request.type === 'chatassistant/camera_prepare') {
            window.visitActions.push([request.talkback, request.index]);
            return async () => {};
          }
          return subscribe(receive, request);
        };
        window.doRing = () => {
          const rt = window.__caRuntime;
          rt.cameras = [camera];
          rt.showDoorbell({
            event_id: String(++window.rings), profile_id: camera.id, title: camera.name,
            camera_entity: 'camera.demo_front', adapter: 'eufy', door_assistant: true,
          });
        };
        window.rings = 0;
      });
      const testButton = inCard('[data-door-test]');
      await page.click(inCard('#tabSettings'));
      await page.click(inCard('#setTab-door'));
      await page.waitForSelector(inCard('#doorStatus .ca-set-text'));
      assert.equal(await page.$(testButton), null);
      await page.click(inCard('#setTab-device'));
      await page.evaluate(() => { window.hasAccess = true; });
      await page.click(inCard('#setTab-door'));
      await page.waitForSelector(testButton, { visible: true });
      assert.deepEqual(await page.evaluate(() => window.testCalls), []);
      assert.ok(await page.$eval(testButton, btn => btn.offsetHeight >= 44 && btn.offsetWidth >= 44));
      await page.focus(testButton);
      await page.keyboard.press('Enter');
      const calls = await page.evaluate(() => window.testCalls);
      assert.equal(calls.length, 1);
      assert.deepEqual(calls[0].slice(0, 2), ['chatassistant', 'door_talkback_test']);
      assert.equal(calls[0][2].profile_id, 'demo_front');
      assert.match(calls[0][2].text, /Wer ist da/);
      assert.match(await page.$eval(testButton, b => b.nextElementSibling.textContent), /abgespielt/);
      await page.click(testButton);
      const failure = await page.$eval(testButton, b => b.nextElementSibling.textContent);
      assert.match(failure, /fehlgeschlagen/);
      assert.doesNotMatch(failure, /private/);
      await page.evaluate(() => { window.hasAccess = false; });
      await page.click(testButton);
      assert.equal(await page.evaluate(() => window.testCalls.length), 2);
      assert.match(await page.$eval(testButton, b => b.nextElementSibling.textContent), /nicht verfügbar/);
      await page.evaluate(() => { window.hasAccess = true; });

      const status = inDock('#dockDoorbell .doorbell-clock');
      const ring = async () => {
        await page.evaluate(() => window.doRing());
        await page.waitForFunction(() => !!window.visit);
        await page.evaluate(() => window.visit({ phase: 'autonomous' }));
      };
      await ring();
      assert.equal(await page.$eval(status, el => el.textContent), 'Gespräch läuft');
      await page.waitForSelector(testButton, { hidden: true });
      assert.match(await page.$eval(inCard('#doorStatus'), el => el.textContent), /Gespräch läuft/);
      const take = inDock('#doorVisit [data-take]');
      const end = inDock('#doorVisit [data-end]');
      await page.focus(take);
      for (const [activity, label] of [['play', 'spricht'], ['listen', 'hört zu'], ['busy', 'denkt nach']]) {
        await page.evaluate(activity => window.visit({
          phase: 'autonomous', activity, visitor_sentence: '<b>Hallo</b>', transcript_consent: activity === 'listen',
        }), activity);
        assert.equal(await page.$eval(status, el => el.textContent), `Assistent ${label}`);
        assert.equal(await page.$eval(inDock('#doorVisit [role=status]'), el => el.textContent),
          activity === 'listen' ? 'Besuch · <b>Hallo</b>' : '');
        assert.equal(await page.$eval(take, el => el.getRootNode().activeElement === el), true);
      }
      const panel = inDock('#dockDoorbell .doorbell-panel');
      assert.equal(await page.$eval(panel, el => el.scrollWidth <= el.clientWidth), true);
      assert.equal(await page.$eval(panel, el => el.getAnimations({ subtree: true }).length), 0);
      for (const selector of [take, end, inDock('#cameraQuick button')]) {
        assert.ok(await page.$eval(selector, el => el.offsetWidth >= 44 && el.offsetHeight >= 44));
      }
      await page.keyboard.press('Enter');
      await page.waitForFunction(() => window.visitActions.length === 1);
      assert.deepEqual(await page.evaluate(() => window.visitActions), [['live', null]]);
      await page.evaluate(() => window.visit({ phase: 'accepted' }));
      assert.equal(await page.$eval(status, el => el.textContent), 'Gespräch übernommen');
      await ring();
      await page.click(inDock('#cameraQuick button'));
      assert.deepEqual(await page.evaluate(() => window.visitActions.at(-1)), ['quick', 0]);
      await page.evaluate(() => window.visit({ phase: 'ended' }));
      assert.equal(await page.$eval(status, el => el.textContent), 'Gespräch beendet');
      await page.waitForSelector(testButton);
      assert.match(await page.$eval(inCard('#doorStatus'), el => el.textContent), /Bereit/);
      for (const [outcome, label] of Object.entries({
        parcel: 'Paket', visitor: 'Besuch', message: 'Nachricht', unanswered: 'Niemand hat geantwortet',
      })) {
        await ring();
        await page.click(end);
        assert.equal(await page.evaluate(() => window.visitActions.at(-1)), 'stop');
        await page.evaluate(outcome => window.visit({ phase: 'ended', outcome }), outcome);
        assert.equal(await page.$eval(status, el => el.textContent), label);
        assert.equal(await page.$(take), null);
      }
      assert.deepEqual(errors, []);
    });
  }
}

test('Automatische Antwort: nach gespeichertem Einschalten darf eine Statusabfrage fehlschlagen', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await openMock(page, 'light', viewports.desktop, '');
  await page.$eval(card, (el) => {
    const callWS = el._hass.callWS.bind(el._hass);
    el._hass.callWS = async (msg) => {
      if (msg.type === 'chatassistant/away_reply/set') {
        if (msg.revision !== window.awayState.revisions.chat) throw new Error('stale setting');
        window.awayState.chat = msg.setting;
        window.awayState.revisions.chat = msg.setting.enabled ? 'enabled' : 'disabled';
        window.failRead = msg.setting.enabled;
        return { setting: msg.setting, revision: window.awayState.revisions.chat };
      }
      if (msg.type === 'chatassistant/away_reply/get' && window.failRead) {
        window.failRead = false;
        window.failedRead = true;
        throw new Error('temporary');
      }
      return callWS(msg);
    };
  });
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="device"]'));
  await page.click(inCard('#btnAwaySettings'));
  await page.waitForSelector('>>> .ca-away-form');
  await page.click('>>> [data-away="enabled"]');
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.failedRead);
  assert.equal(await page.$eval(inCard('#btnAwayActive'), (el) => el.hidden), false);
  assert.ok(await page.$(inCard('#btnAwaySettings')));
  await page.click(inCard('#btnAwayActive'));
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.awayState.chat.enabled === false);
  await waitForCard(page, '#btnAwayActive[hidden]');
  await page.evaluate(() => {
    window.awayState.chat.enabled = true;
    window.uiMock.emit({ event_type: 'away_reply_updated' });
  });
  await waitForCard(page, '#btnAwayActive:not([hidden])');
});

test('Automatische Antwort: Matrix übernimmt Einzelkontakte nicht als Gruppen', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.evaluateOnNewDocument(() => {
    window.awayState = {
      modules: ['matrix'], revisions: { chat: 'initial', matrix: 'initial' },
      messengers: { matrix: {
        enabled: true, mode: 'away', text: 'Away', groups: true,
        contacts: ['expanded', 'team', 'unlisted'], group_contacts: ['team', 'unlisted'],
      } },
    };
  });
  await openMock(page, 'light', viewports.desktop, '');
  await page.$eval(card, (el) => {
    const callWS = el._hass.callWS.bind(el._hass);
    el._hass.callWS = async (msg) => {
      if (msg.type === 'chatassistant/messenger/chats' && msg.module === 'matrix') {
        return { chats: [{ id: 'expanded', kind: 'group' }, { id: 'team', kind: 'group' }] };
      }
      if (msg.type !== 'chatassistant/away_reply/set') return callWS(msg);
      window.savedReply = msg.setting;
      return { setting: msg.setting };
    };
  });
  await page.click(inCard('#tabSettings'));
  await page.click(inCard('[data-set-tab="device"]'));
  await page.click(inCard('#btnAwaySettings'));
  await page.waitForSelector('>>> .ca-dialog select');
  await page.select('>>> .ca-dialog select', 'matrix');
  await page.click('>>> [data-act="ok"]');
  await page.waitForSelector('>>> .ca-away-form');
  assert.equal(await page.$eval('>>> [data-away-contact="expanded"]', (el) => el.checked), false);
  await page.click('>>> [data-act="ok"]');
  await page.waitForFunction(() => window.savedReply);
  const saved = await page.evaluate(() => window.savedReply);
  assert.deepEqual(saved.contacts, ['team', 'unlisted']);
  assert.deepEqual(saved.group_contacts, saved.contacts);
});

test('Automatische Antwort: Discord-Serverkanäle behalten Eingabe, Absender und Antworten', async (t) => {
  const page = await openMessengerChat(t, 'discord');
  await page.waitForSelector(inMessenger('.composer textarea'), { visible: true });
  await page.$eval(inCard('chatassistant-messenger'), (chat) => {
    chat._open = { ...chat._open, kind: 'group', server_channel: true };
    chat._messages = [{
      module: 'discord', chat_id: chat._open.id, id: 'post', out: false, sender: 'Guest', text: 'Hello',
    }];
    chat._renderMessages(true);
  });
  assert.equal(await page.$eval(inMessenger('.composer'), (el) => getComputedStyle(el).display), 'flex');
  assert.equal(await page.$eval(inMessenger('.msg .sender'), (el) => el.innerText), 'Guest');
  await page.$eval(inMessenger('.msg .msg-actions'), (el) => el.click());
  await page.click(inMessenger('.msg-menu [data-act="reply"]'));
  assert.equal(await page.$eval(inCard('chatassistant-messenger'), (chat) => chat._reply.id), 'post');
});
