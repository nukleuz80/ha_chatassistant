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
            'light.night': { state: 'off', attributes: { friendly_name: 'Mondlampe', supported_color_modes: ['brightness'] } },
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
      window.$('[name="light"]').onchange();
      window.$('[name="light"]').scrollIntoView({ block: 'center' });
    });
    await shot('room-setup');
    assert.ok(await fits(), 'setup fits the phone');
    assert.deepEqual(await page.evaluate(() => {
      const row = window.$('[data-fade]'), seen = [[row.checkVisibility(), row.querySelector('input').checked]];
      const { attributes } = window.cam.card._hass.states['light.night'];
      attributes.supported_color_modes = ['onoff'];
      window.$('[name="light"]').onchange();
      seen.push(row.checkVisibility());
      attributes.supported_color_modes = ['brightness'];
      window.$('[name="light"]').onchange();
      return seen;
    }), [[true, true], false], 'only a dimmable lamp can fade, and does so by default');
    const submit = () => page.evaluate(() => window.$('form').requestSubmit());
    await submit();
    assert.equal(await page.evaluate(() => !!window.cam.session), false, 'the limits contradict each other');
    await page.evaluate(() => { window.$('[name="temperatureMin"]').value = '16'; });
    await submit();
    await page.waitForFunction(() => window.sent.some((m) => m.action === 'room'));
    const room = await page.evaluate(() => window.sent.find((m) => m.action === 'room').room);
    assert.deepEqual(room, { light: 'light.night', brightness: 10, fade: true, temperature: 'sensor.warm', temperature_min: 16, temperature_max: 22.5, humidity: 'sensor.damp', humidity_min: 40 });
    const line = await page.evaluate(async () => {
      const { token } = window.cam.session;
      await window.cam.event({ action: 'room', source: 'cam', token, room: { temperature: 23.4, unit: '°C', humidity: 45, issues: ['hot'], lamp: { on: false, remaining: 0, minutes: 0 } } });
      window.$('[data-saver]').click();
      return [window.$('[data-climate]').textContent, window.$('.sky [data-values]').textContent];
    });
    assert.deepEqual(line, ['23,4 °C · 45 %. Im Raum ist es zu warm.', '23,4 °C · 45 %\nIm Raum ist es zu warm.']);
    await new Promise((resolve) => setTimeout(resolve, 500));
    await shot('room-screensaver');
    const night = () => page.evaluate(() => {
      const bar = window.$('[data-night-bar]');
      return [window.$('[data-night-level]').textContent, bar.checkVisibility() && bar.firstElementChild.style.transform, window.$('[data-night-left]').textContent];
    });
    const lit = (lamp) => page.evaluate((l) => window.cam.event({ action: 'room', source: 'cam', token: window.cam.session.token, room: { temperature: 21.9, unit: '°C', humidity: 50, issues: [], lamp: l } }), lamp);
    assert.deepEqual(await night(), ['Nachtlicht aus', false, '']);
    await lit({ on: true, brightness: null, remaining: 0, minutes: 0 });
    assert.deepEqual(await night(), ['Nachtlicht an', false, '']);
    await lit({ on: null, brightness: null, remaining: 0, minutes: 0 });
    assert.deepEqual(await night(), ['Nachtlicht nicht verfügbar', false, '']);
    await lit({ on: true, brightness: 32, remaining: 450, minutes: 15 });
    const [level, bar, left] = await night();
    assert.deepEqual([level, left], ['Nachtlicht 32 %', 'noch 8 min']);
    assert.ok(Math.abs(Number(bar.slice(7, -1)) - 0.5) < 0.01, bar);

    // Every scene, long titles, a warning and a notch: nothing may overlap.
    const overlaps = await page.evaluate(async (module) => {
      const { drawTitle } = await import(URL.createObjectURL(new Blob([module], { type: 'text/javascript' })));
      window.drawTitle = drawTitle;
      return typeof drawTitle;
    }, await readFile(new URL('../../custom_components/chatassistant/cards/babyphone/scenes.mjs', import.meta.url), 'utf8'));
    assert.equal(overlaps, 'function');
    const names = ['dragon', 'fireflies', 'sheep', 'mushrooms', 'train', 'whale', 'fox', 'lighthouse', 'space', 'sleigh', 'owls', 'balloons', 'pond', 'nighttrain', 'polarbears', 'dinos', 'treehouse', 'turtle', 'lanterns', 'hedgehogs', 'kitten', 'koalas', 'sailboat', 'penguins', 'unicorn', 'burrow', 'porthole', 'hotspring'];
    for (const [width, height] of [[390, 844], [844, 390], [320, 568], [1024, 768]]) {
      await page.setViewport({ width, height, isMobile: true, hasTouch: true });
      const found = await page.evaluate(async (scenes) => {
        const { session } = window.cam;
        const { token } = session;
        await window.cam.event({ action: 'room', source: 'cam', token, room: { temperature: 23.4, unit: '°C', humidity: 35, issues: ['hot', 'dry'], lamp: { on: true, brightness: 32, remaining: 450, minutes: 15 } } });
        const room = window.$('.sky [data-room]'), song = window.$('[data-song]'), bad = [];
        for (const animation of room.getAnimations()) { animation.pause(); animation.currentTime = 18000; }
        const box = room.getBoundingClientRect();
        if (box.top < 8 || box.left < 0 || box.right > innerWidth) bad.push(['room', box.top, box.left, box.right]);
        const long = 'Ein ziemlich langer Titel aus der eigenen Mediathek, der über mehrere Zeilen geht';
        // Starry sky, moon and own pictures: the title is text as well.
        song.textContent = long;
        song.className = 'shown';
        for (const animation of song.getAnimations()) { animation.pause(); animation.currentTime = 18000; }
        const text = song.getBoundingClientRect();
        if (text.top < box.bottom || text.bottom > innerHeight) bad.push(['song', box.bottom, text.top, text.bottom]);
        // The drawn scenes get the space from the screensaver itself.
        let top;
        session.saver.scenes = Promise.resolve({ play: (canvas, name, title, above) => { top = above(); return () => {}; } });
        session.saver.settings.scene = 'penguins';
        session.saver.endScene = null;
        await session.saver.draw();
        if (top < box.bottom) bad.push(['top', top, box.bottom]);
        const canvas = document.createElement('canvas');
        canvas.width = innerWidth;
        canvas.height = innerHeight;
        const c = canvas.getContext('2d', { willReadFrequently: true });
        for (const name of scenes) for (const title of ['Spieluhr', long]) {
          c.clearRect(0, 0, canvas.width, canvas.height);
          window.drawTitle(c, name, canvas.width, canvas.height, 60, title, 60, 0, false, top);
          const { data } = c.getImageData(0, 0, canvas.width, Math.ceil(box.bottom));
          if (data.some((value, i) => i % 4 === 3 && value)) bad.push([name, title]);
        }
        return bad;
      }, names);
      assert.deepEqual(found, [], `${width}x${height}`);
    }

    // The bar of the screensaver switches the lamp right in the nursery.
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    await page.evaluate(() => { window.$('[data-song]').textContent = ''; window.sent = []; window.$('[data-sky]').click(); });
    assert.equal(await page.evaluate(() => window.$('[data-night-minutes]').value), '15', 'the timer that is running');
    const tools = await page.evaluate(() => ['[data-night-switch]', '[data-night-minutes]'].map((key) => { const box = window.$(key).getBoundingClientRect(); return Math.min(box.width, box.height); }));
    assert.ok(tools.every((size) => size >= 44), String(tools));
    assert.ok(await page.evaluate(() => { const bar = window.$('[data-controls]'); return bar.scrollWidth <= bar.clientWidth && bar.scrollHeight <= bar.clientHeight; }), 'bar fits the phone');
    await shot('room-controls');
    await page.evaluate(async () => {
      const select = window.$('[data-night-minutes]');
      select.value = '60';
      await select.onchange();
      await window.$('[data-night-switch]').onclick();
      window.cam.send = async () => false;
      await window.$('[data-night-switch]').onclick();
    });
    assert.deepEqual(await page.evaluate(() => window.sent.filter((m) => m.action === 'lamp').map(({ on, minutes, token }) => [on, minutes, token === window.cam.session.token])), [[true, 60, true], [false, null, true]]);
    assert.equal(await page.evaluate(() => window.$('[data-night-error]').textContent), 'Das Nachtlicht reagiert nicht. Bitte erneut versuchen.');
    await page.evaluate(() => window.cam.event({ action: 'room', source: 'cam', token: window.cam.session.token, room: { temperature: 21, unit: '°C', issues: [] } }));
    assert.deepEqual(await page.evaluate(() => ['[data-night]', '[data-night-switch]'].map((key) => window.$(key).checkVisibility())), [false, false], 'no lamp chosen');
    await page.setViewport({ width: 360, height: 800, isMobile: true, hasTouch: true });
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
    assert.equal(await page.evaluate(() => window.$('[data-issue]').textContent), 'Im Raum ist es zu warm.');
    const lamps = () => page.evaluate(() => window.sent.filter((m) => m.action === 'lamp').map(({ on, minutes }) => [on, minutes]));
    const click = (key) => page.evaluate((k) => window.$(k).click(), key);
    await click('[data-lamp-minutes="15"]');
    assert.deepEqual(await lamps(), [], 'only chosen while the lamp is off');
    await click('[data-lamp-switch]');
    await page.evaluate(() => window.show({ temperature: 21, unit: '°C', humidity: 45, issues: [], lamp: { on: true, brightness: 32, remaining: 900, minutes: 15 } }));
    assert.equal(await page.evaluate(() => window.$('[data-lamp-state]').textContent), '32 % · noch 15 min');
    assert.equal(await visible('[data-lamp-bar]'), true);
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
