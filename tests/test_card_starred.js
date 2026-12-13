'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const CARD_PATH = path.join(
  __dirname,
  '..',
  'custom_components',
  'chatassistant',
  'cards',
  'chatassistant-card.js',
);
const src = fs.readFileSync(CARD_PATH, 'utf8');

test('F12 starred card methods, WS calls, and UI controls exist', () => {
  for (const token of [
    '_canStar(',
    '_toggleStarMessage(',
    '_loadStarredList(',
    '_renderStarredList(',
    '_openStarredItem(',
    '_showStarredCopy(',
    'chatassistant/messenger/star',
    'chatassistant/messenger/unstar',
    'chatassistant/messenger/starred/list',
    "data-act=\"star\"",
    "data-cfilter=\"${id}\"",
    "class=\"msg-star\"",
    "class=\"starred-item\"",
    "class=\"starred-more\"",
    "class=\"starred-copy\"",
  ]) {
    assert.ok(src.includes(token), `Missing expected F12 token: ${token}`);
  }
});

test('F12 DE/EN translation keys exist in caEnTexts', () => {
  for (const key of [
    'Markiert',
    'Markieren',
    'Markierung entfernen',
    'Nachricht markiert.',
    'Markierung entfernt.',
    'Keine markierten Nachrichten.',
    'Mehr laden',
    'Gespeicherte Nachricht',
  ]) {
    assert.ok(src.includes(`'${key}':`), `Missing caEnTexts entry for: ${key}`);
  }
});
