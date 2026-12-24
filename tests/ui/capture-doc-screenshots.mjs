import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import puppeteer from 'puppeteer';
import { capture } from './screenshots.mjs';

const files = new Map([
  ['/', ['mock.html', 'text/html; charset=utf-8']],
  ['/mock.js', ['mock.js', 'text/javascript; charset=utf-8']],
  ['/assets/mdi.js', ['node_modules/@mdi/js/mdi.js', 'text/javascript; charset=utf-8']],
  ['/assets/roboto.woff2', ['node_modules/@fontsource-variable/roboto/files/roboto-latin-wght-normal.woff2', 'font/woff2']],
  ['/assets/camera-poster.png', ['camera-poster.png', 'image/png']],
  ['/chatassistant_card/chatassistant-card.js', [
    '../../custom_components/chatassistant/cards/chatassistant-card.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/xplora-chat.js', [
    '../../custom_components/chatassistant/cards/xplora-chat.js', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/babyphone/scenes.mjs', [
    '../../custom_components/chatassistant/cards/babyphone/scenes.mjs', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/babyphone/songs.mjs', [
    '../../custom_components/chatassistant/cards/babyphone/songs.mjs', 'text/javascript; charset=utf-8',
  ]],
  ['/chatassistant_card/icon.svg', ['../../custom_components/chatassistant/cards/icon.svg', 'image/svg+xml']],
]);

const viewports = {
  desktop: { width: 1200, height: 900, deviceScaleFactor: 1 },
  mobile: { width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true },
};

// Everyday names instead of the ones the UI tests rely on.
const demoNames = {
  de: { 'Demo-Werkstatt': 'Küche', 'Demo-Atelier': 'Wohnzimmer' },
  en: { 'Demo-Werkstatt': 'Kitchen', 'Demo-Atelier': 'Living room', "'Haustür'": "'Front door'", "'Hof'": "'Yard'" },
};

const cardSelector = 'home-assistant chatassistant-card';
const inCard = (selector) => `${cardSelector} >>> ${selector}`;
const outDir = join(import.meta.dirname, '..', '..', 'images');

const server = createServer(async (request, response) => {
  const pathname = new URL(request.url, 'http://localhost').pathname;
  const entry = files.get(pathname);
  if (!entry) {
    response.writeHead(404).end();
    return;
  }
  const [rel, contentType] = entry;
  let data = await readFile(join(import.meta.dirname, rel));
  if (rel.endsWith('chatassistant-card.js')) {
    // Pictures document the release, so leave out the pre-release suffix.
    data = data.toString().replace(/(\d+\.\d+\.\d+)-(?:rc|beta)\.\d+/g, '$1');
  } else if (rel === 'mock.js') {
    const lang = new URL(request.headers.referer || origin).searchParams.has('en') ? 'en' : 'de';
    data = Object.entries(demoNames[lang]).reduce((js, [from, to]) => js.replaceAll(from, to), data.toString());
  }
  response.writeHead(200, {
    'Content-Type': contentType,
    'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:",
  }).end(data);
});

await mkdir(outDir, { recursive: true });
server.listen(0, '127.0.0.1');
await once(server, 'listening');
const origin = `http://127.0.0.1:${server.address().port}`;
const args = ['--force-color-profile=srgb', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'];
if (process.env.CA_UI_NO_SANDBOX === '1') args.push('--no-sandbox');
const browser = await puppeteer.launch({ headless: 'shell', args, executablePath: process.env.CA_CHROME || undefined });

async function openDemo(page, viewport, lang = 'de', query = '') {
  page.setDefaultTimeout(5000);
  await page.setViewport(viewport);
  await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
  await page.setRequestInterception(true);
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.origin === origin || url.protocol === 'data:' || url.protocol === 'blob:') {
      return request.continue();
    }
    return request.abort();
  });
  await page.goto(`${origin}/?theme=light${lang === 'en' ? '&en' : ''}${query}`);
  await page.waitForFunction(() => window.uiMock?.connected);
  await page.waitForSelector(inCard('.ca-row:has([data-row-more="ui_demo_workshop"])'), { visible: true });
}

