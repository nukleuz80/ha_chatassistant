// Own choice for the critical cry alert, below the phone of the same panel.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const card = process.env.CA_UI_CARD ?? new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const source = await readFile(card, 'utf8');

async function withBrowser(server, run, launch = options => puppeteer.launch(options)) {
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const browser = await launch({
      headless: 'shell',
      args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
    });
    try { await run(browser); }
    finally { await browser.close(); }
  } finally { server.close(); }
}

test('the local test server closes even when Chromium fails to start', async () => {
  const server = createServer();
  const fail = async () => { throw Error('launch failed'); };
  await assert.rejects(withBrowser(server, assert.fail, fail), /launch failed/);
  assert.equal(server.listening, false);
});

for (const language of ['de', 'en']) test(`Crying alerts, phone opt-in and critical volume (${language})`, async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><body>'); });
  await withBrowser(server, async browser => {
    const page = await browser.newPage();
    page.on('pageerror', (err) => { throw err; });
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async (text, lang) => {
      localStorage.setItem('selectedLanguage', JSON.stringify(lang));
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
      script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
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
      window.ready = [];
      cam.send = async (action, data) => {
        if (action === 'ready') {
          window.ready.push(data.quieter === true);
          if (lang === 'de' && data.quieter) throw { code: 'invalid_format' };
        }
        return action === 'list' ? {} : true;
      };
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
      window.answer = { phones: [{ service: 'mobile_app_one', name: 'Handy eins' }, { service: 'mobile_app_two', name: 'Handy zwei', selected: true }], push_actions: false, critical: { on: true, volume: 0.6 } };
      mum.send = async (action, data) => { window.sent.push({ action, ...data }); return action === 'list' ? {} : window.answer; };
      await mum.watch('cam', token);
      window.panel = mum.views.get('cam').panel;
      await tell(mum, { action: 'room', room });
      await tell(mum, { action: 'music_state', state: { sound: 'songs', sources: ['songs', 'library'], playing: true, title: 'Lied', skip: true, volume: 50, volume_min: 10, volume_max: 80, minutes: 15, remaining: 100, error: '', scene: 'moon' } });
    }, source.slice(0, source.indexOf('class ChatAssistantCard extends')) + source.slice(source.indexOf('function caEnTexts() {')), language);

    assert.deepEqual(await page.evaluate(() => window.ready), language === 'de' ? [true, false] : [true]);
    const read = () => page.evaluate(() => {
      const [box] = window.panel.querySelectorAll('[data-critical]');
      const [mode] = box.querySelectorAll('[data-critical-mode]'), [level] = box.querySelectorAll('[data-critical-volume]');
      const [row] = box.querySelectorAll('[data-critical-row]');
      return { shown: box.checkVisibility(), mode: mode.value, level: row.checkVisibility() && level.value, hint: box.querySelector('small').textContent.includes('iPhone') };
    });
    assert.deepEqual(await read(), { shown: true, mode: 'on', level: '60', hint: true });

    // One list: every row starts with its icon and ends with its control.
    const rows = await page.evaluate(() => {
      window.panel.querySelectorAll('[data-filter-row], [data-actions-row], [data-awake-row]').forEach((row) => { row.dataset.was = row.hidden; row.hidden = false; });
      const box = window.panel.querySelectorAll('.baby-options')[0].getBoundingClientRect();
      const out = [...window.panel.querySelectorAll('.baby-options label')].filter((row) => row.checkVisibility()).map((row) => {
        const control = row.querySelector('input,select').getBoundingClientRect();
        const text = row.querySelector('ha-icon + span');
        return { tag: row.firstElementChild.localName, left: Math.round(text.getBoundingClientRect().left - box.left),
          size: getComputedStyle(text).fontSize, height: row.offsetHeight >= 44,
          gap: row.querySelector('[data-critical-value]') ? 13 : Math.round(box.right - control.right) };
      });
      window.panel.querySelectorAll('[data-was]').forEach((row) => { row.hidden = row.dataset.was === 'true'; });
      return out;
    });
    assert.equal(rows.length, 7);
    for (const row of rows) assert.deepEqual(row, { ...rows[0], tag: 'ha-icon', height: true, gap: 13 });
    if (process.env.CA_UI_SHOTS) {
      for (const theme of ['dark', 'light']) {
        await page.evaluate((dark) => {
          const style = document.documentElement.style;
          for (const [key, value] of Object.entries(dark
            ? { '--card-background-color': '#1e1e2e', '--primary-text-color': '#cdd6f4', '--secondary-text-color': '#a6adc8', '--primary-color': '#cba6f7', '--divider-color': '#313244' }
            : { '--card-background-color': '#fff', '--primary-text-color': '#212121', '--secondary-text-color': '#727272', '--primary-color': '#03a9f4', '--divider-color': '#e0e0e0' })) style.setProperty(key, value);
          window.panel.scrollTop = window.panel.scrollHeight;
        }, theme === 'dark');
        await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/options-${language}-${theme}.png` });
      }
    }

    const choose = (key, value) => page.evaluate(async (k, v) => {
      window.sent = [];
      const [field] = window.panel.querySelectorAll(k);
      if (field.type === 'checkbox') field.checked = v;
      else field.value = v;
      field.dispatchEvent(new Event('change'));
      await Promise.resolve();
      return window.sent.map(({ token, ...rest }) => rest);
    }, key, value);
    const watch = { action: 'watch', source: 'cam' };
    const extras = () => page.evaluate(() => {
      const field = window.panel.querySelector('[data-push-actions]');
      return field.checkVisibility() ? field.checked : null;
    });
    assert.equal(await extras(), false);
    assert.deepEqual(await page.evaluate(() => {
      const panel = window.panel;
      const fields = ['[data-push-actions]', '[data-critical-mode]', '[data-critical-volume]'].map(key => panel.querySelector(key));
      return {
        fits: fields.every(field => field.closest('label').getBoundingClientRect().right <= innerWidth),
        touch: fields.every(field => field.closest('label').getBoundingClientRect().height >= 44),
        volume: fields[2].getAttribute('aria-valuetext'),
      };
    }), { fits: true, touch: true, volume: '60 %' });
    const label = await page.evaluate(() => {
      window.sent = [];
      const field = window.panel.querySelector('[data-push-actions]');
      field.focus();
      return field.closest('label').textContent.trim();
    });
    assert.equal(label, language === 'de' ? 'Tasten und Kamerabild im Weinalarm' : 'Buttons and camera image in crying alerts');
    await page.keyboard.press('Space');
    assert.deepEqual(await page.evaluate(() => window.sent.map(({ token, ...rest }) => rest)),
      [{ ...watch, phone: 'mobile_app_two', push_actions: true }]);
    assert.equal(await extras(), true);
    assert.deepEqual(await choose('[data-critical-volume]', '40'), [{ ...watch, critical: true, critical_volume: 0.4 }]);
    assert.deepEqual(await choose('[data-critical-mode]', 'off'), [{ ...watch, critical: false }]);
    assert.deepEqual(await read(), { shown: true, mode: 'off', level: false, hint: true });
    assert.deepEqual(await choose('[data-critical-mode]', ''), [{ ...watch, critical: null }]);
    assert.deepEqual(await choose('[data-critical-mode]', 'on'), [{ ...watch, critical: true, critical_volume: 1 }]);
    assert.deepEqual(await read(), { shown: true, mode: 'on', level: '100', hint: true });

    // A refused choice shows the stored one again.
    await page.evaluate(() => { window.answer = false; });
    await choose('[data-push-actions]', false);
    assert.equal(await extras(), true);
    await choose('[data-critical-mode]', 'off');
    assert.equal((await read()).mode, 'on');
    // An older Home Assistant part neither knows the choice nor names it.
    const reconnect = (answer) => page.evaluate(async (value) => {
      window.answer = value;
      await window.mum.connectViewer(window.mum.views.get('cam'));
    }, answer);
    const phones = [{ service: 'mobile_app_two', name: 'Handy zwei', selected: true }];
    await reconnect({ phones });
    assert.equal((await read()).shown, false);
    assert.equal(await extras(), null);
    await reconnect({ phones, critical: null, push_actions: true });
    assert.equal(await extras(), true);
    assert.deepEqual(await read(), { shown: true, mode: '', level: false, hint: true });
    // The phone was removed in the meantime.
    await reconnect({ phones: [], critical: null });
    assert.equal((await read()).shown, false);
    assert.equal(await extras(), null);
    await reconnect({ phones: [...phones, { service: 'mobile_app_one', name: 'Handy eins' }], critical: null, push_actions: true });
    await choose('[data-push] select', 'mobile_app_one');
    assert.equal(await extras(), false, 'a different phone needs a new opt-in');
    // Account urgency still controls service targets after deselecting a phone.
    await page.evaluate(() => { window.answer = true; });
    await choose('[data-push] select', '');
    assert.equal(await extras(), null);
    assert.equal((await read()).shown, true);
    assert.deepEqual(await choose('[data-critical-mode]', 'off'), [{ ...watch, critical: false }]);
    await reconnect({ phones: [], critical: { on: false }, push_actions: false });
    assert.equal(await extras(), null);
    assert.deepEqual(await read(), { shown: true, mode: 'off', level: false, hint: true });
    assert.deepEqual(await choose('[data-critical-mode]', ''), [{ ...watch, critical: null }]);
    assert.equal((await read()).shown, false);
    assert.deepEqual(await page.evaluate(() => window.ambiguous), [], 'every selector finds exactly one element');
    await page.evaluate(() => { window.mum.close(false); window.cam.close(false); });
  });
});
