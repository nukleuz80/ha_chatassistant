// The list of alarms to rate, in a real browser.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const source = await readFile(new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
let browser;
let page;

before(async () => {
  browser = await puppeteer.launch({ headless: 'shell', args: process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [] });
  page = await browser.newPage();
  page.on('pageerror', (err) => { throw err; });
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.setContent('<!doctype html><meta name="viewport" content="width=device-width"><body style="font-family:sans-serif;--primary-color:#0288d1;--card-background-color:#fff;--primary-text-color:#222;--secondary-text-color:#666">');
  await page.evaluate((text) => {
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
  }, source.slice(0, source.indexOf('class ChatAssistantCard extends'))
    + source.slice(source.indexOf('function caEnTexts() {'))
    + source.match(/^function caDuration\([^]*?^}/m)[0]);
});

after(async () => { await browser?.close(); });

test('alarms are rated one by one, all at once or not at all', async () => {
  await page.evaluate(() => {
    window.log = [];
    window.confirm = () => true;
    const now = Date.now() / 1000;
    window.alarms = [
      { id: 'c', profile: 'baby', started: now - 60, seconds: 60, open: true },
      { id: 'b', profile: 'dog', started: now - 4000, seconds: 40, open: false },
      { id: 'a', profile: 'baby', started: now - 9000, seconds: 200, open: false },
    ];
    const card = { _stationId: 'mum', _hass: { connection: new EventTarget(), states: {}, user: { id: 'u' } }, _stations: [{ station_id: 'cam', name: 'Kinderzimmer' }], _uiRoot: () => document.body };
    const monitor = window.monitor = new window.Monitor(card);
    monitor.send = async (action, data) => {
      if (action === 'alarms') return window.alarms.length ? { cam: { token: 'live', alarms: window.alarms } } : {};
      window.log.push([action, data.ids.join(), data.label]);
      window.alarms = window.alarms.filter((alarm) => !data.ids.includes(alarm.id));
      return true;
    };
    return monitor.refreshReviews().then(() => monitor.review('cam'));
  });
  const find = (selector) => page.evaluateHandle((sel) => {
    const walk = (root) => root.querySelector(sel) ?? [...root.querySelectorAll('*')].map((el) => el.shadowRoot && walk(el.shadowRoot)).find(Boolean);
    return walk(document) ?? null;
  }, selector).then((handle) => handle.asElement());
  const text = async () => (await find('[data-review]')).evaluate((el) => el.innerText);
  assert.match(await text(), /Weinen[^]*(läuft noch|still going on)[^]*Hund|Crying[^]*Dog/);
  if (process.env.CA_SHOT) await page.screenshot({ path: process.env.CA_SHOT });
  const size = await (await find('[data-review]')).evaluate((el) => [el.scrollWidth, el.clientWidth, Math.min(...[...el.querySelectorAll('button')].map((b) => b.getBoundingClientRect().height))]);
  assert.ok(size[0] <= size[1] && size[2] >= 40, String(size));
  await (await find('[data-rate="b"]:not([data-value])')).click();
  await page.waitForFunction(() => window.monitor.reviews.get('cam')?.alarms.length === 2);
  // Another device rates one: the open list follows.
  await page.evaluate(() => {
    window.alarms.push({ id: 'd', profile: 'dog', started: Date.now() / 1000, seconds: 1, open: false });
    return window.monitor.event({ action: 'alarms', source: 'cam', token: 'live', alarms: window.alarms });
  });
  assert.ok(await find('[data-rate="d"]'));
  await (await find('[data-all]')).click();
  await page.waitForFunction(() => !window.monitor.reviews.size && !window.monitor.reviewing);
  assert.equal(await find('[data-review]'), null);
  assert.deepEqual(await page.evaluate(() => window.log), [['review', 'b', false], ['review', 'c,a,d', true]]);
});