// Replaces Chromium's green test pattern with a calm drawn camera picture.
async function useDemoCamera(page) {
  await page.evaluate(() => {
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      const stream = new AudioContext().createMediaStreamDestination().stream;
      if (!constraints?.video) return stream;
      const canvas = Object.assign(document.createElement('canvas'), { width: 960, height: 720 });
      const ctx = canvas.getContext('2d');
      const draw = () => {
        const g = ctx.createLinearGradient(0, 0, 960, 720);
        g.addColorStop(0, '#64748b');
        g.addColorStop(1, '#1e293b');
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, 960, 720);
        ctx.fillStyle = '#cbd5e1';
        ctx.beginPath();
        ctx.arc(480, 300, 110, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.ellipse(480, 690, 230, 230, 0, 0, Math.PI * 2);
        ctx.fill();
      };
      draw();
      setInterval(draw, 200);
      stream.addTrack(canvas.captureStream(5).getVideoTracks()[0]);
      return stream;
    };
  });
}

// Lets the mocked player report a running live picture.
async function playDemoStream(page, host, query) {
  await page.waitForFunction((h, q) => document.querySelector(h)?.shadowRoot?.querySelector(q)?.video,
    {}, host, query);
  await page.evaluate((h, q) => {
    const { video } = document.querySelector(h).shadowRoot.querySelector(q);
    video.style.objectFit = 'cover';
    video.mock.playing();
  }, host, query);
}

async function assertFitsViewport(page, label) {
  const fit = await page.evaluate((host) => {
    const el = document.querySelector(host);
    const rect = el.getBoundingClientRect();
    return {
      docOverflow: document.documentElement.scrollWidth > window.innerWidth,
      leftOk: rect.left >= -1,
      rightOk: rect.right <= window.innerWidth + 1,
      width: rect.width,
      innerWidth: window.innerWidth,
    };
  }, cardSelector);
  assert.equal(fit.docOverflow, false, `${label}: horizontal overflow detected`);
  assert.ok(fit.leftOk && fit.rightOk, `${label}: card clipped (${fit.width} > ${fit.innerWidth})`);
}

async function saveShot(page, name, viewportName) {
  if (viewportName === 'mobile') await assertFitsViewport(page, name);
  // Drop the empty page below the card or the open dialog.
  const { width, height: full } = page.viewport();
  const bottom = await page.evaluate((host) => {
    const boxes = [document.querySelector(host)];
    const visit = (root) => root.querySelectorAll('*').forEach((el) => {
      if (el.matches('dialog[open], .doorbell-panel')) boxes.push(el);
      if (el.shadowRoot) visit(el.shadowRoot);
    });
    visit(document);
    return Math.max(...boxes.map((el) => el.getBoundingClientRect().bottom));
  }, cardSelector);
  const height = Math.min(full, Math.ceil(bottom) + 24);
  await page.setViewport({ ...page.viewport(), height });
  const png = await capture(page);
  const target = join(outDir, `${name}.png`);
  await writeFile(target, png);
  console.log('Saved', target);
}


