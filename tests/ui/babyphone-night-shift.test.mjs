// Night shift on a parent device: who is on duty, take over, hand over and "I'm going".
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const card = process.env.CA_UI_CARD ?? new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url);
const source = await readFile(card, 'utf8');
let server;
let browser;

before(async () => {
  server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><html lang="de"><meta name="viewport" content="width=device-width"><body>'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  browser = await puppeteer.launch({ headless: 'shell', args: process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [] });
});

after(async () => {
  await browser?.close();
  server?.close();
});

/** A parent device; window.night answers like ws/night_shift.py. */
async function open(t, { lang = 'de', dark = false, admin = false, width = 390 } = {}) {
  const page = await browser.newPage();
  t.after(() => page.close());
  const errors = [];
  page.on('pageerror', (err) => errors.push(err.message));
  t.after(() => assert.deepEqual(errors, []));
  await page.setViewport({ width, height: 844 });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.evaluate((text, language, isDark, isAdmin) => {
    if (isDark) {
      const style = document.createElement('style');
      style.textContent = ':root {--card-background-color:#1c1c1c;--primary-text-color:#e1e1e1;--secondary-text-color:#9b9b9b;--divider-color:rgba(225,225,225,.12)} body {background:#111}';
      document.head.append(style);
    }
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n caLangCode = '${language}'; window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
    window.calls = [];
    window.asked = [];
    window.confirm = (question) => { window.asked.push(question); return window.answer ?? true; };
    window.night = { on_duty: null, mine: false, since: null, alarms: [], settled: [], lost: false, grace: 120 };
    window.gone = [];
    // An alarm Home Assistant holds back for this account
    window.raise = (id, source = 'cam') => window.night.alarms.push({ id, source, trigger: 'yamnet' });
    // Sent to everybody without a confirmation
    window.lapse = (id) => { window.night.alarms = window.night.alarms.filter((a) => a.id !== id); };
    const backend = async ({ type, action, source, alarm }) => {
      if (type !== 'chatassistant/night_shift') return {};
      window.calls.push(action);
      if (action === 'go') window.gone.push(alarm ? source + '/' + alarm : '-');
      if (window.broken) throw new Error('unknown_command');
      const since = '2026-01-01T21:10:00+00:00';
      if (action === 'start') Object.assign(window.night, { on_duty: 'me', mine: true, since, lost: false });
      if (action === 'end') Object.assign(window.night, { on_duty: null, mine: false, since: null, alarms: [] });
      let confirmed = false;
      if (action === 'go') {
        const entry = window.night.alarms.find((a) => a.id === alarm && a.source === source);
        if (entry) {
          window.lapse(alarm);
          window.night.settled.push(alarm);
          confirmed = true;
        }
      }
      const state = { ...window.night, alarms: [...window.night.alarms], waiting: window.night.alarms.length };
      return action === 'go' ? { ...state, confirmed } : state;
    };
    window.baby = new window.Monitor({
      _stationId: 'mum', _stations: [{ station_id: 'cam', name: 'Kinderzimmer' }], _initialIceServers: [],
      _hass: {
        connection: new EventTarget(), user: { id: 'me', is_admin: isAdmin }, callWS: backend, config: {},
        states: { 'person.sam': { state: 'home', attributes: { user_id: 'other', friendly_name: 'Sam <b>Muster</b>' } } },
      },
    });
    window.shift = () => [...document.body.children].map((el) => el.shadowRoot?.querySelector('[data-shift]')).filter(Boolean).at(-1);
    window.tap = (action, box = window.shift()) => box.querySelector(`[data-shift-do="${action}"]`).click();
    window.other = () => Object.assign(window.night, { on_duty: 'other', mine: false, since: '2026-01-01T21:10:00+00:00' });
  }, source, lang, dark, admin);
  return page;
}

