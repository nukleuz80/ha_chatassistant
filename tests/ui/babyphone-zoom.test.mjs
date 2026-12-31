// Zoom, pan and photo in the live view of the parent device, with real pointer
// and touch input and a real video connection between two monitors.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const source = await readFile(new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
let server;
let browser;
let page;
let cdp;

before(async () => {
  server = createServer((req, res) => {
    res.setHeader('Content-Type', 'text/html');
    res.end('<!doctype html><meta name="viewport" content="width=device-width"><body style="--primary-color:#0288d1;--card-background-color:#fff;--primary-text-color:#222">');
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
      ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  page = await browser.newPage();
  page.on('pageerror', (err) => { throw err; });
  await page.setViewport({ width: 390, height: 600, isMobile: true, hasTouch: true });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  cdp = await page.createCDPSession();
  await page.evaluate((text) => {
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
  }, source.slice(0, source.indexOf('class ChatAssistantCard extends'))
    + source.slice(source.indexOf('function caEnTexts() {')));
  await page.evaluate(async () => {
    const card = (id) => ({ _stationId: id, _hass: { connection: new EventTarget(), states: {}, user: { id: 'u' } }, _stations: [{ station_id: 'cam', name: 'Kinderzimmer' }, { station_id: 'mum', name: 'Küche' }], _initialIceServers: [], _uiRoot: () => document.body });
    const [cam, mum] = window.monitors = [new window.Monitor(card('cam')), new window.Monitor(card('mum'))];
    window.sent = [];
    cam.send = async (action, data) => {
      window.sent.push(action);
      if (action === 'offer') void mum.event({ action, peer: 'cam', token: 'live', sdp: data.sdp });
      return action === 'weights' ? null : true;
    };
    mum.send = async (action, data) => {
      window.sent.push(action);
      if (action === 'watch' || action === 'resume') {
        setTimeout(() => cam.event({ action: 'watch', peer: 'mum', token: 'live', video: data.video }), 0);
        return {};
      }
      if (action === 'answer') void cam.event({ action, peer: 'mum', token: 'live', sdp: data.sdp });
      return true;
    };
    await cam.start({ token: 'live', targets: ['mum'], detect: ['baby'], sensitivity: 90, duration: 1, cooldown: 1, cry_sensitivity: 'medium', cry_prefilter: 'auto' });
    await mum.watch('cam', 'live');
    const s = window.view = mum.views.get('cam');
    window.dialog = mum.shared.panel;
    s.picture.checked = true;
    await mum.connectViewer(s);
  });
  await live();
});

after(async () => { await browser?.close(); server?.close(); });

const live = () => page.waitForFunction(() => window.view.connected && window.view.frame.dataset.phase === 'live' && !window.view.media.paused, { timeout: 25000 });
const state = () => page.evaluate(() => {
  const { zoom, frame, panel, media } = window.view;
  const f = frame.getBoundingClientRect();
  const p = zoom.picture();
  const box = { left: zoom.x + p.left * zoom.scale, top: zoom.y + p.top * zoom.scale, right: zoom.x + (p.left + p.w) * zoom.scale, bottom: zoom.y + (p.top + p.h) * zoom.scale };
  return { scale: zoom.scale, x: zoom.x, y: zoom.y, box, w: f.width, h: f.height, left: f.left, top: f.top, scroll: panel.scrollTop, playing: !media.paused, muted: media.muted };
});
const reset = () => page.evaluate(() => { window.view.zoom.reset(); window.view.zoom.tap = null; window.dialog.scrollTop = 0; });
const covered = (s) => assert.ok(s.box.left <= 0.5 && s.box.top <= 0.5 && s.box.right >= s.w - 0.5 && s.box.bottom >= s.h - 0.5, JSON.stringify(s));
const touch = (type, points) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y], id) => ({ x, y, id })) });
const swipe = async (from, to) => {
  await touch('touchStart', from);
  for (let i = 1; i <= 8; i++) {
    await touch('touchMove', from.map(([x, y], n) => [x + (to[n][0] - x) * i / 8, y + (to[n][1] - y) * i / 8]));
    await new Promise((resolve) => setTimeout(resolve, 16));
  }
  await touch('touchEnd', []);
};
const button = (name) => page.evaluateHandle((n) => window.view.zoom.buttons[n], name);