// Starts a connected demo video call (loopback peer) with a fake shared desktop,
// following the screen-share setup in ui.test.mjs.
async function startDemoVideoCall(page, { partnerShares = false } = {}) {
  await page.$eval(cardSelector, async (el, partnerShares) => {
    const engine = el._rt.engine;
    const rtc = engine._webrtc;
    rtc.setIceServers([]);
    const audio = new AudioContext();
    function canvasTrack(paint, width = 640, height = 360) {
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d');
      const draw = () => paint(ctx, width, height);
      draw();
      setInterval(draw, 200);
      return canvas.captureStream(5).getVideoTracks()[0];
    }
    const camera = (ctx, w, h) => {
      const g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, '#475569');
      g.addColorStop(1, '#1e293b');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#94a3b8';
      ctx.beginPath();
      ctx.arc(w / 2, h * 0.42, h * 0.16, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.ellipse(w / 2, h * 0.95, h * 0.32, h * 0.3, 0, 0, Math.PI * 2);
      ctx.fill();
    };
    const desktop = (ctx, w, h) => {
      ctx.fillStyle = '#2b3a55';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#1f2937';
      ctx.fillRect(0, h - 40, w, 40);
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(140, 70, w - 280, h - 170);
      ctx.fillStyle = '#e2e8f0';
      ctx.fillRect(140, 70, w - 280, 40);
      ['#ef4444', '#f59e0b', '#22c55e'].forEach((c, i) => {
        ctx.fillStyle = c;
        ctx.beginPath();
        ctx.arc(165 + i * 24, 90, 7, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.fillStyle = '#334155';
      ctx.font = 'bold 30px sans-serif';
      ctx.fillText(document.documentElement.lang === 'en' || location.search.includes('en')
        ? 'Energy – weekly overview' : 'Energie – Wochenübersicht', 190, 170);
      [220, 310, 180, 360, 280, 400, 240].forEach((bar, i) => {
        ctx.fillStyle = '#3b82f6';
        ctx.fillRect(220 + i * 120, h - 130 - bar, 70, bar);
      });
    };
    navigator.mediaDevices.getUserMedia = async ({ audio: sound, video }) => new MediaStream([
      ...(sound ? audio.createMediaStreamDestination().stream.getAudioTracks() : []),
      ...(video ? [canvasTrack(camera)] : []),
    ]);
    navigator.mediaDevices.getDisplayMedia = async () => new MediaStream([canvasTrack(desktop, 1280, 720)]);
    const remote = { pc: null };
    const candidates = [];
    rtc._onIceCandidate = (_id, candidate) => {
      if (remote.pc?.remoteDescription) remote.pc.addIceCandidate(candidate);
      else candidates.push(candidate);
    };
    engine._signaling.sendOffer = async (peerId, callMode, offer) => {
      const pc = new RTCPeerConnection({ iceServers: [] });
      remote.pc = pc;
      pc.onicecandidate = ({ candidate }) => {
        if (candidate) rtc.addIceCandidate('p2p_default', candidate.toJSON());
      };
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: !partnerShares });
      if (partnerShares) stream.addTrack(canvasTrack(desktop, 1280, 720));
      for (const track of stream.getTracks()) pc.addTrack(track, stream);
      await pc.setRemoteDescription(offer);
      for (const candidate of candidates.splice(0)) await pc.addIceCandidate(candidate);
      await pc.setLocalDescription(await pc.createAnswer());
      engine._onSignalingEvent({
        event_type: 'call_answered', callee_id: peerId, accepted_mode: callMode,
        sdp: pc.localDescription.toJSON(),
      });
    };
    window.docCall = { rtc };
    await el._startCall('ui_demo_workshop', (location.search.includes('en') ? 'Kitchen' : 'Küche'), 'video');
  }, partnerShares);
  await page.waitForSelector(inCard('#btnHangup'), { visible: true });
  await page.waitForFunction(() => [...window.docCall.rtc._peers.values()]
    .every(({ pc }) => pc.connectionState === 'connected'));
}

// CA_DOC_ONLY renders one group: start, chat, call, incoming, doorbell, camera,
// babyphone, babyphone-sender, babyphone-music, babyphone-remote, babyphone-screensaver, reachability or screen-share.
const only = process.env.CA_DOC_ONLY;
const wants = (group) => !only || only === group;
const inDock = (selector) => `chatassistant-dock >>> ${selector}`;

// The baby monitor dialog lives in its own host next to the card.
const inDialog = (selector) => `>>> .ca-baby ${selector}`;

// Opens the start dialog with answers for the baby monitor and a small media library.
async function openBabyphone(page, lang) {
  await page.evaluate((host, english) => {
    const hass = document.querySelector(host)._hass;
    const { callWS } = hass;
    const folder = {
      title: english ? 'Bedtime songs' : 'Einschlaflieder', can_expand: true, can_play: false,
      media_class: 'directory', media_content_id: 'media-source://media_source/local/sleep', media_content_type: '',
    };
    const tracks = (english ? ['Good night', 'Little star'] : ['Gute Nacht', 'Kleiner Stern']).map((title, i) => ({
      title, can_expand: false, can_play: true, media_class: 'music',
      media_content_id: `${folder.media_content_id}/${i}.mp3`, media_content_type: 'audio/mpeg',
    }));
    hass.callWS = async (message) => {
      if (message.type === 'chatassistant/babyphone') return message.action === 'list' ? {} : true;
      if (message.type === 'media_source/browse_media') {
        return message.media_content_id ? { ...folder, children: tracks } : { title: 'Media', children: [folder] };
      }
      return callWS(message);
    };
  }, cardSelector, lang === 'en');
  await page.click(inCard('#btnBabyphone'));
  await page.waitForSelector(inDialog('form'), { visible: true });
}

const scenes = {
  start: { name: 'doc_start' },
  chat: {
    name: 'doc_direct_chat',
    async show(page, lang) {
      const more = inCard('[data-row-more="ui_demo_workshop"]');
      if (await page.$eval(more, (el) => el.getClientRects().length > 0)) await page.click(more);
      const chat = inCard('[data-chat="ui_demo_workshop"]');
      await page.waitForSelector(chat, { visible: true });
      await page.click(chat);
      await page.waitForSelector(inCard('#chatInput'), { visible: true });
      const text = lang === 'en' ? 'Hi! Dinner is almost ready.' : 'Hallo! Das Essen ist gleich fertig.';
      await page.evaluate((message) => window.uiMock.receiveChat(message, 'doc-demo-1'), text);
      await page.waitForFunction((host, message) => document.querySelector(host)?.shadowRoot
        ?.querySelector('#chatList')?.textContent.includes(message), {}, cardSelector, text);
    },
  },
  call: {
    name: 'doc_call',
    async show(page) {
      await useDemoCamera(page);
      await page.waitForSelector(inCard('#btnJoinHauskonferenz'), { visible: true });
      await page.click(inCard('#btnJoinHauskonferenz'));
      await page.waitForSelector(inCard('#btnHangup'), { visible: true });
      await new Promise((resolve) => setTimeout(resolve, 600));
    },
  },
  incoming: {
    name: 'doc_incoming_call',
    async show(page) {
      await page.evaluate(() => window.uiMock.ring());
      await page.waitForSelector(inCard('#btnAcceptVideo'), { visible: true });
    },
  },
  doorbell: {
    name: 'doc_doorbell_popup',
    query: '&doorbell',
    desktopHeight: 1100, // the whole pop-up including its close button
    async show(page) {
      await page.evaluate(() => window.uiMock.ringDoorbell());
      await page.waitForSelector(inDock('#dockDoorbell .doorbell-panel'), { visible: true });
      await page.waitForFunction(() => document.querySelector('chatassistant-dock').shadowRoot
        .querySelector('.doorbell-poster')?.naturalWidth > 0);
      await playDemoStream(page, 'chatassistant-dock', '.doorbell-player webrtc-camera');
    },
  },
  camera: {
    name: 'doc_camera',
    query: '&cameras',
    async show(page) {
      await page.click(inCard('[id="cam:demo_front"]'));
      await page.waitForFunction((host) => document.querySelector(host).shadowRoot
        .querySelector('.doorbell-poster')?.naturalWidth > 0, {}, cardSelector);
      await playDemoStream(page, cardSelector, 'webrtc-camera');
      await page.waitForSelector(inCard('#cameraHistoryTitle'));
      await page.click(inCard('#cameraHistoryTitle'));
    },
  },
  babyphone: {
    name: 'doc_babyphone',
    mobileOnly: true,
    show: openBabyphone,
  },
  'babyphone-sender': {
    name: 'doc_babyphone_sender',
    mobileOnly: true,
    async show(page, lang) {
      await useDemoCamera(page);
      await openBabyphone(page, lang);
      await page.click(inDialog('form [type="submit"]'));
      await page.waitForSelector(inDialog('[data-saver]:not([disabled])'), { visible: true });
      await page.evaluate((host) => {
        const card = document.querySelector(host);
        const babyphone = window.__caRuntime.engine._babyphone ?? card._babyphone;
        const { session } = babyphone;
        void babyphone.event({ action: 'learning', token: session.token });
        void babyphone.event({
          action: 'viewers', token: session.token,
          viewers: [{ station: 'ui_demo_workshop', sleeping: true }],
        });
        // The demo page has no classifier. Show the state of a normal installation.
        clearInterval(session.timer);
        session.cry.status('yamnet');
        session.meter(0.02);
      }, cardSelector);
      await new Promise((resolve) => setTimeout(resolve, 1500));
    },
  },
  'babyphone-music': {
    name: 'doc_babyphone_music',
    mobileOnly: true,
    async show(page, lang) {
      await openBabyphone(page, lang);
      await page.click(inDialog('.fine > summary'));
      await page.click(inDialog('.night-options:has([name="source"]) > summary'));
      await page.select(inDialog('[name="source"]'), 'library');
      await page.click(inDialog('[data-browse]'));
      await page.waitForSelector(inDialog('[data-media-list] button'));
      // Open the folder, then choose it as a whole.
      await page.click(inDialog('[data-media-list] button'));
      await page.waitForSelector(inDialog('[data-media-list] button:nth-of-type(3)'));
      await page.click(inDialog('[data-media-list] button:nth-of-type(2)'));
      await page.select(inDialog('[name="music"]'), 'saver');
      for (const name of ['shuffle', 'repeat', 'duck']) {
        const toggle = inDialog(`[name="${name}"]`);
        if (!await page.$eval(toggle, (el) => el.checked)) await page.click(toggle);
      }
      await page.$eval(inDialog('.night-options:has([name="source"]) > summary'), (el) => {
        el.scrollIntoView({ block: 'start' });
        el.getRootNode().activeElement?.blur();
      });
    },
  },
  'babyphone-remote': {
    name: 'doc_babyphone_remote',
    mobileOnly: true,
    async show(page, lang) {
      await openBabyphone(page, lang);
      await page.click(inDialog('[data-close]'));
      await page.evaluate((host) => {
        const card = document.querySelector(host);
        const babyphone = window.__caRuntime.engine._babyphone ?? card._babyphone;
        void babyphone.watch('ui_demo_workshop', 'demo');
        const { session } = babyphone;
        clearTimeout(session.warningTimer);
        babyphone.viewerStatus = () => {};
        session.connected = true;
        session.status.textContent = card._hass.language === 'en' ? 'Connected' : 'Verbunden';
        session.remote.show({
          playing: true, sound: 'moon', title: '', volume: 24, volume_min: 5, volume_max: 40,
          remaining: 1360, error: '', minutes: 30, skip: true, scene: 'sheep',
          sources: ['box', 'pink', 'ocean', 'rain', 'heart', 'wind', 'brook', 'fire', 'crickets', 'purr', 'train',
            'songs', 'brahms', 'stars', 'kindlein', 'moon', 'flowers', 'prince', 'twinkle', 'tired', 'jacques', 'lune', 'land', 'schubert', 'library'],
        });
      }, cardSelector);
      await page.click(inDialog('[data-more]'));
    },
  },
  'babyphone-screensaver': {
    name: 'doc_babyphone_screensaver',
    mobileOnly: true,
    async show(page, lang) {
      await useDemoCamera(page);
      await openBabyphone(page, lang);
      await page.$eval(inDialog('[name="scene"]'), (el) => { el.value = 'dragon'; });
      await page.click(inDialog('form [type="submit"]'));
      await page.waitForSelector(inDialog('[data-saver]:not([disabled])'), { visible: true });
      await page.click(inDialog('[data-saver]'));
      await page.waitForSelector(inDialog('[data-scene]:not([hidden])'));
      await page.click(inDialog('[data-sky]'));
      await page.waitForSelector(inDialog('[data-controls]'), { visible: true });
    },
  },
};

try {
  for (const [group, scene] of Object.entries(scenes).filter(([key]) => wants(key))) {
    for (const lang of ['de', 'en']) {
      for (const [vpName, vp] of Object.entries(viewports)) {
        if (scene.mobileOnly && vpName !== 'mobile') continue;
        const context = await browser.createBrowserContext();
        const page = await context.newPage();
        const height = vpName === 'desktop' && scene.desktopHeight || vp.height;
        await openDemo(page, { ...vp, height }, lang, scene.query);
        await scene.show?.(page, lang);
        await saveShot(page, `${lang === 'en' ? 'en/' : ''}${scene.name}_${vpName}`, vpName);
        await context.close();
      }
    }
  }

  // Device reachability, including the summary after closing the dialog.
  for (const lang of wants('reachability') ? ['de', 'en'] : []) {
    const sub = lang === 'en' ? 'en/' : '';
    const context = await browser.createBrowserContext();
    const page = await context.newPage();
    await openDemo(page, viewports.mobile, lang);
    await page.click(inCard('#tabSettings'));
    await page.click(inCard('#setTab-calls'));
    await page.click(inCard('#btnOpenGlobalRing'));
    await page.click(inCard('[data-global-ring="enabled"]'));
    await page.locator(inCard('[data-global-ring="doorbell"]')).click();
    await saveShot(page, `${sub}doc_reachability_mobile`, 'mobile');
    await page.locator(inCard('#btnCloseGlobalRing')).click();
    await saveShot(page, `${sub}doc_calls_settings_mobile`, 'mobile');
    await context.close();
  }

  // 4. Screen sharing (desktop browser only), German and English:
  //    own view while sharing, and what the other side sees.
  for (const lang of wants('screen-share') ? ['de', 'en'] : []) {
    const sub = lang === 'en' ? 'en/' : '';
    {
      const page = await browser.newPage();
      await openDemo(page, viewports.desktop, lang);
      await startDemoVideoCall(page);
      await page.click(inCard('#btnScreenShare'));
      await page.waitForFunction(
        (host) => /beenden|stop/i.test(document.querySelector(host)?.shadowRoot
          ?.getElementById('btnScreenShare')?.getAttribute('aria-label') || ''),
        {},
        cardSelector,
      );
      await new Promise((resolve) => setTimeout(resolve, 600));
      await saveShot(page, `${sub}doc_screen_share_desktop`, 'desktop');
      await page.close();
    }
    {
      const page = await browser.newPage();
      await openDemo(page, viewports.desktop, lang);
      await startDemoVideoCall(page, { partnerShares: true });
      await new Promise((resolve) => setTimeout(resolve, 800));
      await saveShot(page, `${sub}doc_screen_share_view_desktop`, 'desktop');
      await page.close();
    }
  }
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
