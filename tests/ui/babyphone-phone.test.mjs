// Phone alarm choice on the parent device, next to the other selects of the same panel.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const card = process.env.CA_UI_CARD ?? new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const source = await readFile(card, 'utf8');

test('Handy für den Alarm wählen, ohne Motiv, Nachtlicht und Lautstärke zu stören', async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><body>'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  try {
    const page = await browser.newPage();
    page.on('pageerror', (err) => { throw err; });
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async (text) => {
      // A selector that fits several elements takes the first one, sooner or later the wrong one.
      window.ambiguous = [];
      for (const proto of [Element.prototype, DocumentFragment.prototype]) {
        const { querySelector } = proto;
        proto.querySelector = function find(key) {
          const count = this.querySelectorAll(key).length;
          if (count > 1) window.ambiguous.push(key);
          return querySelector.call(this, key);
        };
      }
      const script = document.createElement('script');
      script.textContent = `(() => { ${text}\n caLangCode = 'de'; window.Monitor = CaBabyphone; })()`;
      document.head.append(script);
      const device = (id) => new window.Monitor({
        _stationId: id, _stations: [{ station_id: 'cam', name: 'Kinderzimmer' }, { station_id: 'mum', name: 'Küche' }], _initialIceServers: [], _uiRoot: () => document.body,
        _hass: {
          connection: new EventTarget(), user: { id: 'u' }, config: { unit_system: { temperature: '°C' } },
          states: { 'light.night': { state: 'off', attributes: { friendly_name: 'Mondlampe', supported_color_modes: ['brightness'] } } },
        },
      });
      const last = () => [...document.body.children].map((el) => el.shadowRoot).filter((root) => root?.querySelectorAll('dialog').length).at(-1);
      const room = { temperature: 21, unit: '°C', humidity: 45, issues: [], lamp: { on: true, brightness: 30, remaining: 400, minutes: 15 } };

      const cam = window.cam = device('cam');
      cam.send = async (action) => (action === 'list' ? {} : true);
      await cam.menu();
      last().querySelector('form').requestSubmit();
      while (!cam.session?.saver) await new Promise((resolve) => setTimeout(resolve, 50));
      const { token } = cam.session;
      const tell = window.tell = (monitor, event) => monitor.event({ source: 'cam', token, ...event });
      await tell(cam, { action: 'room', room });
      await tell(cam, { action: 'battery', battery: { level: 10, low: true } });
      await tell(cam, { action: 'viewers', viewers: [{ station: 'mum', sleeping: false }] });

      const mum = window.mum = device('mum');
      window.sent = [];
      window.answer = { phones: [{ service: 'mobile_app_one', name: 'Handy eins' }, { service: 'mobile_app_two', name: 'Handy zwei', selected: true }] };
      mum.send = async (action, data) => { window.sent.push({ action, ...data }); return action === 'list' ? {} : window.answer; };
      await mum.watch('cam', token);
      window.panel = mum.views.get('cam').panel;
      await tell(mum, { action: 'room', room });
      await tell(mum, { action: 'music_state', state: { sound: 'songs', sources: ['songs', 'library'], playing: true, title: 'Lied', skip: true, volume: 50, volume_min: 10, volume_max: 80, minutes: 15, remaining: 100, error: '', scene: 'moon' } });
    }, source.slice(0, source.indexOf('class ChatAssistantCard extends'))
    + source.slice(source.indexOf('function caEnTexts() {')));

    const read = () => page.evaluate(() => {
      const [phone] = window.panel.querySelectorAll('[data-push] select'), [motif] = window.panel.querySelectorAll('[data-motif]');
      return {
        phones: [...phone.options].map((o) => [o.value, o.text]), chosen: phone.value, shown: phone.checkVisibility(),
        motifs: motif.options.length > 5 && [...motif.options].every((o) => !o.value.startsWith('mobile_app')), motif: motif.value,
      };
    });
    const start = { phones: [['', 'Aus'], ['mobile_app_one', 'Handy eins'], ['mobile_app_two', 'Handy zwei']], chosen: 'mobile_app_two', shown: true, motifs: true, motif: 'moon' };
    assert.deepEqual(await read(), start);

    const choose = (key, value) => page.evaluate(async (k, v) => {
      window.sent = [];
      const [field] = window.panel.querySelectorAll(k);
      field.value = v;
      field.dispatchEvent(new Event(field.localName === 'select' ? 'change' : 'input'));
      await new Promise((resolve) => setTimeout(resolve, 300));
      return window.sent.map(({ token, ...rest }) => rest);
    }, key, value);
    assert.deepEqual(await choose('[data-push] select', 'mobile_app_one'), [{ action: 'watch', source: 'cam', phone: 'mobile_app_one' }]);
    assert.deepEqual(await choose('[data-motif]', 'sheep'), [{ action: 'music_command', source: 'cam', command: 'scene', scene: 'sheep' }]);
    assert.deepEqual(await choose('input[data-level]', '30'), [{ action: 'music_command', source: 'cam', command: 'volume', volume: 30 }]);
    assert.deepEqual(await read(), { ...start, chosen: 'mobile_app_one', motif: 'sheep' });
    const lamp = await page.evaluate(() => {
      const [select] = window.cam.session.panel.querySelectorAll('[data-night-minutes]');
      return [select.value, [...select.options].every((o) => /^\d+$/.test(o.value))];
    });
    assert.deepEqual(lamp, ['15', true], 'the night light of the sender keeps its own choice');

    // A refused choice falls back, and the next connection keeps the right field.
    await page.evaluate(() => { window.answer = false; });
    await choose('[data-push] select', 'mobile_app_two');
    assert.equal((await read()).chosen, 'mobile_app_one');

    // Nothing chosen: the panel says what that means and offers each phone with one tap.
    const hint = () => page.evaluate(() => {
      const [box] = window.panel.querySelectorAll('[data-push-hint]');
      return !box.checkVisibility() ? null : {
        text: box.querySelector('p').textContent,
        buttons: [...box.querySelectorAll('button')].map((b) => b.textContent),
        touch: [...box.querySelectorAll('button')].every((b) => b.getBoundingClientRect().height >= 44),
        fits: box.getBoundingClientRect().right <= innerWidth,
      };
    });
    const reopen = () => page.evaluate(async () => {
      const { token } = window.mum.views.get('cam');
      window.mum.close(false);
      window.answer = { phones: [{ service: 'mobile_app_one', name: 'Handy eins' }, { service: 'mobile_app_two', name: 'Handy zwei' }] };
      await window.mum.watch('cam', token);
      window.panel = window.mum.views.get('cam').panel;
    });
    const tap = (text) => page.evaluate(async (label) => {
      window.sent = [];
      [...window.panel.querySelectorAll('[data-push-hint] button')].find((b) => b.textContent === label).click();
      await new Promise((resolve) => setTimeout(resolve, 100));
      return window.sent.map(({ token, ...rest }) => rest);
    }, text);
    assert.equal(await hint(), null);
    await reopen();
    assert.deepEqual(await hint(), {
      text: 'Ohne Auswahl wird dieses Handy nicht gewarnt, wenn die Ansicht zugeht. Alarme bekommt es dann nur, wenn ein Admin es eingetragen hat.',
      buttons: ['Handy eins auswählen', 'Handy zwei auswählen', 'Nicht mehr anzeigen'], touch: true, fits: true,
    });
    assert.deepEqual(await tap('Handy zwei auswählen'), [{ action: 'watch', source: 'cam', phone: 'mobile_app_two' }]);
    assert.equal(await hint(), null);
    assert.equal((await read()).chosen, 'mobile_app_two');
    await reopen();
    await tap('Nicht mehr anzeigen');
    await reopen();
    assert.equal(await hint(), null);

    const alone = (extra) => page.evaluate(async (data) => {
      await window.tell(window.cam, { action: 'viewers', viewers: [{ station: 'mum', sleeping: true }], ...data });
      const [note] = window.cam.session.panel.querySelectorAll('[data-alone]');
      return note.hidden ? null : note.textContent;
    }, extra);
    assert.equal(await alone({ alone: true }), 'Gerade hört kein Gerät zu.');
    assert.equal(await alone({}), null);
    assert.deepEqual(await page.evaluate(() => window.ambiguous), [], 'every selector finds exactly one element');
    await page.evaluate(() => { window.mum.close(false); window.cam.close(false); });
  } finally { await browser.close(); server.close(); }
});