const says = (page, text) => page.waitForFunction((part) => window.shift()?.textContent.includes(part), { timeout: 15000 }, text);
const actions = (page) => page.evaluate(() => [...window.shift().querySelectorAll('[data-shift-do]')].map((el) => el.dataset.shiftDo));
const A = 'a'.repeat(32);
const B = 'b'.repeat(32);
const calls = (page) => page.evaluate(() => window.calls.filter((action) => action !== 'status'));

async function shot(page, name) {
  if (!process.env.CA_UI_SHOTS) return;
  await mkdir(process.env.CA_UI_SHOTS, { recursive: true });
  await page.screenshot({ path: `${process.env.CA_UI_SHOTS}/${name}.png` });
}

test('Menü: Dienst übernehmen, Übergabe erklärt, beenden nur nach Rückfrage', async (t) => {
  const page = await open(t);
  await page.evaluate(() => window.baby.menu({ sources: {}, targets: [] }));
  await says(page, 'Niemand hat Nachtschicht. Weinen weckt alle.');
  assert.deepEqual(await actions(page), ['start']);
  await shot(page, 'night-shift-none');

  await page.evaluate(() => window.tap('start'));
  await says(page, 'Du hast Nachtschicht seit');
  assert.deepEqual(await actions(page), ['end']);
  await says(page, 'Bis dahin bleibst du zuständig.');
  await page.evaluate(() => { window.shift().querySelector('details').open = true; });
  await shot(page, 'night-shift-mine');

  await page.evaluate(() => { window.answer = false; window.tap('end'); });
  assert.deepEqual(await calls(page), ['start']);
  await page.evaluate(() => { window.answer = true; window.tap('end'); });
  await says(page, 'Niemand hat Nachtschicht');
  assert.deepEqual(await calls(page), ['start', 'end']);
  assert.equal(await page.evaluate(() => window.asked.length), 2);

  const boxes = await page.evaluate(() => {
    const box = window.shift();
    return { wide: box.scrollWidth > box.clientWidth, low: [...box.querySelectorAll('button')].some((el) => el.offsetHeight < 44) };
  });
  assert.deepEqual(boxes, { wide: false, low: false });
});

test('Dienst einer anderen Person: Name sicher anzeigen, Übernahme mit Rückfrage', async (t) => {
  const page = await open(t, { dark: true });
  await page.evaluate(() => { window.other(); return window.baby.menu({ sources: {}, targets: [] }); });
  await says(page, 'Sam <b>Muster</b> hat Nachtschicht seit');
  assert.deepEqual(await actions(page), ['start'], 'only an administrator may end the shift of somebody else');
  await shot(page, 'night-shift-other');
  await page.evaluate(() => { window.answer = false; window.tap('start'); });
  assert.deepEqual(await calls(page), []);
  assert.match(await page.evaluate(() => window.asked[0]), /Nachtschicht von Sam .* übernehmen\?/);
  await page.evaluate(() => { window.answer = true; window.tap('start'); });
  await says(page, 'Du hast Nachtschicht');
});

test('Administrator darf die Nachtschicht einer anderen Person beenden', async (t) => {
  const page = await open(t, { admin: true });
  await page.evaluate(() => { window.other(); return window.baby.menu({ sources: {}, targets: [] }); });
  await says(page, 'hat Nachtschicht seit');
  assert.deepEqual(await actions(page), ['start', 'end']);
});

test('Live-Ansicht: „Ich gehe“ mit einem Tipp, dann ist kein Alarm mehr offen', async (t) => {
  const page = await open(t);
  await page.evaluate(() => {
    Object.assign(window.night, { on_duty: 'me', mine: true, since: '2026-01-01T21:10:00+00:00' });
    window.raise('a'.repeat(32));
    window.baby.connectViewer = () => {};
    window.baby.listen = () => { window.baby.connection = new EventTarget(); };
    window.baby.watch('cam', 'token');
  });
  await says(page, 'Weinen gemeldet. Geht niemand, werden gleich alle geweckt.');
  assert.equal((await actions(page))[0], 'go');
  await shot(page, 'night-shift-alarm');
  await page.evaluate(() => window.tap('go'));
  await says(page, 'Du hast den Alarm bestätigt.');
  assert.deepEqual(await calls(page), ['go']);
  assert.deepEqual(await page.evaluate(() => window.gone), ['cam/' + A], 'exactly this alarm');
  assert.deepEqual(await actions(page), ['end']);
});

