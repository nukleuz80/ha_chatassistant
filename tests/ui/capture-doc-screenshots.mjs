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
  ['/chatassistant_card/icon.svg', ['../../custom_components/chatassistant/cards/icon.svg', 'image/svg+xml']],
]);

const viewports = {
  desktop: { width: 1200, height: 900, deviceScaleFactor: 1 },
  mobile: { width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true },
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
  const data = await readFile(join(import.meta.dirname, rel));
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

async function openDemo(page, viewport, lang = 'de') {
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
  await page.goto(`${origin}/?theme=light${lang === 'en' ? '&en' : ''}`);
  await page.waitForFunction(() => window.uiMock?.connected);
  await page.waitForSelector(inCard('.ca-row:has([data-row-more="ui_demo_workshop"])'), { visible: true });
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
    await el._startCall('ui_demo_workshop', 'Demo-Werkstatt', 'video');
  }, partnerShares);
  await page.waitForSelector(inCard('#btnHangup'), { visible: true });
  await page.waitForFunction(() => [...window.docCall.rtc._peers.values()]
    .every(({ pc }) => pc.connectionState === 'connected'));
}

// CA_DOC_ONLY=screen-share renders only the screen-sharing shots.
const only = process.env.CA_DOC_ONLY;

try {
  for (const [vpName, vp] of Object.entries(only ? {} : viewports)) {
    // 1. Start view
    {
      const page = await browser.newPage();
      await openDemo(page, vp);
      await saveShot(page, `doc_start_${vpName}`, vpName);
      await page.close();
    }

    // 2. Direct chat view with fictional message
    {
      const page = await browser.newPage();
      await openDemo(page, vp);
      const moreVisible = await page.$eval(
        inCard('[data-row-more="ui_demo_workshop"]'),
        (el) => el.getClientRects().length > 0,
      );
      if (moreVisible) await page.click(inCard('[data-row-more="ui_demo_workshop"]'));
      await page.waitForSelector(inCard('[data-chat="ui_demo_workshop"]'), { visible: true });
      await page.click(inCard('[data-chat="ui_demo_workshop"]'));
      await page.waitForSelector(inCard('#chatInput'), { visible: true });
      await page.evaluate(() => window.uiMock.receiveChat('Hallo! Das Essen ist gleich fertig.', 'doc-demo-1'));
      await page.waitForFunction(
        (host) => document.querySelector(host)?.shadowRoot?.querySelector('#chatList')?.textContent.includes('Essen'),
        {},
        cardSelector,
      );
      await saveShot(page, `doc_direct_chat_${vpName}`, vpName);
      await page.close();
    }

    // 3. Active call / house conference view
    {
      const page = await browser.newPage();
      await openDemo(page, vp);
      await page.waitForSelector(inCard('#btnJoinHauskonferenz'), { visible: true });
      await page.click(inCard('#btnJoinHauskonferenz'));
      await page.waitForSelector(inCard('#btnHangup'), { visible: true });
      await saveShot(page, `doc_call_${vpName}`, vpName);
      await page.close();
    }
  }

  // Device reachability, including the summary after closing the dialog.
  for (const lang of (!only || only === 'reachability') ? ['de', 'en'] : []) {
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
  for (const lang of (!only || only === 'screen-share') ? ['de', 'en'] : []) {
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
