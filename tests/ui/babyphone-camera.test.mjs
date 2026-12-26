// The sender must really open the chosen camera and microphone, not just ask for them.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const card = process.env.CA_UI_CARD ?? new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const source = await readFile(card, 'utf8');

test('Gewählte Kamera und gewähltes Mikrofon laufen auch nach einem Neustart', async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><body>'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream=device-count=2', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  try {
    const origin = `http://127.0.0.1:${server.address().port}`;
    const page = await browser.newPage();
    page.on('pageerror', (err) => { throw err; });
    const load = async () => {
      await page.goto(`${origin}/`);
      await page.evaluate((text) => {
        const script = document.createElement('script');
        script.textContent = `(() => { ${text}\n caLangCode = 'de'; window.Monitor = CaBabyphone; window.setPref = caSetDevicePref; })()`;
        document.head.append(script);
        const media = navigator.mediaDevices, open = media.getUserMedia.bind(media);
        window.busy = [];
        media.getUserMedia = async (request) => {
          if ([request.audio, request.video].some((part) => window.busy.includes(part?.deviceId?.exact))) throw new DOMException('', 'NotReadableError');
          return open(request);
        };
        window.run = async () => {
          await window.cam?.close(false);
          const cam = window.cam = new window.Monitor({
            _stationId: 'cam', _stations: [], _initialIceServers: [], _uiRoot: () => document.body,
            _hass: { connection: new EventTarget(), user: { id: 'u' }, states: {} },
          });
          cam.send = async () => true;
          void cam.start({ token: 'live', targets: [], detect: ['baby'], sensitivity: 60, duration: 1, cooldown: 1, cry_sensitivity: 'medium', cry_prefilter: 'auto' });
          while (!cam.session.stream || cam.session.panel.querySelector('[data-camera]').hidden) await new Promise((resolve) => setTimeout(resolve, 50));
          return window.read();
        };
        // Compare names: this browser hands out new ids after a reload.
        window.read = async () => {
          const devices = await media.enumerateDevices();
          const { stream, panel } = window.cam.session, note = panel.querySelector('[data-default]');
          const name = (kind) => devices.find((device) => device.deviceId === stream.getTracks().find((track) => track.kind === kind).getSettings().deviceId).label;
          return { camera: name('video'), microphone: name('audio'), note: note?.hidden === false ? note.textContent : '' };
        };
      }, source.slice(0, source.indexOf('class ChatAssistantCard extends')));
    };
    await load();
    const first = await page.evaluate(() => window.run());
    const [camera, microphone] = await page.evaluate(async (used) => {
      const devices = (await navigator.mediaDevices.enumerateDevices()).filter((device) => device.deviceId !== 'default');
      const standard = devices.filter((device) => device.kind === 'audioinput');
      window.setPref('audioinput', standard.at(-1).deviceId, standard.at(-1).label);
      const select = window.cam.session.panel.querySelector('[data-camera]');
      select.value = devices.find((device) => device.kind === 'videoinput' && device.label !== used).deviceId;
      await select.onchange();
      return [select.selectedOptions[0].text, standard.at(-1).label];
    }, first.camera);
    assert.notEqual(camera, first.camera);
    assert.notEqual(microphone, first.microphone);
    const chosen = { camera, microphone, note: '' };
    assert.deepEqual(await page.evaluate(() => window.run()), chosen);
    await load();
    assert.deepEqual(await page.evaluate(() => window.run()), chosen);

    const fallback = await page.evaluate(() => { window.busy = [localStorage.getItem('ca_dev_monitor'), window.cam.session.stream.getVideoTracks()[0].getSettings().deviceId]; return window.run(); });
    assert.deepEqual(fallback, { camera: first.camera, microphone, note: 'Kamera nicht verfügbar. Ein anderes Gerät wird benutzt.' });
    // Choosing it again by hand once it is free also ends the note.
    assert.deepEqual(await page.evaluate(async (name) => {
      window.busy = [];
      const select = window.cam.session.panel.querySelector('[data-camera]');
      select.value = [...select.options].find((option) => option.text === name).value;
      await select.onchange();
      return window.read();
    }, camera), chosen);
    // A camera that never comes back can be given up, one that is only busy cannot.
    const back = () => page.evaluateHandle(() => window.cam.session.panel.querySelector('[data-camera-back]'));
    assert.equal(await (await back()).evaluate((el) => el.hidden), true);
    const lost = await page.evaluate(() => { window.setPref('monitor', 'gone', 'Demo-Kamera'); return window.run(); });
    assert.equal(lost.note, fallback.note);
    await page.setViewport({ width: 390, height: 844 });
    const button = await back();
    assert.ok(await button.evaluate((el) => el.offsetHeight >= 44 && el.scrollWidth <= el.clientWidth));
    if (process.env.CA_UI_SHOTS) await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/camera-back.png` });
    await button.click();
    await page.waitForFunction((el) => el.hidden, {}, button);
    assert.equal((await page.evaluate(() => window.read())).note, '');
    assert.equal((await page.evaluate(() => window.run())).note, '');
    await page.evaluate(() => window.cam.close(false));
  } finally {
    await browser.close();
    server.close();
  }
});
