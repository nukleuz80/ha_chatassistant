import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const start = src.indexOf('function caWrapText(');
const context = vm.createContext({ Intl });
vm.runInContext(src.slice(start, src.indexOf('\n}\n', start) + 2), context);
const wrap = (text, max = 10) => Array.from(context.caWrapText(text, (line) => line.length <= max));

test('one-time text: keeps lines that fit, including inner spaces', () => {
  assert.deepEqual(wrap('ab  cd'), ['ab  cd']);
  assert.deepEqual(wrap('eins\n\nzwei'), ['eins', '', 'zwei']);
});

test('one-time text: breaks at spaces first', () => {
  assert.deepEqual(wrap('user: demo pass'), ['user: demo', 'pass']);
});

test('one-time text: no character of a long password gets lost', () => {
  const password = 'Il1O0|abcdefghijklmnopqrstuvwxyz';
  const lines = wrap(password);
  assert.equal(lines.join(''), password);
  assert.ok(lines.every((line) => line.length <= 10));
  assert.deepEqual(wrap(`pw ${password}`)[0], 'pw');
});

test('one-time text: an emoji is never cut in half', () => {
  const family = '👨‍👩‍👧';
  assert.deepEqual(wrap(family.repeat(2), family.length), [family, family]);
});

const method = (name) => {
  const pos = src.indexOf(`\n  ${name}(`);
  assert.ok(pos > 0);
  return vm.runInNewContext(`({${src.slice(pos, src.indexOf('\n  }', pos) + 4)}}).${name}`);
};

function supported(key, capabilities, kind = 'user', admin = true, status = 'connected', id = '1', timer = true) {
  const card = {
    _open: { module: key, kind, id },
    _modules: [{ key, capabilities, status, send_once_text: timer }],
    _hass: { user: { is_admin: admin } },
    _supports: (cap) => capabilities.includes(cap),
    _onceTextAsPhoto: method('_onceTextAsPhoto'),
    _viewOnceOffered: method('_viewOnceOffered'),
  };
  return [method('_richAttachmentSupported').call(card, 'once-text'), card._onceTextAsPhoto()];
}

test('one-time text: only an administrator in a connected, writable chat can opt in', () => {
  const timer = ['delete_for_all'];
  assert.equal(supported('matrix', timer, 'user', false)[0], false);
  assert.equal(supported('matrix', timer, 'user', true, 'starting')[0], false);
  assert.equal(supported('matrix', timer, 'user', true, 'connected', 'import_1')[0], false);
  for (const key of ['facebook', 'playstation', 'signal', 'telegram']) {
    assert.equal(supported(key, ['media_send'])[0], false);
  }
  for (const key of ['whatsapp', 'discord', 'matrix']) {
    assert.deepEqual(supported(key, timer), [true, false]);
  }
});

test('one-time text: no fallback to ordinary text for Signal or Telegram direct chats', () => {
  const all = ['media_send', 'view_once', 'delete_for_all'];
  for (const key of ['signal', 'telegram']) {
    assert.deepEqual(supported(key, all), [true, true]);
    assert.deepEqual(supported(key, ['delete_for_all']), [false, false]);
  }
  assert.deepEqual(supported('telegram', all, 'group'), [true, false]);
  assert.deepEqual(supported('telegram', ['media_send', 'view_once'], 'group'), [false, false]);
});

test('older backends can offer view once but cannot schedule deletion', () => {
  const legacy = (key, caps) => supported(key, caps, 'user', true, 'connected', '1', null);
  assert.deepEqual(legacy('matrix', ['delete_for_all']), [false, false]);
  assert.deepEqual(legacy('telegram', ['view_once', 'media_send']), [true, true]);
});

test('one-time placeholders cannot be forwarded or replaced by edits', () => {
  const card = { _open: { module: 'matrix', id: 'room' }, _modules: [{ key: 'matrix', status: 'connected' }] };
  const msg = { id: 'msg', once_text: true, text: 'One-time text' };
  assert.equal(method('_canForward').call(card, msg), false);
  assert.equal(method('_canForward').call(card, { ...msg, once_text: false }), true);
  assert.equal(method('_mergeMessageEdit').call(card, msg, { text: 'secret' }), false);
  assert.equal(msg.text, 'One-time text');
});
