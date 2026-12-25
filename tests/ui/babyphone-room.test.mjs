// Night light and room climate: chosen in the nursery, used on the parent device.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const source = await readFile(new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');

test('Nachtlicht und Raumklima wählen, am Elterngerät sehen und schalten', async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><body style="--primary-color:#0288d1;--ca-primary-fill:#0277bd;--ca-on-accent:#fff;--error-color:#c62828;--divider-color:#ddd;--ca-r-full:99px;--ca-r-sm:8px;--ca-fs-sm:13px;--card-background-color:#fff;--primary-text-color:#222;--secondary-text-color:#727272">'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  try {
    const page = await browser.newPage();
    page.on('pageerror', (err) => { throw err; });
    await page.setViewport({ width: 360, height: 800, isMobile: true, hasTouch: true });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async (text) => {
      const script = document.createElement('script');
      script.textContent = `(() => { ${text}\n caLangCode = 'de'; window.Monitor = CaBabyphone; })()`;
      document.head.append(script);
      window.sent = [];
      const sensor = (name, type) => ({ state: '21', attributes: { friendly_name: name, device_class: type } });
      window.card = (id) => ({
        _stationId: id, _stations: [{ station_id: 'cam', name: 'Kinderzimmer' }, { station_id: 'mum', name: 'Küche' }], _initialIceServers: [], _uiRoot: () => document.body,
        _hass: {
          connection: new EventTarget(), user: { id: 'u' }, config: { unit_system: { temperature: '°C' } }, states: {
            'light.night': { state: 'off', attributes: { friendly_name: 'Mondlampe' } },
            'sensor.warm': sensor('Temperatur Zimmer', 'temperature'), 'sensor.damp': sensor('Feuchte Zimmer', 'humidity'),
            'sensor.power': sensor('Leistung', 'power'),
          },
        },
      });
      const cam = window.cam = new window.Monitor(window.card('cam'));
      cam.send = async (action, data) => { window.sent.push({ action, ...data }); return action === 'list' ? {} : true; };
      await cam.menu();
      window.last = () => [...document.body.children].map((el) => el.shadowRoot).filter((root) => root?.querySelector('dialog')).at(-1);
      window.$ = (key) => window.last().querySelector(key);
      window.$('.fine').open = true;
      window.$('.night-options:has([name="light"])').open = true;
    }, source.slice(0, source.indexOf('class ChatAssistantCard extends')));

    const shot = (name) => process.env.CA_UI_SHOTS && page.screenshot({ path: `${process.env.CA_UI_SHOTS}/${name}.png` });
    const fits = () => page.evaluate(() => window.$('dialog').scrollWidth <= window.$('dialog').clientWidth);
    const options = await page.evaluate(() => ['light', 'temperature', 'humidity'].map((name) => [...window.$(`[name="${name}"]`).options].map((o) => o.text)));
    assert.deepEqual(options, [['–', 'Mondlampe'], ['–', 'Temperatur Zimmer'], ['–', 'Feuchte Zimmer']]);
    await page.evaluate(() => {
      const set = (name, value) => { window.$(`[name="${name}"]`).value = value; };
      set('light', 'light.night'); set('temperature', 'sensor.warm'); set('humidity', 'sensor.damp');
      set('temperatureMin', '23'); set('temperatureMax', '22.5'); set('humidityMin', '40');
      window.$('[name="light"]').scrollIntoView({ block: 'center' });
    });
    await shot('room-setup');
    assert.ok(await fits(), 'setup fits the phone');
    const submit = () => page.evaluate(() => window.$('form').requestSubmit());
    await submit();
    assert.equal(await page.evaluate(() => !!window.cam.session), false, 'the limits contradict each other');
    await page.evaluate(() => { window.$('[name="temperatureMin"]').value = '16'; });
    await submit();
    await page.waitForFunction(() => window.sent.some((m) => m.action === 'room'));
    const room = await page.evaluate(() => window.sent.find((m) => m.action === 'room').room);
    assert.deepEqual(room, { light: 'light.night', brightness: 10, temperature: 'sensor.warm', temperature_min: 16, temperature_max: 22.5, humidity: 'sensor.damp', humidity_min: 40 });
    const line = await page.evaluate(async () => {
      const { token } = window.cam.session;
      await window.cam.event({ action: 'room', source: 'cam', token, room: { temperature: 23.4, unit: '°C', humidity: 45, issues: ['hot'], lamp: { on: false, remaining: 0, minutes: 0 } } });
      window.$('[data-saver]').click();
      return [window.$('[data-climate]').textContent, window.$('.sky [data-room]').textContent];
    });
    assert.deepEqual(line, ['23,4 °C · 45 %. Im Kinderzimmer ist es zu warm.', '23,4 °C · 45 %\nIm Kinderzimmer ist es zu warm.']);
    await new Promise((resolve) => setTimeout(resolve, 500));
    await shot('room-screensaver');
    await page.evaluate(() => window.cam.close(false));

    // The parent device
    await page.evaluate(async () => {
      const mum = window.mum = new window.Monitor(window.card('mum'));
      window.sent = [];
      window.answer = true;
      mum.send = async (action, data) => { window.sent.push({ action, ...data }); return action === 'lamp' ? window.answer : {}; };
      await mum.watch('cam', 'live');
      window.show = (room) => mum.event({ action: 'room', source: 'cam', token: 'live', room });
    });
    const visible = (key) => page.evaluate((k) => window.$(k).checkVisibility(), key);
    assert.equal(await visible('[data-nursery]'), false, 'nothing without a choice in the nursery');
    await page.evaluate(() => window.show({ temperature: 23.4, unit: '°C', humidity: null, issues: ['hot'], lamp: { on: false, remaining: 0, minutes: 0 } }));
    assert.equal(await page.evaluate(() => window.$('.climate').innerText.replace(/\s+/g, ' ').trim()), '23,4 °C – %');
    assert.equal(await page.evaluate(() => window.$('[data-issue]').textContent), 'Im Kinderzimmer ist es zu warm.');
    const lamps = () => page.evaluate(() => window.sent.filter((m) => m.action === 'lamp').map(({ on, minutes }) => [on, minutes]));
    const click = (key) => page.evaluate((k) => window.$(k).click(), key);
    await click('[data-lamp-minutes="15"]');
    assert.deepEqual(await lamps(), [], 'only chosen while the lamp is off');
    await click('[data-lamp-switch]');
    await page.evaluate(() => window.show({ temperature: 21, unit: '°C', humidity: 45, issues: [], lamp: { on: true, remaining: 900, minutes: 15 } }));
    assert.equal(await page.evaluate(() => window.$('[data-lamp-state]').textContent), 'noch 15 min');
    await page.evaluate(() => window.$('[data-nursery]').scrollIntoView({ block: 'center' }));
    await shot('room-parent');
    const sizes = await page.evaluate(() => [...window.last().querySelectorAll('[data-nursery] button')].map((b) => b.getBoundingClientRect()).map((b) => Math.min(b.width, b.height)));
    assert.ok(sizes.length === 5 && sizes.every((size) => size >= 44), String(sizes));
    assert.ok(await fits(), 'panel fits the phone');
    const switches = await page.evaluate(() => ['[data-picture]', '[data-awake]'].map((key) => { const el = window.$(key); return [el.getAttribute('role'), el.offsetWidth, el.offsetHeight]; }));
    assert.deepEqual(switches, [['switch', 38, 22], ['switch', 38, 22]]);
    await click('[data-lamp-minutes="60"]');
    await page.evaluate(() => { window.answer = false; });
    await click('[data-lamp-switch]');
    await page.waitForFunction(() => window.$('[data-lamp-error]').textContent);
    assert.deepEqual(await lamps(), [[true, 15], [true, 60], [false, null]]);
    await page.evaluate(() => window.show({ temperature: 21, unit: '°C', issues: [] }));
    assert.equal(await visible('[data-lamp]'), false, 'no lamp without the right to switch it');
    await page.evaluate(() => window.show(null));
    assert.equal(await visible('[data-nursery]'), false);
    await page.evaluate(() => window.mum.close(false));
  } finally { await browser.close(); server.close(); }
});
