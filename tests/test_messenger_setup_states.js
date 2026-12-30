// WhatsApp passkey states and QR codes that fail to load: the card explains
// what to do instead of "connecting …" or a code that no longer works.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);
const cardScript = new vm.Script(`${source}
  Object.assign(this, { ChatAssistantMessenger });
`);

function setup({ modules, callWS }) {
  const context = {
    localStorage: { getItem: () => null },
    navigator: { language: 'de' },
    customElements: { get: () => true },
    HTMLElement: class {},
    console: { ...console, warn() {}, debug() {} },
  };
  cardScript.runInNewContext(context);
  const status = { innerHTML: '' };
  const messenger = Object.create(context.ChatAssistantMessenger.prototype);
  Object.assign(messenger, {
    _hass: { user: { is_admin: true }, callWS: (msg) => callWS(msg) },
    _modules: modules,
    _errors: {},
    _qr: {},
    _notice: '',
    _only: null,
    shadowRoot: { querySelector: (sel) => (sel === '.status' ? status : null) },
  });
  return { messenger, status };
}

const pairing = { key: 'whatsapp', name: 'WhatsApp', status: 'pairing' };

test('a passkey request explains where to finish linking', () => {
  const mod = { ...pairing, status: 'unauthorized', error: 'passkey_required' };
  const { messenger } = setup({ modules: [mod], callWS: () => Promise.resolve(null) });
  const html = messenger._statusHtml();
  assert.match(html, /WhatsApp: Zum Koppeln verlangt WhatsApp zusätzlich einen Passkey/);
  assert.match(html, /WAHA-Dashboard/);
  assert.doesNotMatch(html, /verbindet|anmelden/);
});

test('a passkey code check explains where to confirm', () => {
  const mod = { ...pairing, status: 'unauthorized', error: 'passkey_confirmation' };
  const { messenger } = setup({ modules: [mod], callWS: () => Promise.resolve(null) });
  const html = messenger._statusHtml();
  assert.match(html, /Code mit dem am Handy übereinstimmt/);
  assert.doesNotMatch(html, /verbindet|anmelden/);
});

test('a failed QR request drops the old code and offers a retry', async () => {
  let fail = true;
  const { messenger, status } = setup({
    modules: [pairing],
    callWS: () => (fail ? Promise.reject(new Error('down')) : Promise.resolve({ qr: 'data:image/png;base64,AAAA' })),
  });
  messenger._qr.whatsapp = 'data:image/png;base64,OLD';
  await messenger._fetchQr();
  assert.equal(messenger._qr.whatsapp, undefined);
  assert.match(status.innerHTML, /Der QR-Code konnte nicht geladen werden\./);
  assert.match(status.innerHTML, /data-retry-qr="whatsapp"/);
  assert.doesNotMatch(status.innerHTML, /QR-Code wird geladen|<img/);

  fail = false;
  await messenger._fetchQr();
  assert.match(status.innerHTML, /<img class="qr"/);
  assert.doesNotMatch(status.innerHTML, /data-retry-qr|nicht geladen/);
});

test('a failure of a request made stale by a restart changes nothing', async () => {
  const { messenger } = setup({
    modules: [pairing],
    callWS: () => {
      messenger._qrRequest = (messenger._qrRequest || 0) + 1;
      return Promise.reject(new Error('down'));
    },
  });
  messenger._qr.whatsapp = 'data:image/png;base64,NEW';
  await messenger._fetchQr();
  assert.equal(messenger._qr.whatsapp, 'data:image/png;base64,NEW');
  assert.ok(!messenger._qrFailed?.has('whatsapp'));
});

test('the retry button and both hints have English texts', () => {
  for (const key of [
    'Der QR-Code konnte nicht geladen werden.',
    'Erneut versuchen',
    '{0}: Zum Koppeln verlangt WhatsApp zusätzlich einen Passkey. Bitte die Kopplung im WAHA-Dashboard abschließen.',
    '{0}: Bitte im WAHA-Dashboard prüfen, ob der Code mit dem am Handy übereinstimmt, und die Kopplung dort bestätigen.',
  ]) {
    assert.ok(source.includes(`    '${key}': '`), key);
  }
});

test('PlayStation only polls a visible, connected chat and offers still photos', async () => {
  const calls = [];
  const mod = { key: 'playstation', status: 'connected', capabilities: ['media_send'] };
  const { messenger } = setup({ modules: [mod], callWS: (msg) => calls.push(msg) });
  messenger._started = true;
  messenger._open = { module: mod.key, id: 'group' };
  const box = { offsetHeight: 100 };
  messenger.shadowRoot.querySelector = () => box;
  messenger._visible = () => false;
  await messenger._pollPlayStation();
  messenger._visible = () => true;
  await messenger._pollPlayStation();
  assert.equal(messenger._uploadLimit(), 1024 * 1024);
  assert.equal(messenger._richAttachmentSupported('gif'), false);
  assert.equal(messenger._supports('reactions'), false);
  assert.equal(messenger._supports('media_send'), true);
  const errors = [];
  assert.equal(await messenger._upload({ type: 'video/mp4' }, { reportError: (msg) => errors.push(msg) }), false);
  assert.match(errors[0], /JPEG/);
  mod.status = 'unauthorized';
  await messenger._pollPlayStation();
  mod.status = 'connected';
  box.offsetHeight = 0;
  await messenger._pollPlayStation();
  messenger._open = null;
  await messenger._pollPlayStation();
  assert.equal(calls.length, 1);
  assert.equal(calls[0].poll_open_chat, true);
  assert.equal(calls[0].chat_id, 'group');
});

test('Facebook distinguishes app, checkpoint and expired session alongside Matrix', () => {
  const mod = { key: 'facebook', name: 'Facebook', status: 'error', error: 'app_missing' };
  const { messenger } = setup({ modules: [mod, { key: 'matrix', status: 'connected' }] });
  assert.match(messenger._statusHtml(), /Messenger-Brücke/);
  mod.error = 'checkpoint';
  assert.match(messenger._statusHtml(), /Öffne Facebook und bestätige/);
  mod.status = 'unauthorized';
  mod.error = 'session_expired';
  assert.match(messenger._statusHtml(), /Facebook: Abgemeldet/);
  mod.status = 'connected';
  mod.error = null;
  assert.equal(messenger._statusHtml(), '');
});

test('Facebook shows one status and respects its own media server limit', async () => {
  const mod = { key: 'facebook', name: 'Facebook', status: 'connected', capabilities: ['media_send'] };
  const { messenger } = setup({ modules: [mod, { key: 'matrix', status: 'connected' }] });
  messenger._only = 'facebook';
  messenger._open = { module: 'facebook', id: 'group' };
  messenger._chats = [{ module: 'matrix', upload_max_bytes: 100 }, { module: 'facebook', upload_max_bytes: 512 }];
  assert.match(messenger._statusHtml(), /Facebook ist verbunden/);
  assert.equal(messenger._uploadLimit(), 512);
  assert.equal(messenger._richAttachmentSupported('gif'), false);
  assert.equal(messenger._supports('voice_send'), false);
  const errors = [];
  for (const type of ['video/mp4', 'image/png']) {
    assert.equal(await messenger._upload({ type, size: 513 }, { reportError: (msg) => errors.push(msg) }), false);
  }
  assert.match(errors[0], /nur Bilder/);
  assert.match(errors[1], /zu groß/);
  mod.status = 'error';
  mod.error = 'bridge_offline';
  messenger._errors = { facebook: 'Facebook is not connected' };
  assert.equal(messenger._statusHtml(), '<div>Facebook: Die Brücke ist offline.</div>');
});
