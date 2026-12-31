// Several rooms in one window over real WebRTC connections. The rooms are small
// stand-ins that send a tone and a moving picture. Home Assistant is a stub.
import { after, before, beforeEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import * as mdi from '@mdi/js';
import puppeteer from 'puppeteer';

const source = await readFile(new URL('../../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const NAMES = { a: 'Kinderzimmer', b: 'Wohnzimmer', c: 'Gästezimmer mit einem ziemlich langen Namen', d: 'Hobbykeller' };
let server;
let browser;
let page;

const shot = (name) => process.env.CA_UI_SHOTS && page.screenshot({ path: `${process.env.CA_UI_SHOTS}/baby-multi-${name}.png` });

before(async () => {
  server = createServer((req, res) => { res.setHeader('Content-Type', 'text/html'); res.end('<!doctype html><meta name="viewport" content="width=device-width"><body>'); });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  browser = await puppeteer.launch({
    headless: 'shell',
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
      ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [])],
  });
});

after(async () => { await browser?.close(); server?.close(); });

beforeEach(async () => {
  await page?.close();
  page = await browser.newPage();
  page.on('pageerror', (err) => { throw err; });
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.evaluate(() => localStorage.clear()); // rooms of the last test
  const code = source.slice(0, source.indexOf('class ChatAssistantCard extends'))
    + source.match(/^function caDuration\([^]*?^}/m)[0]
    + source.slice(source.indexOf('function caEnTexts() {'));
  const icons = Object.fromEntries([...new Set(source.match(/mdi:[a-z0-9-]+/g))].map((icon) => [icon,
    mdi['mdi' + icon.slice(4).replace(/(^|-)(.)/g, (_, dash, letter) => letter.toUpperCase())]]));
  await page.evaluate((text, paths, names) => {
    customElements.define('ha-icon', class extends HTMLElement {
      static observedAttributes = ['icon'];
      attributeChangedCallback() {
        if (!this.shadowRoot) this.attachShadow({ mode: 'open' });
        this.shadowRoot.innerHTML = `<style>:host{display:inline-flex;width:var(--mdc-icon-size,24px);height:var(--mdc-icon-size,24px)}</style>
          <svg viewBox="0 0 24 24" fill="currentColor" width="100%"><path d="${paths[this.getAttribute('icon')] ?? ''}"/></svg>`;
      }
    });
    // The outage deadline of 20 s and its repetition, ten times as fast
    const { setTimeout: later } = window;
    window.setTimeout = (fn, ms, ...args) => later(fn, ms === 20000 && window.fast ? 2000 : ms === 10000 && window.fast ? 1000 : ms, ...args);
    const script = document.createElement('script');
    script.textContent = `(() => { ${text}\n caSetLang({ language: 'de' }); window.english = () => caSetLang({ language: 'en' }); window.Monitor = CaBabyphone; })()`;
    document.head.append(script);
    const context = new AudioContext();
    window.rings = 0;
    window.senders = {};
    const media = (key, index) => {
      const tone = context.createOscillator(), out = context.createMediaStreamDestination();
      tone.frequency.value = 300 + 200 * index;
      tone.connect(out);
      tone.start();
      const canvas = Object.assign(document.createElement('canvas'), { width: 320, height: 240 }), draw = canvas.getContext('2d');
      let n = 0;
      setInterval(() => { draw.fillStyle = `hsl(${index * 80} 45% 40%)`; draw.fillRect(0, 0, 320, 240); draw.fillStyle = '#fff'; draw.fillRect(n++ % 300, 110, 20, 20); }, 100);
      return [out.stream.getAudioTracks()[0], canvas.captureStream(10).getVideoTracks()[0]];
    };
    Object.keys(names).forEach((key, i) => { window.senders[key] = { tracks: media(key, i) }; });
    window.create = () => {
      const mum = window.mum = new window.Monitor({
        _stationId: 'mum', _stations: Object.entries(names).map(([station_id, name]) => ({ station_id, name })), _initialIceServers: [],
        _uiRoot: () => document.body, _audioSynth: { playRingChime() { window.rings++; } },
        _hass: { connection: new EventTarget(), states: {}, user: { id: 'u' }, config: { unit_system: { temperature: '°C' } } },
      });
      window.sent = [];
      mum.send = async (action, data = {}) => {
        window.sent.push([action, data.source]);
        const sender = window.senders[data.source];
        if (action === 'list') return data.view === 'late' ? {} : Object.fromEntries(Object.keys(names).map((key) => [key, 't' + key]));
        if (action === 'answer') { await sender.pc.setRemoteDescription({ type: 'answer', sdp: data.sdp }); return true; }
        if (action !== 'watch' && action !== 'resume') return true;
        if (!('video' in data)) return true; // Preferences do not start a new stream.
        if (sender.gone) return 'offline';
        later(async () => {
          sender.pc?.close();
          const pc = sender.pc = new RTCPeerConnection();
          const stream = new MediaStream(sender.tracks);
          for (const track of sender.tracks) {
            if (track.kind === 'audio' || data.video) pc.addTransceiver(track, { direction: track.kind === 'audio' && data.talk ? 'sendrecv' : 'sendonly', streams: [stream] });
          }
          await pc.setLocalDescription();
          if (pc.iceGatheringState !== 'complete') await new Promise((resolve) => { pc.onicegatheringstatechange = () => pc.iceGatheringState === 'complete' && resolve(); });
          void mum.event({ action: 'offer', peer: data.source, token: data.token, sdp: pc.localDescription.sdp, talk: data.talk });
        }, 0);
        return { critical: null, push_actions: false, phones: [{ service: 'mobile_app_test', name: 'Handy' }] };
      };
      return mum;
    };
  }, code, icons, NAMES);
});

const look = async (width, dark = false) => {
  // Switching to a mobile viewport would reload the page and end every room.
  await page.setViewport({ width, height: width < 700 ? 844 : 900 });
  await page.evaluate((d) => {
    document.body.style.cssText = d
      ? '--primary-color:#03a9f4;--card-background-color:#1c1c1c;--primary-text-color:#e1e1e1;--secondary-text-color:#9b9b9b;--divider-color:#444;background:#111;color-scheme:dark'
      : '--primary-color:#0288d1;--card-background-color:#fff;--primary-text-color:#222;--secondary-text-color:#666;--divider-color:#ddd;background:#fafafa';
  }, dark);
};
const watch = async (...keys) => {
  await page.evaluate(async (list) => {
    const mum = window.mum ?? window.create();
    if (!mum.live.size) await mum.refreshLive();
    await Promise.all(list.map((key) => mum.watch(key, 't' + key)));
  }, keys);
  await page.waitForFunction((list) => list.every((key) => window.mum.views.get(key)?.connected && window.mum.views.get(key).playing), {}, keys);
};
const layout = () => page.evaluate(() => {
  const dialog = window.mum.shared.panel, box = (el) => el.getBoundingClientRect();
  const visible = (el) => el.checkVisibility({ visibilityProperty: true });
  return {
    wide: dialog.scrollWidth - dialog.clientWidth,
    small: [...dialog.querySelectorAll('button')].filter(visible).filter((b) => box(b).width < 44 || box(b).height < 44).map((b) => b.outerHTML.slice(0, 90)),
    title: dialog.querySelector('.doorbell-title').textContent, clock: dialog.querySelector('.doorbell-clock').textContent,
    rows: [...dialog.querySelectorAll('.baby-row')].filter(visible).length,
    details: [...dialog.querySelectorAll('[data-picture]')].filter(visible).length,
    columns: new Set([...dialog.querySelectorAll('.baby-view')].map((el) => Math.round(box(el).left))).size,
  };
});
// The rooms whose sound is really arriving, measured at the receiving end
const incoming = () => page.evaluate(async () => {
  const out = {};
  for (const [key, pc] of window.mum.peers) (await pc.getStats()).forEach((r) => { if (r.type === 'inbound-rtp' && r.kind === 'audio') out[key] = r.totalAudioEnergy; });
  return out;
});
const hears = async (...keys) => {
  // A new connection has nothing to report before its first packet.
  assert.deepEqual(await page.evaluate(() => [...window.mum.peers.keys()].sort()), keys);
  const start = await incoming();
  await page.waitForFunction(async (before) => {
    for (const [key, pc] of window.mum.peers) {
      let energy = 0;
      (await pc.getStats()).forEach((r) => { if (r.type === 'inbound-rtp' && r.kind === 'audio') energy = r.totalAudioEnergy; });
      if (!(energy - (before[key] ?? 0) > 0.0001)) return false;
    }
    return true;
  }, { timeout: 15000, polling: 250 }, start);
};

test('Ein Raum sieht aus wie bisher, zwei und vier teilen sich ein Fenster ohne seitliches Scrollen', async () => {
  await look(390);
  await watch('a');
  let seen = await layout();
  assert.deepEqual([seen.title, seen.clock, seen.rows, seen.details, seen.wide], ['Kinderzimmer', 'Verbunden', 0, 1, 0]);
  await shot('1-phone');
  await watch('b');
  for (const [width, columns] of [[390, 1], [1280, 2]]) for (const dark of [false, true]) {
    await look(width, dark);
    seen = await layout();
    assert.deepEqual(seen, { wide: 0, small: [], title: 'Babyphones', clock: '2 von 2 verbunden', rows: 2, details: 0, columns });
    await shot(`2-${width}${dark ? '-dark' : ''}`);
  }
  await watch('c', 'd');
  await page.evaluate(async () => {
    for (const key of ['a', 'c']) await window.mum.views.get(key).rowPicture.onclick();
  });
  await page.waitForFunction(() => ['a', 'c'].every((key) => window.mum.views.get(key).media.videoWidth && window.mum.views.get(key).connected));
  for (const width of [320, 390, 1280]) for (const dark of [false, true]) {
    await look(width, dark);
    seen = await layout();
    assert.deepEqual(seen, { wide: 0, small: [], title: 'Babyphones', clock: '4 von 4 verbunden', rows: 4, details: 0, columns: width > 700 ? 2 : 1 });
    await shot(`4-${width}${dark ? '-dark' : ''}`);
  }
  await hears('a', 'b', 'c', 'd');
});

test('Aufklappen zeigt die ganze Ansicht, ein Klimaalarm bleibt auch zugeklappt sichtbar', async () => {
  await look(390);
  await watch('a', 'b');
  await page.evaluate(() => window.mum.event({ action: 'room', source: 'b', token: 'tb', room: { temperature: 29, unit: '°C', humidity: 45, issues: ['hot'] } }));
  const shown = (key) => page.evaluate((k) => {
    const { panel } = window.mum.views.get(k), see = (q) => panel.querySelector(q).checkVisibility();
    return { climate: see('[data-nursery]'), issue: see('[data-issue]') && panel.querySelector('[data-issue]').textContent !== '', picture: see('[data-picture]'), leave: see('[data-leave]') };
  }, key);
  assert.deepEqual(await shown('a'), { climate: false, issue: false, picture: false, leave: false });
  assert.deepEqual(await shown('b'), { climate: true, issue: true, picture: false, leave: false });
  await shot('climate');
  await page.evaluate(() => window.mum.views.get('a').panel.querySelector('[data-row-open]').click());
  assert.deepEqual(await shown('a'), { climate: false, issue: false, picture: true, leave: true });
  assert.deepEqual((await layout()).small, []);
  await shot('open');
  await page.evaluate(() => window.mum.views.get('a').panel.querySelector('[data-leave]').click());
  const seen = await layout();
  assert.deepEqual([seen.title, seen.clock, seen.rows, seen.details], ['Wohnzimmer', 'Verbunden', 0, 1]);
});

test('Fällt ein Raum aus, warnt nur dieser, der andere bleibt hörbar', async () => {
  await look(390);
  await page.evaluate(() => { window.fast = true; });
  await watch('a', 'b');
  await page.evaluate(() => {
    const { a } = window.senders;
    a.gone = true;
    a.pc.close();
    void window.mum.event({ action: 'offline', source: 'a', token: 'ta' });
    window.mum.views.get('b').rowSound.click(); // muting another room changes nothing
    window.mum.views.get('b').rowSound.click();
  });
  await page.waitForFunction(() => window.rings >= 2);
  const state = () => page.evaluate(() => Object.fromEntries([...window.mum.views].map(([key, s]) => [key, { warns: s.warning.checkVisibility(), connected: s.connected, muted: s.media.muted }])));
  assert.deepEqual(await state(), { a: { warns: true, connected: false, muted: false }, b: { warns: false, connected: true, muted: false } });
  await hears('b');
  assert.equal((await layout()).clock, '1 von 2 verbunden');
  await shot('outage');
  // It comes back by itself.
  await page.evaluate(() => { window.senders.a.gone = false; void window.mum.event({ action: 'online', source: 'a', token: 'ta' }); });
  await page.waitForFunction(() => window.mum.views.get('a').connected);
  assert.equal((await state()).a.warns, false);
  await hears('a', 'b');
});

test('Ein Alarm holt seinen Raum nach oben, ohne den Ton zu unterbrechen', async () => {
  await look(390);
  await watch('a', 'b');
  const kept = await page.evaluate(async () => {
    const { mum } = window, media = mum.views.get('b').media;
    let paused = 0;
    media.addEventListener('pause', () => { paused++; });
    await mum.event({ action: 'alert', source: 'b', token: 'tb', trigger: 'yamnet', live: true });
    for (const alert of mum.alerts.values()) alert.dialog.close();
    await new Promise((resolve) => setTimeout(resolve, 300));
    const top = (key) => mum.views.get(key).panel.getBoundingClientRect().top;
    return { first: top('b') < top('a'), paused, playing: !media.paused, text: mum.views.get('b').alarm.textContent };
  });
  assert.deepEqual([kept.first, kept.paused, kept.playing], [true, 0, true]);
  assert.match(kept.text, /^Weinen erkannt \(YAMNet\) · \d\d:\d\d/);
  await shot('alarm');
});

test('Sprechen geht an einen Raum und schaltet alle stumm, danach gilt der alte Zustand', async () => {
  await look(390);
  await watch('a', 'b', 'c');
  const muted = () => page.evaluate(() => [...window.mum.views.values()].map((s) => s.media.muted));
  await page.evaluate(() => {
    window.mum.views.get('b').rowSound.click();
    window.mum.views.get('a').panel.querySelector('[data-row-open]').click();
  });
  assert.deepEqual(await muted(), [false, true, false]);
  const button = await page.evaluateHandle(() => window.mum.views.get('a').talkButton);
  await button.scrollIntoView();
  const box = await button.boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.waitForFunction(() => window.mum.views.get('a').talkButton.dataset.state === 'on');
  assert.deepEqual(await muted(), [true, true, true]);
  assert.deepEqual(await page.evaluate(() => [...window.mum.views.values()].map((s) => !!s.voiceSender.track)), [true, false, false]);
  await shot('talk');
  await page.mouse.up();
  await page.waitForFunction(() => window.mum.views.get('a').talkButton.dataset.state === 'off');
  assert.deepEqual(await muted(), [false, true, false]);
});

test('Nach dem Neuladen sind alle Räume wieder da', async () => {
  await look(390);
  await watch('a', 'b');
  await page.evaluate(async () => {
    window.dispatchEvent(new Event('pagehide'));
    window.mum.destroy();
    await window.create().reconnect();
  });
  await page.waitForFunction(() => ['a', 'b'].every((key) => window.mum.views.get(key)?.connected));
  assert.deepEqual(await page.evaluate(() => window.sent.filter(([action]) => action === 'resume')), [['resume', 'a'], ['resume', 'b']]);
  await hears('a', 'b');
});

test('Watch all starts audio only and keeps reviews and phone choices with their room', async () => {
  await look(320);
  const label = await page.evaluate(async () => {
    window.english();
    const mum = window.create();
    await mum.menu({ sources: { a: 'ta', b: 'tb' } });
    const button = [...document.body.children].find(el => el.shadowRoot?.querySelector('[data-watch-all]'))
      .shadowRoot.querySelector('[data-watch-all]');
    button.focus();
    return button.textContent.trim();
  });
  assert.equal(label, 'Watch and listen to all');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.mum.views.size === 2 && [...window.mum.views.values()].every(s => s.connected));
  const result = await page.evaluate(async () => {
    const mum = window.mum;
    const views = [...mum.views.values()];
    for (const s of views) s.panel.querySelector('[data-row-open]').click();
    const fields = selector => views.map(s => s.panel.querySelector(selector));
    const values = selector => fields(selector).map(field => field.value);
    const phones = '[data-push] select', modes = '[data-critical-mode]';
    const before = values(phones);
    const [phone] = fields(phones);
    phone.value = 'mobile_app_test';
    await phone.onchange();
    const [, mode] = fields(modes);
    mode.value = 'off';
    await mode.onchange();
    const alarm = { id: 'one', profile: 'baby', started: Date.now() / 1000, seconds: 5 };
    await mum.event({ action: 'alarms', source: 'b', token: 'tb', alarms: [alarm] });
    const reviews = fields('[data-reviews]').map(el => el.textContent);
    fields('[data-reviews]')[1].querySelector('button').click();
    const review = mum.reviewing.dialog.querySelector('[data-review]').textContent;
    mum.reviewing.dialog.close();
    return {
      video: views.map(s => s.picture.checked), before, phones: values(phones), modes: values(modes),
      actions: fields('[data-push-actions]').map(el => el.checked),
      reviews, correctRoom: review.includes('Wohnzimmer'), title: mum.shared.panel.querySelector('.doorbell-title').textContent,
    };
  });
  assert.deepEqual(result, {
    video: [false, false], before: ['', ''], phones: ['mobile_app_test', ''], modes: ['off', 'off'],
    actions: [false, false], reviews: ['', 'Rate 1 alarm'], correctRoom: true, title: 'Baby monitors',
  });
  assert.equal((await layout()).wide, 0);
  await hears('a', 'b');
});

