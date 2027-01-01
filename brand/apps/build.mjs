// Draws the pictures of the Home Assistant apps in addon/ from one shared look.
//
//   cd tests/ui && npm ci && cd ../.. && node brand/apps/build.mjs
//
// Writes brand/apps/<app>-icon.svg and <app>-logo.svg (the sources to look at or reuse)
// and addon/<app>/icon.png (128x128) and logo.png (250x100).
// Tile, colours and the green light come from brand/icon.svg. The signs are our own
// drawings: no logo, shape or brand colour of WhatsApp or Signal.
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const here = new URL('.', import.meta.url);
const repo = new URL('../../', here);
const require = createRequire(new URL('tests/ui/package.json', repo));
const puppeteer = require('puppeteer');

const LINE = 'fill="none" stroke="url(#accent)" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"';
const FINE = 'fill="none" stroke="#e0f2fe" stroke-width="24" stroke-linecap="round" stroke-linejoin="round"';

const APPS = {
  // Sleeping face with two sound waves.
  babyphone: {
    name: 'Babyphone',
    sign: `
    <path d="M 146 252 a 32 32 0 0 0 0 64 M 342 252 a 32 32 0 0 1 0 64" ${LINE}/>
    <circle cx="244" cy="284" r="104" ${LINE}/>
    <path d="M 244 180 c 34 4 34 48 4 46" ${LINE}/>
    <path d="M 190 280 q 16 16 32 0 M 266 280 q 16 16 32 0 M 218 326 q 26 22 52 0" ${FINE} style="stroke-width:18"/>
    <path d="M 346 170 a 62 62 0 0 1 40 44 M 358 116 a 116 116 0 0 1 82 88" ${FINE}/>`,
  },
  // Sealed letter with a keyhole: private messages.
  signal: {
    name: 'Signal',
    sign: `
    <rect x="96" y="140" width="320" height="244" rx="44" ${LINE}/>
    <path d="M 112 168 L 230 238 Q 256 252 282 238 L 400 168" ${LINE}/>
    <circle cx="256" cy="300" r="22" fill="#e0f2fe"/>
    <path d="M 256 304 V 336" ${FINE} style="stroke-width:20"/>`,
  },
  // Receiver with two sound waves.
  telefon: {
    name: 'Telefon',
    sign: `
    <path d="M 152 134 L 188 128 Q 204 126 210 142 L 226 184 Q 232 200 219 211 L 196 230 Q 226 290 284 318 L 303 295 Q 314 282 330 288 L 372 304 Q 388 310 386 326 L 380 362 Q 376 384 354 384 Q 130 372 130 158 Q 130 138 152 134 Z" ${LINE}/>
    <path d="M 292 184 a 62 62 0 0 1 40 44 M 304 126 a 116 116 0 0 1 82 88" ${FINE}/>`,
  },
  // Phone with messages going out and coming in: the link to the account on the phone.
  waha: {
    name: 'WhatsApp',
    sign: `
    <path d="M 296 170 V 140 Q 296 104 260 104 H 172 Q 136 104 136 140 V 372 Q 136 408 172 408 H 260 Q 296 408 296 372 V 354" ${LINE}/>
    <path d="M 198 154 H 234 M 206 362 H 226" ${FINE} style="stroke-width:20"/>
    <path d="M 236 224 H 420 M 382 186 L 420 224 L 382 262" ${FINE}/>
    <path d="M 420 304 H 208 M 246 266 L 208 304 L 246 342" ${FINE}/>`,
  },
};

const DEFS = `
  <defs>
    <linearGradient id="tile" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0f172a"/><stop offset=".5" stop-color="#1e1b4b"/><stop offset="1" stop-color="#090d16"/>
    </linearGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#38bdf8"/><stop offset=".5" stop-color="#818cf8" stop-opacity=".75"/><stop offset="1" stop-color="#10b981"/>
    </linearGradient>
    <linearGradient id="accent" gradientUnits="userSpaceOnUse" x1="110" y1="110" x2="402" y2="402">
      <stop offset="0" stop-color="#38bdf8"/><stop offset=".5" stop-color="#818cf8"/><stop offset="1" stop-color="#c084fc"/>
    </linearGradient>
    <linearGradient id="light" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#34d399"/><stop offset="1" stop-color="#059669"/>
    </linearGradient>
    <linearGradient id="word" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#c084fc"/>
    </linearGradient>
  </defs>`;

const tile = (sign) => `
    <rect x="14" y="14" width="484" height="484" rx="112" fill="url(#tile)" stroke="url(#rim)" stroke-width="12"/>
    <circle cx="86" cy="86" r="17" fill="url(#light)"/><circle cx="86" cy="86" r="7" fill="#fff"/>${sign}`;

const icon = ({ sign }) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">${DEFS}
  <g>${tile(sign)}
  </g>
</svg>
`;

const logo = ({ name, sign }) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 100">${DEFS}
  <rect x="1.5" y="9.5" width="247" height="81" rx="22" fill="#0f172a" stroke="url(#rim)" stroke-width="2"/>
  <g transform="translate(10 18) scale(.125)">${tile(sign)}
  </g>
  <text x="84" y="50" font-family="Roboto Variable, Roboto, sans-serif" font-weight="700" font-size="25" fill="#f8fafc">${name}</text>
  <text x="85" y="70" font-family="Roboto Variable, Roboto, sans-serif" font-weight="700" font-size="13" letter-spacing=".4" fill="url(#word)">ChatAssistant</text>
</svg>
`;

const font = readFileSync(require.resolve('@fontsource-variable/roboto/files/roboto-latin-wght-normal.woff2')).toString('base64');
const browser = await puppeteer.launch({ headless: 'shell', args: process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : [] });
try {
  const page = await browser.newPage();
  for (const [app, data] of Object.entries(APPS)) {
    for (const [kind, svg, width, height] of [['icon', icon(data), 128, 128], ['logo', logo(data), 250, 100]]) {
      writeFileSync(new URL(`${app}-${kind}.svg`, here), svg);
      await page.setViewport({ width, height });
      await page.setContent(`<style>@font-face{font-family:"Roboto Variable";font-weight:100 900;src:url(data:font/woff2;base64,${font})}
        body{margin:0}svg{display:block;width:${width}px;height:${height}px}</style>${svg}`);
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: fileURLToPath(new URL(`addon/${app}/${kind}.png`, repo)), omitBackground: true });
    }
  }
} finally {
  await browser.close();
}
