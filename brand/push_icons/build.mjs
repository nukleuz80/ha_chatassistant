// Generates small square PNG icons for messenger push notifications (data.icon_url).
//
//   cd tests/ui && npm ci && cd ../.. && node brand/push_icons/build.mjs
//
// Each symbol is our own original geometric drawing in the messenger's colour;
// no third-party logos or imitations are used.
import { existsSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const here = new URL('.', import.meta.url);
const repo = new URL('../../', here);
const outDir = new URL('custom_components/chatassistant/push_icons/', repo);
mkdirSync(outDir, { recursive: true });

const require = createRequire(new URL('tests/ui/package.json', repo));
const puppeteer = require('puppeteer');

const STROKE = 'fill="none" stroke="#ffffff" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"';

const ICONS = {
  // Paper glider / folded dart in sky blue.
  telegram: {
    bg: '#229ED9',
    sign: `
      <path d="M 28 66 L 98 34 L 78 96 L 56 76 L 28 66 Z" ${STROKE}/>
      <path d="M 56 76 L 98 34" ${STROKE}/>`,
  },
  // Two-way chat arrows inside a rounded speech frame in emerald green.
  whatsapp: {
    bg: '#25D366',
    sign: `
      <rect x="26" y="30" width="76" height="62" rx="16" ${STROKE}/>
      <path d="M 44 52 H 84 M 72 42 L 84 52 L 72 62" ${STROKE}/>
      <path d="M 84 70 H 44 M 56 60 L 44 70 L 56 80" ${STROKE}/>`,
  },
  // Sealed envelope with keyhole in cobalt blue.
  signal: {
    bg: '#3A76F0',
    sign: `
      <rect x="24" y="32" width="80" height="64" rx="12" ${STROKE}/>
      <path d="M 28 40 L 64 64 L 100 40" ${STROKE}/>
      <circle cx="64" cy="76" r="5" fill="#ffffff"/>`,
  },
  // Connected 2x2 room nodes in teal.
  matrix: {
    bg: '#0DBD8B',
    sign: `
      <path d="M 42 42 H 86 V 86 H 42 Z" ${STROKE}/>
      <circle cx="42" cy="42" r="10" fill="#ffffff"/>
      <circle cx="86" cy="42" r="10" fill="#ffffff"/>
      <circle cx="42" cy="86" r="10" fill="#ffffff"/>
      <circle cx="86" cy="86" r="10" fill="#ffffff"/>`,
  },
  // Headset arc with earcups and mic boom in indigo.
  discord: {
    bg: '#5865F2',
    sign: `
      <path d="M 32 68 V 58 A 32 32 0 0 1 96 58 V 68" ${STROKE}/>
      <rect x="26" y="62" width="16" height="26" rx="8" fill="#ffffff"/>
      <rect x="86" y="62" width="16" height="26" rx="8" fill="#ffffff"/>
      <path d="M 86 86 Q 74 96 60 94" ${STROKE}/>`,
  },
  // Twin overlapping chat cards in royal blue.
  facebook: {
    bg: '#1877F2',
    sign: `
      <rect x="24" y="28" width="56" height="44" rx="12" ${STROKE}/>
      <rect x="48" y="54" width="56" height="44" rx="12" fill="${'#1877F2'}" stroke="#ffffff" stroke-width="10"/>
      <path d="M 62 76 H 90" ${STROKE}/>`,
  },
  // Gamepad cross & action dots in deep blue.
  playstation: {
    bg: '#003791',
    sign: `
      <rect x="22" y="38" width="84" height="52" rx="18" ${STROKE}/>
      <path d="M 44 54 V 74 M 34 64 H 54" ${STROKE}/>
      <circle cx="82" cy="57" r="5" fill="#ffffff"/>
      <circle cx="82" cy="71" r="5" fill="#ffffff"/>`,
  },
};

const renderSvg = ({ bg, sign }) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <rect x="0" y="0" width="128" height="128" rx="28" fill="${bg}"/>
  ${sign}
</svg>`;

const chromeFallback = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const launchOpts = {
  headless: 'shell',
  args: process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [],
};
if (process.env.PUPPETEER_EXECUTABLE_PATH) {
  launchOpts.executablePath = process.env.PUPPETEER_EXECUTABLE_PATH;
} else if (process.platform === 'win32' && existsSync(chromeFallback)) {
  launchOpts.executablePath = chromeFallback;
}

const browser = await puppeteer.launch(launchOpts);
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 128, height: 128 });
  for (const [key, data] of Object.entries(ICONS)) {
    const svg = renderSvg(data);
    await page.setContent(`<style>body{margin:0}svg{display:block;width:128px;height:128px}</style>${svg}`);
    await page.screenshot({
      path: fileURLToPath(new URL(`${key}.png`, outDir)),
      omitBackground: true,
    });
  }
} finally {
  await browser.close();
}