test('a stale room picker cannot replace a live stream opened from an alert', async () => {
  await watch('a');
  const pick = await page.evaluateHandle(async () => {
    const { mum } = window;
    mum.shared.panel.querySelector('[data-add]').click();
    const button = [...document.body.children].find(el => el.shadowRoot?.querySelector('[data-pick]'))
      .shadowRoot.querySelector('[data-pick="0"]');
    await mum.event({ action: 'online', source: 'b', token: 'new' });
    await mum.event({ action: 'alert', source: 'b', token: 'new', live: true });
    const [alert] = mum.alerts.values();
    alert.dialog.querySelector('[data-watch]').click();
    return button;
  });
  await page.waitForFunction(() => window.mum.views.get('b')?.playing);
  const result = await page.evaluate(async button => {
    const { mum, sent } = window;
    const peer = mum.peers.get('b');
    sent.length = 0;
    button.click();
    await new Promise(resolve => setTimeout(resolve, 0));
    return [mum.peers.get('b') === peer, mum.views.get('b')?.token, sent.filter(([op]) => op === 'watch')];
  }, pick);
  assert.deepEqual(result, [true, 'new', []]);
  await hears('a', 'b');
});

test('destroy closes the room picker and prevents queued clicks from starting a viewer', async () => {
  await watch('a');
  const result = await page.evaluate(async () => {
    const { mum, sent } = window;
    mum.shared.panel.querySelector('[data-add]').click();
    const picker = [...document.body.children].find(el => el.shadowRoot?.querySelector('[data-pick]'))
      .shadowRoot.querySelector('dialog');
    const button = picker.querySelector('[data-pick]');
    mum.destroy();
    const open = picker.open;
    sent.length = 0;
    button.click();
    await mum.watch('c', 'tc');
    return [open, mum.views.size, !!mum.connection, sent.filter(([op]) => op === 'watch')];
  });
  assert.deepEqual(result, [false, 0, false, []]);
});