test('Alarmfenster bestätigt nur den eigenen Alarm, auch nach dem Schließen nie einen späteren', async (t) => {
  const page = await open(t, { lang: 'en' });
  await page.evaluate((id) => {
    window.other();
    window.raise(id);
    return window.baby.event({ action: 'alert', source: 'cam', token: 'token', trigger: 'yamnet', night_id: id });
  }, A);
  await says(page, 'I’m going');
  assert.deepEqual(await actions(page), ['go']);
  await page.evaluate(() => window.tap('go'));
  await says(page, 'You confirmed this alert.');
  await shot(page, 'night-shift-alert-en');
  assert.deepEqual(await page.evaluate(() => window.gone), ['cam/' + A]);
  assert.deepEqual(await actions(page), []);
  // Closed; a second alarm follows: only its own window may confirm it
  await page.evaluate((id) => {
    [...document.body.children].map((el) => el.shadowRoot).filter(Boolean).at(-1).querySelector('dialog').close();
    window.raise(id);
  }, B);
  await new Promise((resolve) => setTimeout(resolve, 3500));
  assert.deepEqual(await page.evaluate(() => window.gone), ['cam/' + A]);
  assert.equal(await page.evaluate(() => window.night.alarms.length), 1, 'the new alarm still waits');
});

test('Alter Server ohne Alarm-Kennung: kein „Ich gehe“, es klingelt', async (t) => {
  const page = await open(t);
  await page.evaluate(() => { window.other(); window.raise('a'.repeat(32)); });
  await alarm(page, { held: true });
  assert.deepEqual(await alarms(page), { rings: 1, open: 1, silent: false });
  await new Promise((resolve) => setTimeout(resolve, 500));
  assert.equal(await page.evaluate(() => window.shift().hidden), true);
  assert.deepEqual(await calls(page), []);
});

test('Nur eine erfolgreiche Bestätigung wird als solche angezeigt', async (t) => {
  const page = await open(t);
  await page.evaluate(() => {
    window.other();
    window.raise('a'.repeat(32));
    window.baby.connectViewer = () => {};
    window.baby.listen = () => { window.baby.connection = new EventTarget(); };
    window.baby.watch('cam', 'token');
  });
  await says(page, 'Ich gehe');
  await page.evaluate(() => { window.broken = true; window.tap('go'); });
  await says(page, 'Bestätigung fehlgeschlagen. Tippe noch einmal.');
  assert.equal((await actions(page))[0], 'go');
  await page.evaluate(() => { window.broken = false; window.lapse('a'.repeat(32)); window.tap('go'); });
  await says(page, 'Es wartet kein Alarm mehr.');
  assert.deepEqual(await page.evaluate(() => window.shift().textContent.includes('Du hast den Alarm bestätigt')), false);
});

test('Ohne Nachtschicht im Backend oder bei anderen Geräuschen bleibt alles wie bisher', async (t) => {
  const page = await open(t);
  await page.evaluate(() => { window.broken = true; return window.baby.menu({ sources: {}, targets: [] }); });
  await page.waitForFunction(() => window.calls.length > 0);
  assert.equal(await page.evaluate(() => window.shift().hidden), true);
  await page.evaluate(() => {
    window.broken = false;
    window.other();
    return window.baby.event({ action: 'alert', source: 'cam', token: 'token', trigger: 'yamnet', profile: 'dog' });
  });
  const boxes = await page.evaluate(() => [...document.body.children].map((el) => el.shadowRoot).filter(Boolean).at(-1).querySelectorAll('[data-shift]').length);
  assert.equal(boxes, 0);
});

