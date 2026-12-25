// Classes that are spread over several files and joined with caMixin.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const vm = require('node:vm');
const { pathToFileURL } = require('node:url');

const load = name => import(pathToFileURL(path.join(__dirname, '..', 'frontend', name)).href);

/** Name, kind, flags and text of everything a class puts on its objects. */
function members(target) {
  return Reflect.ownKeys(target.prototype).filter(name => name !== 'constructor').map(name => {
    const { value, get, set, ...flags } = Object.getOwnPropertyDescriptor(target.prototype, name);
    return [name, { ...flags, value: value && String(value), get: get && String(get), set: set && String(set) }];
  });
}

test('methods, getters and setters are taken over and stay hidden from loops', async () => {
  const { caMixin } = await load('src/core/mixin.js');
  class A { constructor() { this.a = 1; } one() { return this.a; } }
  class B { get two() { return this.a + 1; } set two(value) { this.a = value; } async three() { return this.one(); } }
  class C { [Symbol.iterator]() { return [this.two].values(); } }
  const joined = caMixin(A, B, C);
  assert.equal(joined, A);
  const item = new A();
  item.two = 5;
  assert.deepEqual([item.one(), item.two, [...item]], [5, 6, [6]]);
  assert.deepEqual(Object.keys(A.prototype), []);
  assert.equal(new A().constructor, A);
});

test('a name that exists already stops with a clear message, nothing is overwritten', async () => {
  const { caMixin } = await load('src/core/mixin.js');
  class First { play() { return 'first'; } }
  class Same { stop() {} play() {} }
  class Getter { get stop() { return 1; } }
  class Other { stop() {} }
  assert.throws(() => caMixin(First, Same), /^Error: Same: play already exists in First$/);
  assert.equal(new First().play(), 'first');
  assert.equal(new First().stop, undefined);
  assert.throws(() => caMixin(First, Other, Getter), /^Error: Getter: stop already exists in First$/);
});

// Every joined class: the file that joins it, its name and its parts in order
const JOINED = [
  ['babyphone/index.js', 'CaBabyphone', ['controller', 'panel', 'menu', 'sender', 'viewer'].map(name => `babyphone/${name}.js`)],
];

for (const [file, name, files] of JOINED) {
  test(`${name} is the same class as if it were written in one piece`, async () => {
    const { readParts } = await load('card.mjs');
    const joined = (await load(`src/${file}`))[name];
    const parts = files.map(part => readParts().find(entry => entry.name === part));
    const body = parts.map(part => part.body.trimEnd().replace(/^class \w+( extends \w+)? \{\n/, '').replace(/\n\}$/, '')).join('\n\n');
    const whole = vm.runInNewContext(`(class {\n${body}\n})`, { HTMLElement: class {} });
    const expected = members(whole);
    assert.ok(expected.length > 50);
    assert.deepEqual(members(joined), expected);
  });

  test(`the parts of ${name} have only methods`, async () => {
    for (const part of files.slice(1)) {
      const [[key, Part]] = Object.entries(await load(`src/${part}`)).filter(([, value]) => /^class /.test(String(value)));
      assert.deepEqual(Reflect.ownKeys(Part).sort(), ['length', 'name', 'prototype'], `${key} has something static`);
      assert.deepEqual(Reflect.ownKeys(new Part()), [], `${key} has fields, caMixin does not take them over`);
      assert.equal(Object.getPrototypeOf(Part), Function.prototype, `${key} extends another class`);
      assert.match(String(Part), /^class \w+ \{\n(?! {2}constructor\()/, `${key} has a constructor`);
      assert.doesNotMatch(String(Part), /\n {2}constructor\(/, `${key} has a constructor`);
    }
  });
}
