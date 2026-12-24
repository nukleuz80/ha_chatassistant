// Search field for Music Assistant speakers in the start dialog of the baby monitor.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const source = await readFile(new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');

test('Musik in Music Assistant suchen und wählen, ohne das Babyphone zu starten', async () => {
  const server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><meta name="viewport" content="width=device-width"><body style="--primary-color:#0288d1;--card-background-color:#fff;--primary-text-color:#222">'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({ headless: 'shell', args: process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [] });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(async (text) => {
      const script = document.createElement('script');
      script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
      document.head.append(script);
      window.calls = [];
      const monitor = window.monitor = new window.Monitor({
        _stationId: 'cam', _stations: [], _uiRoot: () => document.body,
        _hass: {
          connection: new EventTarget(), user: { id: 'u' }, states: {
            'media_player.nursery': { state: 'idle', attributes: { friendly_name: 'Kinderzimmer' } },
            'media_player.tv': { state: 'idle', attributes: { friendly_name: 'Fernseher' } },
          },
          entities: { 'media_player.nursery': { platform: 'music_assistant' } },
          callWS: async (request) => { window.calls.push(request); return [
            { uri: 'library://playlist/3', name: 'Schlaflieder', type: 'playlist' },
            { uri: 'library://radio/1', name: 'Radio Traumland', type: 'radio' },
            { uri: 'x://track/1', name: 'La Le Lu', type: 'track', artist: 'Beispielband' },
          ]; },
        },
      });
      monitor.send = async () => ({});
      monitor.start = () => { window.started = true; };
      await monitor.menu();
      window.root = [...document.body.children].map((el) => el.shadowRoot).find((root) => root?.querySelector('dialog'));
      window.$ = (key) => window.root.querySelector(key);
      window.$('.fine').open = true;
      window.$('.night-options:has([name="source"])').open = true;
      const set = (name, value) => { const el = window.$(`[name="${name}"]`); el.value = value; el.onchange(); };
      set('source', 'speaker');
      set('player', 'media_player.nursery');
      window.$('[data-query]').value = 'schlaf';
      window.$('[data-query]').focus();
    }, source.slice(0, source.indexOf('class ChatAssistantCard extends')));
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => window.root.querySelectorAll('[data-media-list] button').length === 3);
    const seen = () => page.evaluate(() => Object.fromEntries(['[data-query]', '[data-similar]', '[data-shuffle]', '[data-manual]', '[name="mediaId"]'].map((key) => [key, window.$(key).checkVisibility()])));
    assert.deepEqual(await seen(), { '[data-query]': true, '[data-similar]': true, '[data-shuffle]': true, '[data-manual]': false, '[name="mediaId"]': false });
    assert.equal(await page.evaluate(() => window.started), undefined, 'enter only searches');
    const sizes = await page.evaluate(() => ['[data-search]', '[data-query]', '[data-media-list] button'].map((key) => window.$(key).getBoundingClientRect().height));
    assert.ok(sizes.every((height) => height >= 44), String(sizes));
    assert.ok(await page.evaluate(() => window.$('dialog').scrollWidth <= window.$('dialog').clientWidth), 'fits the phone');
    const shot = (name) => process.env.CA_UI_SHOTS && page.evaluate(() => window.$('[data-query]').scrollIntoView({ block: 'center' })).then(() => page.screenshot({ path: `${process.env.CA_UI_SHOTS}/${name}.png` }));
    await shot('ma-hits');
    await page.evaluate(() => window.root.querySelectorAll('[data-media-list] button')[0].click());
    assert.equal(await page.evaluate(() => window.$('[data-chosen]').textContent), 'Schlaflieder');
    await shot('ma-chosen');
    await page.evaluate(() => { const el = window.$('[name="player"]'); el.value = 'media_player.tv'; el.onchange(); });
    assert.equal((await seen())['[data-query]'], false);
    assert.equal((await seen())['[name="mediaId"]'], true);
  } finally { await browser.close(); server.close(); }
});
