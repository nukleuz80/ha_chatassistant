// Starting the music may interrupt the audio of the browser for a moment.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const source = await readFile(new URL(process.env.CA_CARD || '../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');

test('Bildschirmschoner bleibt beim Start der Musik an und weicht erst einer dauerhaften Pause', async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><body>'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
  try {
    const page = await browser.newPage();
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async (text) => {
      const script = document.createElement('script');
      script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
      document.head.append(script);
      const cam = window.cam = new window.Monitor({ _stationId: 'cam', _stations: [], _initialIceServers: [], _uiRoot: () => document.body, _hass: { connection: new EventTarget(), user: { id: 'u' }, states: {} } });
      cam.send = async () => true;
      Object.assign(cam.night, { musicSaver: true, sound: 'pink', delay: 1 });
      await cam.start({ token: 'live', targets: [], detect: ['baby'], sensitivity: 90, duration: 1, cooldown: 1, cry_sensitivity: 'medium', cry_prefilter: 'auto' });
      window.sleeping = () => cam.session.panel.classList.contains('sleeping');
      window.states = [];
      cam.session.context.addEventListener('statechange', () => window.states.push([cam.session.context.state, window.sleeping()]));
    }, source.slice(0, source.indexOf('class ChatAssistantCard extends')));
    await page.waitForFunction(() => window.sleeping());
    await page.waitForFunction(() => window.cam.session.saver.music.active);
    // What the card itself does when the audio clock stands still
    await page.evaluate(async () => { const { context } = window.cam.session; await context.suspend(); await context.resume(); });
    await new Promise((resolve) => setTimeout(resolve, 500));
    assert.ok(await page.evaluate(() => window.states.some(([state]) => state === 'suspended')));
    assert.equal(await page.evaluate(() => window.sleeping()), true, 'short pause');
    // A pause the browser does not end by itself
    await page.evaluate(() => { const { context } = window.cam.session; context.resume = () => new Promise(() => {}); return context.suspend(); });
    await page.waitForFunction(() => !window.sleeping(), { timeout: 8000 });
    assert.equal(await page.evaluate(() => window.cam.session.panel.querySelector('[data-resume]').checkVisibility()), true);
    await page.evaluate(() => window.cam.close(false));
  } finally { await browser.close(); server.close(); }
});