/** The open alarm windows (a closed one leaves the page a moment later) and how often it rang. */
const alarms = (page) => page.evaluate(() => ({
  rings: window.rings,
  open: [...document.body.children].filter((el) => el.shadowRoot?.querySelector('dialog[open]')).length,
  silent: Boolean(window.shift()?.closest('dialog').textContent.includes('Hier bleibt es still')),
}));

async function alarm(page, data) {
  await page.evaluate((event) => {
    if (window.rings === undefined) {
      window.rings = 0;
      window.baby.card._audioSynth = { playRingChime: () => { window.rings += 1; } };
    }
    return window.baby.event({ action: 'alert', source: 'cam', token: 'token', trigger: 'yamnet', profile: 'baby', ...event });
  }, data);
}

test('Ohne Dienst bleibt die Karte stumm, bis alle geweckt werden', async (t) => {
  const page = await open(t);
  await page.evaluate(() => { window.other(); window.raise('a'.repeat(32)); });
  await alarm(page, { held: true, alert_id: 'a1', night_id: A });
  await says(page, 'Ich gehe');
  assert.deepEqual(await alarms(page), { rings: 0, open: 1, silent: true });
  await shot(page, 'night-shift-held');
  await page.evaluate(() => window.lapse('a'.repeat(32)));
  await alarm(page, { held: false, escalated: true, alert_id: null, night_id: A });
  assert.deepEqual(await alarms(page), { rings: 1, open: 1, silent: false });
  const rated = await page.evaluate(async () => {
    const sent = [];
    window.baby.send = async (action, data) => { sent.push([action, data.alert_id]); return true; };
    window.shift().closest('dialog').querySelector('[data-yes]').click();
    await new Promise((resolve) => setTimeout(resolve, 50));
    return sent;
  });
  assert.deepEqual(rated, [['feedback', 'a1']], 'the alarm can still be rated');
});

test('Stummes Fenster schließt nur, wenn jemand geht, und klingelt bei verpasster Eskalation', async (t) => {
  const page = await open(t);
  await page.evaluate(() => { window.other(); window.raise('a'.repeat(32)); });
  await alarm(page, { held: true, night_id: A });
  await says(page, 'Ich gehe');
  // Somebody else confirms: the silent window closes without a sound
  await page.evaluate(() => { window.lapse('a'.repeat(32)); window.night.settled.push('a'.repeat(32)); });
  await page.waitForFunction(() => !window.shift(), { timeout: 6000 });
  assert.equal((await alarms(page)).rings, 0);
  // The next alarm goes to everybody, but that message is lost: it rings anyway
  await page.evaluate(() => window.raise('b'.repeat(32)));
  await alarm(page, { held: true, night_id: B });
  await says(page, 'Ich gehe');
  await shot(page, 'night-shift-held');
  await page.evaluate(() => window.lapse('b'.repeat(32)));
  await page.waitForFunction(() => window.rings === 1, { timeout: 6000 });
  assert.deepEqual(await alarms(page), { rings: 1, open: 1, silent: false });
  assert.equal(await page.evaluate(() => window.shift().closest('dialog').querySelector('[role=alert]') !== null), true);
});

test('Ein neuer stiller Alarm macht ein klingelndes Fenster nicht stumm', async (t) => {
  const page = await open(t);
  await page.evaluate(() => { window.other(); window.raise('a'.repeat(32)); });
  await alarm(page, { held: false, escalated: true, night_id: A });
  assert.deepEqual(await alarms(page), { rings: 1, open: 1, silent: false });
  await page.evaluate(() => window.raise('b'.repeat(32)));
  await alarm(page, { held: true, night_id: B });
  assert.deepEqual(await alarms(page), { rings: 2, open: 1, silent: false });
});

test('Im Dienst, am gemeinsamen Gerät und ohne das Feld klingelt es sofort', async (t) => {
  const page = await open(t);
  await alarm(page, { held: false });
  assert.deepEqual(await alarms(page), { rings: 1, open: 1, silent: false });
  await alarm(page, {});
  assert.deepEqual(await alarms(page), { rings: 2, open: 1, silent: false });
});

