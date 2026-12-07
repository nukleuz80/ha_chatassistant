// Guards for the accessibility fixes (D10, v2.61.14).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const code = fs.readFileSync(
  path.join(__dirname, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js'),
  'utf8',
);

function keyActivate() {
  const start = code.indexOf('function caKeyActivate(root) {');
  const end = code.indexOf('\nclass ChatAssistantDock', start);
  const ctx = {};
  vm.runInNewContext(`${code.slice(start, end)}; this.caKeyActivate = caKeyActivate;`, ctx);
  let handler;
  ctx.caKeyActivate({ addEventListener: (type, fn) => { assert.equal(type, 'keydown'); handler = fn; } });
  return handler;
}

function el(tagName, role) {
  return { tagName, clicks: 0, getAttribute: (a) => (a === 'role' ? role : null), click() { this.clicks += 1; } };
}

test('Enter and Space press a div with role="button"', () => {
  const handler = keyActivate();
  for (const key of ['Enter', ' ']) {
    const target = el('DIV', 'button');
    let prevented = false;
    handler({ key, target, defaultPrevented: false, preventDefault() { prevented = true; } });
    assert.equal(target.clicks, 1);
    assert.ok(prevented);
  }
});

test('real buttons, other keys and handled events are left alone', () => {
  const handler = keyActivate();
  const button = el('BUTTON', 'button');
  handler({ key: 'Enter', target: button, defaultPrevented: false, preventDefault() {} });
  const div = el('DIV', 'button');
  handler({ key: 'a', target: div, defaultPrevented: false, preventDefault() {} });
  handler({ key: 'Enter', target: div, defaultPrevented: true, preventDefault() {} });
  const plain = el('DIV', null);
  handler({ key: 'Enter', target: plain, defaultPrevented: false, preventDefault() {} });
  assert.equal(button.clicks + div.clicks + plain.clicks, 0);
});

test('card and messenger use it; chat rows have no nested buttons', () => {
  assert.equal((code.match(/caKeyActivate\(this\.shadowRoot\);/g) || []).length, 2);
  assert.match(code, /<div class="chat-main" role="button" tabindex="0">/);
  assert.doesNotMatch(code, /data-id="\$\{caEscape\(c\.id\)\}" role="button"/);
});

test('accent and avatar colours stay readable', () => {
  assert.match(code, /--ca-primary-text: color-mix\(in srgb, var\(--primary-color, #3b82f6\) 60%/);
  assert.match(code, /--ca-primary-fill: color-mix\(in srgb, var\(--primary-color, #3b82f6\) 70%, #000\);/);
  assert.match(code, /return `oklch\(50% 0\.13 \$\{Math\.abs\(hash\) % 360\}\)`;/);
  assert.doesNotMatch(code, /(?<![-\w])color: var\(--primary-color\);/);
  assert.doesNotMatch(code, /color: var\(--ca-primary\);/);
});
