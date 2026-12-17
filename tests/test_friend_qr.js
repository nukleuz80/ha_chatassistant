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
