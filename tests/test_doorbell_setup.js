// The four-step doorbell setup: what it sends, and that a lock never gets an easier way.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const url = new URL('../custom_components/chatassistant/cards/doorbell-setup.mjs', import.meta.url);
const source = readFileSync(url, 'utf8');
const card = readFileSync(new URL('../custom_components/chatassistant/cards/chatassistant-card.js', import.meta.url), 'utf8');
const { TEXTS, payload, complete } = await import(url);

const state = (extra = {}) => ({
  camera: 'camera.demo', ring: 'binary_sensor.visitor', otherTrigger: '', opener: '', script: '', pull: false,
  name: ' Haustür ', all: true, stations: [], cardButton: false, ...extra,
});

test('setup texts exist in both languages', () => {
  assert.deepEqual(Object.keys(TEXTS.de), Object.keys(TEXTS.en));
  assert.doesNotMatch(Object.values(TEXTS.de).join(' '), /\b(Sie|Ihre?)\b/);
  for (const key of source.matchAll(/\bt\.([a-zA-Z0-9]+)/g)) assert.ok(TEXTS.de[key[1]], key[1]);
  assert.doesNotMatch(source, /innerHTML|insertAdjacentHTML|outerHTML|document\.write/);
});

test('answers become a plain profile', () => {
  assert.deepEqual(payload(state()), {
    name: 'Haustür', camera_entity: 'camera.demo', trigger_entity: 'binary_sensor.visitor',
    card_button: false, opener: '', lock_action: 'unlock', stations: [],
  });
  const cardOnly = payload(state({ ring: 'card', opener: 'script', script: 'script.demo' }));
  assert.equal(cardOnly.trigger_entity, '');
  assert.equal(cardOnly.card_button, true);
  assert.equal(cardOnly.opener, 'script.demo');
  assert.equal(payload(state({ opener: 'lock.demo' })).lock_action, 'unlock');
  assert.equal(payload(state({ opener: 'lock.demo', pull: true })).lock_action, 'open');
  assert.deepEqual(payload(state({ all: false, stations: ['a'] })).stations, ['a']);
});

test('an event entity rings for the chosen kind of event', () => {
  const event = { ring: 'other', otherTrigger: 'event.demo_door' };
  assert.equal(payload(state({ ...event, eventType: 'ring' })).event_type, 'ring');
  assert.equal(payload(state({ ...event, eventType: '' })).event_type, '');
  assert.ok(!('event_type' in payload(state({ eventType: 'ring' }))));
});

test('an unfinished answer holds the step back', () => {
  assert.equal(complete(state({ ring: 'other' }), 1), false);
  assert.equal(complete(state({ ring: 'other', otherTrigger: 'input_button.demo' }), 1), true);
  assert.equal(complete(state({ opener: 'script' }), 2), false);
  // "Selected devices" without one must not turn into "all devices".
  assert.equal(complete(state({ all: false }), 3), false);
  assert.equal(complete(state({ name: ' ' }), 3), false);
  assert.equal(complete(state(), 3), true);
});

test('a lock is opened by the server after the question', () => {
  const unlock = card.slice(card.indexOf('  async _unlockDoorbell() {'), card.indexOf('  closeDoorbell(clearState'));
  assert.ok(unlock.indexOf('caConfirmDoorUnlock') < unlock.indexOf("'chatassistant/camera_unlock'"));
  assert.doesNotMatch(card, /callService\(\s*'lock'/);
});
