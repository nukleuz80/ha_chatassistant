import { caEnTexts } from './i18n-en.js';

// Translations (v2.61.9): the German text is the key; every other language
// gets English. The table is caEnTexts() at the end of the file.
let caLangCode = (() => {
  try {
    const chosen = JSON.parse(localStorage.getItem('selectedLanguage') || 'null');
    if (chosen) return String(chosen);
  } catch (_e) { /* no storage */ }
  return (typeof navigator !== 'undefined' && navigator.language) || 'de';
})();
let caEnTable = null;

// Tables of texts built while the file loads (v2.61.17). Home Assistant tells
// the card its language only later, so they hold the German text marked with
// caK() and are translated again whenever the language changes.
const caTextKeys = new Set();
const caTables = [];
const caTableOriginals = new WeakMap();
export function caK(text) {
  caTextKeys.add(text);
  return text;
}
function caLocalizeIn(obj) {
  let orig = caTableOriginals.get(obj);
  if (!orig) {
    orig = {};
    for (const [k, v] of Object.entries(obj)) if (typeof v === 'string' && caTextKeys.has(v)) orig[k] = v;
    caTableOriginals.set(obj, orig);
  }
  for (const [k, v] of Object.entries(orig)) obj[k] = caT(v);
  for (const v of Object.values(obj)) if (v && typeof v === 'object') caLocalizeIn(v);
}
export function caTable(obj) {
  caTables.push(obj);
  caLocalizeIn(obj);
  return obj;
}

export function caSetLang(hass) {
  const lang = hass && ((hass.locale && hass.locale.language) || hass.language);
  if (!lang || String(lang) === caLangCode) return;
  caLangCode = String(lang);
  caTables.forEach(caLocalizeIn);
}

export function caIsGerman() {
  return caLangCode.toLowerCase().startsWith('de');
}

export function caLocale() {
  return caIsGerman() ? 'de-DE' : caLangCode;
}

export function caT(text, ...args) {
  let out = text;
  if (!caIsGerman()) {
    if (!caEnTable) caEnTable = caEnTexts();
    out = caEnTable[text] || text;
  }
  if (args.length) out = out.replace(/\{(\d+)\}/g, (m, i) => (args[i] === undefined ? m : String(args[i])));
  return out;
}

// Building an Intl.DateTimeFormat is slow; the card formats hundreds of
// dates per render, so formatters are kept per locale and options (D9).
const caFmtCache = new Map();
export function caFmt(options) {
  const key = `${caLocale()}|${JSON.stringify(options)}`;
  let fmt = caFmtCache.get(key);
  if (!fmt) {
    fmt = new Intl.DateTimeFormat(caLocale(), options);
    caFmtCache.set(key, fmt);
  }
  return fmt;
}

