// Text tables built at load follow the language Home Assistant reports later (v2.61.17).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);

// The module reads the browser language once, when it is loaded
async function loadHelpers(browserLang) {
  const before = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  Object.defineProperty(globalThis, 'navigator', { value: { language: browserLang }, configurable: true });
  try {
    const url = pathToFileURL(path.join(__dirname, '..', 'frontend', 'src', 'core', 'i18n.js'));
    return await import(`${url}?lang=${browserLang}`);
  } finally {
    if (before) Object.defineProperty(globalThis, 'navigator', before);
    else delete globalThis.navigator;
  }
}

test('a table follows the language Home Assistant sets later', async () => {
  const h = await loadHelpers('de-DE');
  const periods = h.caTable([{ id: 'week', label: h.caK('Woche') }]);
  const rings = h.caTable({ classic: { name: h.caK('Klassisch'), play() {} } });
  assert.equal(periods[0].label, 'Woche');
  h.caSetLang({ locale: { language: 'en' } });
  assert.equal(periods[0].label, 'Week');
  assert.equal(rings.classic.name, 'Classic');
  assert.equal(periods[0].id, 'week');
  h.caSetLang({ locale: { language: 'de' } });
  assert.equal(periods[0].label, 'Woche');
});

test('an English browser with German Home Assistant shows German', async () => {
  const h = await loadHelpers('en-US');
  const t = h.caTable({ label: h.caK('Woche') });
  assert.equal(t.label, 'Week');
  h.caSetLang({ language: 'de' });
  assert.equal(t.label, 'Woche');
});

test('no load-time table calls caT directly', () => {
  for (const name of ['CA_STATS_PERIODS', 'CA_RING_PATTERNS', 'CA_QUIET_CHOICES', 'CA_FEATURE_NAMES', 'CA_GALLERY_TABS', 'CA_AUTOMATION_STARTERS']) {
    const at = source.indexOf(`const ${name} = caTable(`);
    assert.ok(at > 0, name);
    const close = source.slice(at).search(/\n[\]}]\);\n|\);\n/);
    assert.doesNotMatch(source.slice(at, at + close), /caT\(/, name);
  }
});
