// A WhatsApp QR code that ran out before linking: hint and a button for admins
// instead of a dead end with two error lines.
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

function setup({ admin = true, modules, errors = {}, callWS } = {}) {
  const context = {
    localStorage: { getItem: () => null },
    navigator: { language: 'de' },
    customElements: { get: () => true },
    HTMLElement: class {},
    console: { ...console, warn() {}, debug() {} },
  };
  cardScript.runInNewContext(context);
  const status = { innerHTML: '' };
  const toasts = [];
  const calls = [];
  const messenger = Object.create(context.ChatAssistantMessenger.prototype);
  Object.assign(messenger, {
    _hass: {
      user: { is_admin: admin },
      callWS: (msg) => { calls.push(msg); return callWS ? callWS(msg) : Promise.resolve(null); },
    },
    _modules: modules,
    _errors: errors,
    _qr: {},
    _notice: '',
    _only: null,
    shadowRoot: { querySelector: (sel) => (sel === '.status' ? status : null) },
    _toast: (text) => toasts.push(text),
  });
  return { messenger, status, toasts, calls };
}

const expired = { key: 'whatsapp', name: 'WhatsApp', status: 'error', error: 'qr_expired' };
const other = { key: 'telegram', name: 'Telegram', status: 'connected' };

test('expired QR code shows the hint and a button, without the chats error', () => {
  const { messenger } = setup({
    modules: [expired, other],
    errors: { whatsapp: 'WhatsApp is not connected', telegram: 'down' },
  });
  const html = messenger._statusHtml();
  assert.match(html, /WhatsApp: Der QR-Code ist abgelaufen\./);
  assert.match(html, /data-restart-pairing="whatsapp"/);
  assert.match(html, /Neuen QR-Code anzeigen/);
  assert.doesNotMatch(html, /Verbindung fehlgeschlagen/);
  assert.doesNotMatch(html, /WhatsApp: Chats konnten gerade nicht geladen werden/);
  assert.match(html, /Telegram: Chats konnten gerade nicht geladen werden \(down\)/);
});

test('users without admin rights see who can help instead of a button', () => {
  const { messenger } = setup({ admin: false, modules: [expired] });
  const html = messenger._statusHtml();
  assert.match(html, /Der QR-Code ist abgelaufen/);
  assert.doesNotMatch(html, /data-restart-pairing/);
  assert.match(html, /Ein Administrator kann einen neuen QR-Code anzeigen\./);
});

test('other failures keep the old message and the chats error', () => {
  const failed = { ...expired, error: 'failed' };
  const { messenger } = setup({ modules: [failed], errors: { whatsapp: 'WhatsApp is not connected' } });
  const html = messenger._statusHtml();
  assert.match(html, /WhatsApp: Verbindung fehlgeschlagen \(failed\)\./);
  assert.match(html, /Chats konnten gerade nicht geladen werden/);
  assert.doesNotMatch(html, /data-restart-pairing/);
});

test('the button asks once for a new session and is disabled meanwhile', async () => {
  let finish;
  const { messenger, status, calls } = setup({
    modules: [expired],
    callWS: () => new Promise((resolve) => { finish = resolve; }),
  });
  const first = messenger._restartPairing('whatsapp');
  assert.match(status.innerHTML, /data-restart-pairing="whatsapp" disabled/);
  await messenger._restartPairing('whatsapp');
  assert.equal(JSON.stringify(calls), JSON.stringify([{ type: 'chatassistant/messenger/restart_pairing', module: 'whatsapp' }]));
  finish(null);
  await first;
  assert.doesNotMatch(status.innerHTML, /disabled/);
});

test('a refused request is shown as a notice', async () => {
  const { messenger, toasts, status } = setup({
    modules: [expired],
    callWS: () => Promise.reject(new Error('WAHA not reachable')),
  });
  await messenger._restartPairing('whatsapp');
  assert.deepEqual(toasts, ['Neuer QR-Code konnte nicht angefordert werden: WAHA not reachable']);
  assert.match(status.innerHTML, /data-restart-pairing="whatsapp"(?! disabled)/);
});

test('a late QR answer from before a restart is dropped', async () => {
  const pending = [];
  const pairing = { key: 'whatsapp', name: 'WhatsApp', status: 'pairing' };
  const { messenger } = setup({
    modules: [pairing],
    callWS: (msg) => (msg.type.endsWith('/qr')
      ? new Promise((resolve) => pending.push(resolve))
      : Promise.resolve(null)),
  });
  const png = (text) => `data:image/png;base64,${Buffer.from(text).toString('base64')}`;
  const old = messenger._fetchQr();
  // The code runs out, the admin asks for a new one, the new code arrives first
  pairing.status = 'error';
  pairing.error = 'qr_expired';
  await messenger._restartPairing('whatsapp');
  pairing.status = 'pairing';
  delete pairing.error;
  const fresh = messenger._fetchQr();
  pending[1]({ qr: png('NEW') });
  await fresh;
  pending[0]({ qr: png('OLD') });
  await old;
  assert.equal(messenger._qr.whatsapp, png('NEW'));
});

test('a slow QR answer is shown although the next tick comes first', async () => {
  const pending = [];
  const pairing = { key: 'whatsapp', name: 'WhatsApp', status: 'pairing' };
  const { messenger, calls } = setup({
    modules: [pairing],
    callWS: (msg) => new Promise((resolve) => pending.push(resolve)),
  });
  const png = (text) => `data:image/png;base64,${Buffer.from(text).toString('base64')}`;
  const first = messenger._fetchQr();
  // The 15 s timer fires while the gateway still works on the first answer
  const tick = messenger._fetchQr();
  await tick;
  assert.equal(calls.length, 1);
  pending[0]({ qr: png('CODE') });
  await first;
  assert.equal(messenger._qr.whatsapp, png('CODE'));
  // Afterwards the timer asks again
  const next = messenger._fetchQr();
  assert.equal(calls.length, 2);
  pending[1]({ qr: png('NEXT') });
  await next;
  assert.equal(messenger._qr.whatsapp, png('NEXT'));
});

test('a restart from another tab drops the old QR answer', async () => {
  const pending = [];
  const pairing = { key: 'whatsapp', name: 'WhatsApp', status: 'pairing' };
  const { messenger } = setup({
    modules: [pairing],
    callWS: (msg) => (msg.type.endsWith('/qr')
      ? new Promise((resolve) => pending.push(resolve))
      : Promise.resolve(null)),
  });
  Object.assign(messenger, {
    _chats: [], _open: null, _chatInfo: null, _qrTimer: 1,
    _renderActivityHeader() {}, _loadChats() {},
  });
  const png = (text) => `data:image/png;base64,${Buffer.from(text).toString('base64')}`;
  messenger._qr.whatsapp = png('SHOWN');
  const old = messenger._fetchQr();
  // The code runs out and somebody else restarts the session: no click here
  const status = (s, error) => messenger._onEvent({ type: 'status', key: 'whatsapp', name: 'WhatsApp', status: s, error });
  status('error', 'qr_expired');
  assert.equal(messenger._qr.whatsapp, undefined);
  status('starting');
  status('pairing');
  // The new state asks at once, not only after the old answer
  assert.equal(pending.length, 2);
  pending[1]({ qr: png('NEW') });
  pending[0]({ qr: png('OLD') });
  await old;
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(messenger._qr.whatsapp, png('NEW'));
});
