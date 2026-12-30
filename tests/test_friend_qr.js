import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const card = readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const parse = vm.runInNewContext(card.slice(card.indexOf('function caInviteCode('), card.indexOf('function caScanQr(')) + 'caInviteCode', { URL, URLSearchParams });

for (const code of ['CAF1.ab_9-Z', 'CAF2.TEST_0']) {
  test('friend invitation as code or link ' + code, () => {
    assert.equal(parse('  ' + code + '\n'), code);
    assert.equal(parse('https://home.example/dashboard/chat#ca_invite=' + code), code);
    assert.equal(parse('https://home.example/?ca_invite=' + code.replace('.', '%2E')), code);
  });
}

test('reject unrelated links and invalid codes', () => {
  for (const value of [null, 'CAF2.', 'CAF3.xyz', 'CAF1.a b', 'https://home.example/CAF1.xyz',
    'javascript:alert(1)#ca_invite=CAF2.xyz', 'https://home.example/#ca_invite=CAF1.a%2Fb']) {
    assert.equal(parse(value), null);
  }
});

const methods = ['_stationVersionCompat', '_friendProblem', '_stationState'].map(name => {
  const start = card.indexOf('  ' + name + '(s) {');
  return card.slice(start, card.indexOf('\n  }', start) + 4);
});
const compat = card.slice(card.indexOf('function caVersionCompat('), card.indexOf('function caVersionChip('));
const view = vm.runInNewContext(compat + '({' + methods.join(',') + '})', {
  caT: text => text, caCleanPeerVersion: s => s.version,
});
view._ownVersion = () => '1.0.0';

test('only an answered friend ping can imply an older version', () => {
  const peer = { friend_id: 'test', last_seen: 100, status: 'idle' };
  for (const online of [undefined, false]) {
    assert.equal(view._stationVersionCompat({ ...peer, online }), null);
    assert.equal(view._stationState({ ...peer, online }).text, 'Nicht erreichbar');
  }
  assert.equal(view._stationVersionCompat({ ...peer, online: true }).short, 'älter');
  assert.equal(view._friendProblem({ ...peer, online: true }), '');
});

test('friend dialog and chat explain outgoing and return failures', () => {
  for (const [friend_error, expected] of Object.entries({
    friend_dns: /Name nicht gefunden/, friend_private: /Private Adresse/,
    friend_certificate: /Zertifikat/, unreachable: /Keine Antwort/, friend_return: /Rückverbindung/,
  })) {
    const peer = { friend_id: 'test', online: false, friend_error };
    assert.match(view._friendProblem(peer), expected);
    assert.equal(view._stationState(peer).text, view._friendProblem(peer));
  }
});

test('both languages explain invitation failures without request details', () => {
  for (const language of ['de', 'en']) {
    const { exceptions } = JSON.parse(readFileSync(new URL(
      '../custom_components/chatassistant/translations/' + language + '.json', import.meta.url
    ), 'utf8'));
    const messages = ['friend_dns', 'friend_private', 'friend_certificate', 'unreachable', 'invite_refused', 'invalid_pin']
      .map(key => exceptions[key].message);
    assert.equal(new Set(messages).size, messages.length);
    for (const message of messages) assert.doesNotMatch(message, /[{}]|https:\/\//);
    for (const message of messages.slice(0, 2)) {
      assert.match(message, /HTTPS/);
      assert.match(message, /Raumcode|room code/);
    }
  }
});