test('Zwei Finger zoomen am Punkt zwischen den Fingern, nichts scrollt, der Ton läuft weiter', async () => {
  const s = await state();
  const [cx, cy] = [s.left + s.w / 2, s.top + s.h / 2];
  await swipe([[cx - 30, cy], [cx + 30, cy]], [[cx - 90, cy], [cx + 90, cy]]);
  const after = await state();
  assert.ok(after.scale > 2.5 && after.scale < 3.5, `three times as far apart: ${after.scale}`);
  assert.ok(Math.abs(after.x + (after.scale - 1) * after.w / 2) < 12, `the middle stays in the middle: ${JSON.stringify(after)}`);
  covered(after);
  assert.deepEqual([after.scroll, after.playing, after.muted], [0, true, s.muted]);
  assert.equal(await page.evaluate(() => window.visualViewport.scale), 1, 'the page itself is not zoomed');
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/baby-zoom.png` });
  await swipe([[cx - 120, cy], [cx + 120, cy]], [[cx - 10, cy], [cx + 10, cy]]);
  assert.deepEqual([(await state()).scale, (await state()).x], [1, 0], 'pinching together ends at the whole picture');
});

test('Vergrößert verschiebt ein Finger das Bild nur bis zum Rand, sonst scrollt er den Dialog', async () => {
  await page.evaluate(() => { window.dialog.style.maxHeight = '380px'; });
  await reset();
  let s = await state();
  const [cx, cy] = [s.left + s.w / 2, s.top + s.h / 2];
  assert.ok(await page.evaluate(() => window.dialog.scrollHeight - window.dialog.clientHeight) > 40, 'there is something to scroll: ' + JSON.stringify(await page.evaluate(() => [window.dialog.scrollHeight, window.dialog.clientHeight])));
  await swipe([[cx, cy + 40]], [[cx, cy - 60]]);
  await page.waitForFunction(() => window.dialog.scrollTop > 20);
  assert.equal((await state()).scale, 1);
  await reset();
  await page.evaluate(() => window.view.zoom.zoom(3, 0, 0));
  for (const [dx, dy] of [[-150, -90], [150, 90]]) {
    for (let i = 0; i < 6; i++) await swipe([[cx, cy]], [[cx + dx, cy + dy]]);
    s = await state();
    covered(s);
    assert.ok(Math.abs(dx < 0 ? s.box.right - s.w : s.box.left) < 1, 'the edge is reached');
    assert.equal(s.scroll, 0);
  }
  await page.evaluate(() => { window.dialog.style.maxHeight = ''; });
});

test('Doppeltipp vergrößert an der Stelle und setzt wieder zurück', async () => {
  await reset();
  const s = await state();
  const tap = async (x, y) => { await touch('touchStart', [[x, y]]); await touch('touchEnd', []); };
  const [x, y] = [s.left + s.w * 0.25, s.top + s.h * 0.6];
  await tap(x, y);
  assert.equal((await state()).scale, 1, 'one tap does nothing');
  await tap(x, y);
  const zoomed = await state();
  assert.equal(zoomed.scale, 2.5);
  assert.ok(Math.abs(zoomed.x + 1.5 * s.w * 0.25) < 2, 'the tapped place stays under the finger');
  await new Promise((resolve) => setTimeout(resolve, 400));
  await tap(x, y);
  await tap(x, y);
  assert.equal((await state()).scale, 1);
});

test('Knöpfe, Tastatur und Maus zoomen auch, der Fokus geht nie verloren', async () => {
  await reset();
  const names = ['reset', 'out', 'in', 'photo'];
  const shown = () => page.evaluate((all) => all.filter((n) => !window.view.zoom.buttons[n].hidden), names);
  const focused = () => page.evaluate(() => window.dialog.getRootNode().activeElement?.dataset.zoom ?? 'frame');
  assert.deepEqual(await shown(), ['in', 'photo']);
  await (await button('in')).click();
  assert.equal((await state()).scale, 1.5);
  assert.deepEqual(await shown(), names);
  for (const name of names) {
    const box = await (await button(name)).boundingBox();
    assert.ok(box.width >= 44 && box.height >= 44, `${name} is big enough`);
  }
  assert.match(await page.evaluate(() => window.view.zoom.buttons.reset.textContent), /^1[,.]5×$/);
  await page.evaluate(() => window.view.zoom.buttons.reset.focus());
  await page.keyboard.press('Enter');
  assert.deepEqual([(await state()).scale, await focused()], [1, 'in']);
  await page.evaluate(() => window.view.frame.focus());
  await page.keyboard.press('+');
  await page.keyboard.press('+');
  const before = await state();
  await page.keyboard.press('ArrowRight');
  assert.equal((await state()).x, before.x - 40);
  for (let i = 0; i < 9; i++) await page.keyboard.press('+');
  assert.equal((await state()).scale, 5);
  assert.equal(await page.evaluate(() => window.view.zoom.buttons.in.getAttribute('aria-disabled')), 'true');
  await page.keyboard.press('0');
  assert.equal((await state()).scale, 1);
  const s = await state();
  await page.mouse.move(s.left + 100, s.top + 150);
  await page.mouse.wheel({ deltaY: 40 });
  assert.equal((await state()).scale, 1, 'the plain wheel only scrolls');
  await reset();
  await page.keyboard.down('Control');
  await page.mouse.wheel({ deltaY: -100 });
  await page.keyboard.up('Control');
  await page.waitForFunction(() => window.view.zoom.scale > 2);
  const start = await state();
  await page.mouse.down();
  await page.mouse.move(s.left + 70, s.top + 130, { steps: 4 });
  await page.mouse.up();
  const end = await state();
  assert.ok(end.x < start.x && end.y < start.y);
  covered(end);
});

test('Das Foto zeigt den sichtbaren Ausschnitt in Kameraqualität und geht an keinen Server', async () => {
  await reset();
  const full = await page.evaluate(async () => {
    const picture = async () => { const i = new Image(); i.src = window.view.zoom.capture(); await i.decode(); return [i.naturalWidth, i.naturalHeight]; };
    const { zoom, media } = window.view;
    const whole = await picture();
    zoom.zoom(2, zoom.frame.clientWidth / 2, zoom.frame.clientHeight / 2);
    return { whole, camera: [media.videoWidth, media.videoHeight], part: await picture(), ratio: zoom.frame.clientWidth / zoom.frame.clientHeight };
  });
  assert.deepEqual(full.whole, full.camera);
  // Twice as large, half of the height is left, the frame decides the width
  assert.ok(Math.abs(full.part[1] - full.camera[1] / 2) <= 1 && Math.abs(full.part[0] / full.part[1] - Math.min(full.ratio, 2 * full.camera[0] / full.camera[1])) < 0.02, JSON.stringify(full));

  const requests = [];
  const seen = (request) => { if (!request.url().startsWith('blob:') && !request.url().startsWith('data:')) requests.push(request.url()); };
  page.on('request', seen);
  await page.evaluate(() => {
    window.sent.length = 0;
    window.shared = [];
    navigator.canShare = (data) => data.files?.length === 1;
    navigator.share = async (data) => {
      window.shared.push([data.files[0].name, data.files[0].type, data.files[0].size > 1000, navigator.userActivation.isActive]);
      window.view.media.pause(); // like the sheet on an iPhone
      if (window.shareError) throw new DOMException('', window.shareError);
    };
    window.saved = [];
    HTMLAnchorElement.prototype.click = function click() { window.saved.push([this.download, this.href.slice(0, 5)]); };
  });
  const photo = await button('photo');
  for (const error of [null, 'AbortError']) {
    await page.evaluate((e) => { window.shareError = e; }, error);
    await photo.click();
    await page.waitForFunction(() => !window.view.zoom.saving && !window.view.media.paused);
  }
  const shared = await page.evaluate(() => window.shared);
  assert.equal(shared.length, 2);
  assert.match(shared[0][0], /^babyphone-\d{4}-\d\d-\d\d-\d{6}\.jpg$/);
  assert.deepEqual(shared[0].slice(1), ['image/jpeg', true, true]);
  assert.deepEqual(await page.evaluate(() => window.saved), [], 'closing the sheet saves nothing');

  // Sharing refused: hold the picture or download it
  await page.evaluate(() => { window.shareError = 'NotAllowedError'; });
  await photo.click();
  await page.waitForFunction(() => window.dialog.querySelector('.ca-dialog-img'));
  if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/baby-photo.png` });
  await page.evaluate(() => window.dialog.querySelector('.ca-dialog [data-act=ok]').dispatchEvent(new MouseEvent('click', { bubbles: true })));
  await page.waitForFunction(() => window.saved.length === 1);
  assert.equal((await page.evaluate(() => window.saved))[0][1], 'blob:');
  // Escape closes only the photo, never the baby monitor
  await page.waitForFunction(() => !window.view.zoom.saving);
  await photo.click();
  await page.waitForFunction(() => window.dialog.querySelector('.ca-dialog-img'));
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !window.dialog.querySelector('.ca-dialog-img') && !window.view.zoom.saving);
  assert.ok(await page.evaluate(() => window.monitors[1].shared.panel.open && window.monitors[1].views.get('cam') === window.view));
  // A picture that cannot be read is reported
  await page.evaluate(() => { window.view.zoom.capture = () => { throw new Error('x'); }; });
  await photo.click();
  await page.waitForFunction(() => window.dialog.querySelector('.ca-toast.error'));
  await page.evaluate(() => { delete window.view.zoom.capture; window.dialog.querySelector('.ca-toasts').remove(); });
  page.off('request', seen);
  assert.deepEqual(requests, []);
  assert.deepEqual((await page.evaluate(() => window.sent)).filter((a) => !['battery', 'weights', 'state', 'heartbeat', 'noise'].includes(a)), []);
});

test('Ohne Bild gibt es keine Knöpfe, nach dem Neuverbinden bleibt der Ausschnitt', async () => {
  await reset();
  await (await button('in')).click();
  await page.evaluate(() => { void window.monitors[1].connectViewer(window.view); });
  assert.equal(await page.evaluate(() => getComputedStyle(window.dialog.querySelector('.baby-zoom')).display), 'none');
  await page.keyboard.press('+');
  assert.equal((await state()).scale, 1.5);
  await live();
  assert.equal((await state()).scale, 1.5);
  covered(await state());
  // The screensaver and the preview in the nursery know nothing of all this
  assert.equal(await page.evaluate(() => window.monitors[0].session.panel.querySelectorAll('[data-zoom]').length), 0);
});