test('Geschlossene Fenster fragen nicht weiter', async (t) => {
  const page = await open(t);
  await page.evaluate((id) => { window.other(); window.raise(id); return window.baby.event({ action: 'alert', source: 'cam', token: 'token', trigger: 'yamnet', night_id: id }); }, A);
  await says(page, 'Ich gehe');
  const count = await page.evaluate(() => {
    [...document.body.children].map((el) => el.shadowRoot).filter(Boolean).at(-1).querySelector('dialog').close();
    return window.calls.length;
  });
  await new Promise((resolve) => setTimeout(resolve, 3500));
  assert.equal(await page.evaluate(() => window.calls.length), count);
});

test('Zwei Sender im Menü lassen sich einzeln per Tastatur bestätigen', async (t) => {
  const page = await open(t, { width: 320 });
  await page.evaluate(([first, second]) => {
    window.other();
    window.raise(first);
    window.raise(second, 'second');
    window.baby.card._stations.push({ station_id: 'second', name: 'Nebenraum' });
    return window.baby.menu({ sources: {}, targets: [] });
  }, [A, B]);
  await says(page, 'Ich gehe · Nebenraum');
  await says(page, 'Ich gehe · Kinderzimmer');
  await page.evaluate(() => window.shift().querySelectorAll('[data-shift-do="go"]')[1].focus());
  await page.keyboard.press('Enter');
  await says(page, 'Du hast den Alarm bestätigt.');
  assert.deepEqual(await page.evaluate(() => window.gone), ['second/' + B]);
  assert.deepEqual(await page.evaluate(() => window.night.alarms.map(a => a.id)), [A]);
  assert.equal(await page.evaluate(() => window.shift().scrollWidth <= window.shift().clientWidth), true);
});

test('Verschwindet der Alarm vor der Bestätigung, klingelt das stumme Fenster', async (t) => {
  const page = await open(t);
  await page.evaluate(id => { window.other(); window.raise(id); }, A);
  await alarm(page, { held: true, night_id: A });
  await says(page, 'Ich gehe');
  await page.evaluate(id => { window.lapse(id); window.tap('go'); }, A);
  await says(page, 'Es wartet kein Alarm mehr.');
  assert.deepEqual(await alarms(page), { rings: 1, open: 1, silent: false });
  assert.deepEqual(await actions(page), []);
});

test('Nicht prüfbare oder fremde Alarmkennung hält das Fenster nicht stumm', async (t) => {
  const page = await open(t);
  await page.evaluate(id => { window.other(); window.raise(id, 'second'); }, A);
  await alarm(page, { held: true, night_id: A });
  await page.waitForFunction(() => window.rings === 1);
  assert.deepEqual(await actions(page), []);
  await page.evaluate(() => { window.broken = true; });
  await alarm(page, { token: 'another', held: true, night_id: B });
  await page.waitForFunction(() => window.rings === 2);
  assert.deepEqual(await calls(page), []);
});

test('Bewertung eines früheren Alarms wird nicht auf einen anderen übertragen', async (t) => {
  const page = await open(t);
  await page.evaluate(id => { window.other(); window.raise(id); }, A);
  await alarm(page, { held: true, night_id: A, alert_id: 'old' });
  await says(page, 'Ich gehe');
  await alarm(page, { escalated: true, night_id: B });
  assert.equal(await page.evaluate(() => window.shift().closest('dialog').querySelector('[data-yes]')), null);
});

test('Eigene Bestätigung schließt das stumme Fenster ohne Klingeln', async (t) => {
  const page = await open(t);
  await page.evaluate(id => { window.other(); window.raise(id); }, A);
  await alarm(page, { held: true, night_id: A });
  await says(page, 'Ich gehe');
  await page.evaluate(() => window.tap('go'));
  await page.waitForFunction(() => !window.shift(), { timeout: 6000 });
  assert.deepEqual(await page.evaluate(() => window.gone), ['cam/' + A]);
  assert.equal((await alarms(page)).rings, 0);
});
