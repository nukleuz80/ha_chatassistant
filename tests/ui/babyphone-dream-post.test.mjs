// The dream jar post in a real browser: record, release, and the golden jar in the nursery.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const cards = new URL('../../custom_components/chatassistant/cards/', import.meta.url);
const source = await readFile(new URL('chatassistant-card.js', cards), 'utf8');
const shots = process.env.CA_SHOTS;

async function open(t, size) {
  const server = createServer(async (request, response) => {
    const file = /^\/chatassistant_card\/(babyphone\/[\w.-]+)/.exec(request.url)?.[1];
    if (request.url === '/favicon.ico' || (file && !/\.m?js$/.test(file))) return void response.writeHead(404).end();
    response.setHeader('Content-Type', file ? 'text/javascript' : 'text/html');
    response.end(file ? (await readFile(new URL(file, cards), 'utf8')).replace(', failIfMajorPerformanceCaveat: true', '')
      : '<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><body>');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({ headless: 'shell', args: [
    '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
    '--use-angle=swiftshader', '--enable-unsafe-swiftshader', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : []),
  ] });
  t.after(async () => { await browser.close(); server.close(); });
  const page = await browser.newPage(), errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.setViewport(size);
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.evaluate(text => {
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
    // The Home Assistant part, as small as it can be.
    const jars = window.jars = [], files = new Map();
    const settings = { enabled: false, night: [21, 6], max_jars: 30, max_seconds: 60, max_bytes: 3145728 };
    window.opens = [];
    window.addJar = (id, blob, extra) => {
      files.set(id, blob);
      jars.push({ id, dream: 'sheep', seconds: 3, created: 1800000000 + jars.length, released: false, opened_at: null, kept: false, expires: null, own: false, sender: null, ...extra });
    };
    window.hass = { user: { id: 'parent', is_admin: true }, connection: new EventTarget(),
      states: { 'person.demo': { attributes: { user_id: 'gran', friendly_name: 'Oma' } } },
      async callWS({ action, jar_id, enabled, keep, trigger }) {
        const jar = jars.find(one => one.id === jar_id);
        if (action === 'configure') settings.enabled = enabled ?? settings.enabled;
        if (action === 'release') jar.released = true;
        if (action === 'keep') jar.kept = keep;
        if (action === 'delete') jars.splice(jars.indexOf(jar), 1);
        if (action === 'open') { window.opens.push(trigger); jar.opened_at ??= 1800000500; return structuredClone(jar); }
        return structuredClone({ settings, jars });
      },
      async fetchWithAuth(path, options) {
        if (options?.method !== 'POST') return new Response(files.get(path.split('/').at(-1)));
        const file = options.body.get('file');
        window.upload = { type: file.type, size: file.size, dream: options.body.get('dream'), seconds: Number(options.body.get('seconds')) };
        window.addJar('own', file, { dream: options.body.get('dream'), own: true, sender: 'parent' });
        return Response.json({ id: 'own' });
      } };
    window.monitor = new window.Monitor({ _stationId: 'cam', _stations: [], _initialIceServers: [], _uiRoot: () => document.body, _hass: window.hass });
    window.inside = selector => {
      const dialog = [...document.body.children].map(host => host.shadowRoot?.querySelector('dialog')).findLast(Boolean);
      return selector ? dialog?.querySelector(selector) : dialog;
    };
    window.button = name => [...window.inside().querySelectorAll('button')].find(one => one.textContent.trim() === name);
  }, source.slice(0, source.indexOf('class ChatAssistantCard extends')));
  return { page, errors };
}

test('a parent switches it on, records, and releases what grandma sent only after listening', { timeout: 60000 }, async t => {
  const { page, errors } = await open(t, { width: 390, height: 844 });
  const shot = async name => { if (shots) await page.screenshot({ path: `${shots}/dream-post-${name}.png` }); };
  await page.evaluate(() => {
    window.monitor.send = async () => ({ sources: {}, targets: [], profiles: {} });
    return window.monitor.menu();
  });
  await shot('menu');
  await page.evaluate(() => window.inside('[data-dream-post]').click());
  await page.waitForFunction(() => window.inside('.settings input'));
  assert.equal(await page.evaluate(() => Boolean(window.button('Aufnehmen'))), false, 'off at first');
  await page.evaluate(() => window.inside('.settings input').click());
  await page.waitForFunction(() => window.button('Aufnehmen'));
  await page.evaluate(() => { window.inside('input[value=balloon]').click(); window.button('Aufnehmen').click(); });
  await page.waitForFunction(() => window.button('Aufnahme beenden'));
  await new Promise(resolve => setTimeout(resolve, 3500));
  await shot('recording');
  await page.evaluate(() => window.button('Aufnahme beenden').click());
  await page.waitForFunction(() => window.button('Ins Kinderzimmer stellen'));
  await shot('recorded');
  await page.evaluate(() => window.button('Ins Kinderzimmer stellen').click());
  await page.waitForFunction(() => window.inside('li'));
  const { upload, own } = await page.evaluate(() => ({ upload: window.upload, own: window.jars[0].released }));
  assert.equal(own, true, 'the own recording needs no second release');
  assert.equal(upload.type, 'audio/wav');
  assert.equal(upload.dream, 'balloon');
  assert.ok(upload.seconds > 2 && upload.seconds < 6, String(upload.seconds));
  assert.ok(Math.abs(upload.size - 44 - upload.seconds * 48000) < 5000, String(upload.size));

  // Grandma's jar: listening comes before the release.
  await page.evaluate(async () => {
    const own = await (await window.hass.fetchWithAuth('x/own')).blob();
    window.inside().close();
    window.addJar('gran', own, { sender: 'gran' });
    await window.monitor.menu();
  });
  await page.waitForFunction(() => /1/.test(window.inside('[data-dream-waiting]').textContent));
  await page.evaluate(() => window.inside('[data-dream-post]').click());
  await page.waitForFunction(() => window.inside('li.waiting'));
  assert.match(await page.evaluate(() => window.inside('li.waiting').textContent), /Oma.*Wartet auf Freigabe/);
  assert.equal(await page.evaluate(() => window.button('Freigeben').disabled), true);
  await page.evaluate(() => window.button('Anhören').click());
  await page.waitForFunction(() => !window.button('Freigeben').disabled);
  await page.evaluate(() => window.inside('li').scrollIntoView());
  await shot('release');
  await page.evaluate(() => window.button('Freigeben').click());
  await page.waitForFunction(() => window.jars[1].released && !window.inside('li.waiting'));
  await page.evaluate(() => { const b = window.button('Löschen'); b.click(); });
  assert.equal(await page.evaluate(() => window.jars.length), 2, 'asks first');
  await page.evaluate(() => window.button('Wirklich löschen?').click());
  await page.waitForFunction(() => window.jars.length === 1);
  assert.equal(await page.evaluate(() => window.inside().scrollWidth <= window.inside().clientWidth), true);
  assert.deepEqual(errors, []);
});

test('the golden jar glows in the nursery, a tap speaks, and the monitoring never stops', { timeout: 60000 }, async t => {
  const { page, errors } = await open(t, { width: 640, height: 400 });
  await page.evaluate(async () => {
    const { wav } = await import('/chatassistant_card/babyphone/dream-post.mjs');
    const tone = Float32Array.from({ length: 24000 * 50 }, (_, i) => 0.3 * Math.sin(i / 12));
    window.addJar('gran', new Blob([wav(tone)], { type: 'audio/wav' }), { released: true });
    await window.hass.callWS({ action: 'configure', enabled: true });
    const cam = window.monitor;
    cam.send = async () => true;
    Object.assign(cam.night, { scene: 'jars', sound: 'pink', delay: 1, brightness: 100 });
    await cam.start({ token: 'live', targets: [], detect: ['baby'], sensitivity: 90, duration: 1, cooldown: 1, cry_sensitivity: 'medium', cry_prefilter: 'auto' });
    window.saver = cam.session.saver;
  });
  await page.waitForFunction(() => !window.saver.jar.hidden, { timeout: 20000 });
  // The button lies on the jar, wherever the scene draws it, and is easy to hit.
  const place = () => page.evaluate(() => { const { x, y, width, height } = window.saver.jar.getBoundingClientRect(); return { x, y, width, height }; });
  const box = await place();
  const tap = async () => { const { x, y, width, height } = await place(); await page.mouse.click(x + width / 2, y + height / 2); };
  assert.ok(box.width >= 72 && box.x > 0 && box.y > 0 && box.x + box.width < 640 && box.y + box.height < 400, JSON.stringify(box));
  await page.evaluate(() => window.saver.toggleMusic(true));
  await page.waitForFunction(() => window.saver.music.active);
  await page.waitForFunction(() => window.saver.jars.active, { timeout: 8000 }); // the music opens a new jar
  assert.deepEqual(await page.evaluate(() => window.opens), ['music']);
  if (shots) {
    await new Promise(resolve => setTimeout(resolve, 3500));
    await page.screenshot({ path: `${shots}/dream-post-nursery.png` });
  }
  // A sound that could be crying: the voice pauses, the check runs, then it goes on.
  const paused = await page.evaluate(() => {
    const { check } = window.monitor.session;
    check.hear({ trigger: 'yamnet' }, 0.5, () => {});
    return [window.saver.jars.active, window.saver.jars.source, Boolean(check.timer)];
  });
  assert.deepEqual(paused, [true, null, true]);
  await page.waitForFunction(() => window.saver.jars.source, { timeout: 8000 });
  await tap();
  await page.waitForFunction(() => !window.saver.jars.busy && window.saver.music.ducking.value > 0.5, { timeout: 8000 });
  assert.equal(await page.evaluate(() => window.saver.controls.hidden), true, 'the tap is for the jar, not for the controls');
  await tap();
  await page.waitForFunction(() => window.saver.jars.active);
  assert.deepEqual(await page.evaluate(() => window.opens), ['music', 'tap']);
  await page.evaluate(() => window.saver.selectScene('moon'));
  assert.deepEqual(await page.evaluate(() => [window.saver.jar.hidden, window.saver.jars.busy, window.saver.music.active]), [true, false, true]);
  await page.evaluate(() => window.monitor.close(false));
  assert.deepEqual(errors, []);
});
