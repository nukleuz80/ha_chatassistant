// The card is joined from frontend/src, see docs/CARD_SOURCES.md.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const load = () => import(pathToFileURL(path.join(__dirname, '..', 'frontend', 'card.mjs')).href);

test('the card is exactly what its sources give', async () => {
  const { CARD, readParts, sourceFiles, findProblems } = await load();
  assert.deepEqual(findProblems(fs.readFileSync(CARD, 'utf8'), readParts(), sourceFiles()), [],
    'Changed a source? node frontend/card.mjs build. Changed the card? node frontend/card.mjs split');
});

const sources = {
  'a.js': '/**\n * A\n */\nconst a = 1;\n',
  'b.js': '/**\n * B\n */\nconst b = 1;\n',
  'c.js': 'const c = 1;\n',
};
const names = Object.keys(sources);
const card = Object.values(sources).join('');
const read = async files => {
  const { readSource } = await load();
  return Object.entries(files).map(([name, text]) => readSource(name, text));
};

test('a change in only one of the two is found', async () => {
  const { findProblems } = await load();
  const parts = await read(sources);
  assert.deepEqual(findProblems(card, parts, names), []);
  assert.match(findProblems(card.replace('b = 1', 'b = 2'), parts, names)[0], /differ, first in b\.js \(line 8 /);
  assert.match(findProblems(card + 'const d = 1;\n', parts, names)[0], /differ, first in c\.js \(line 10 /);
  assert.match(findProblems(card.slice(0, -1), parts, names)[0], /differ, first in c\.js/);
  assert.deepEqual(findProblems(card, parts, [...names, 'd.js']), ['d.js is not listed in parts.txt']);
  assert.match(findProblems(card, [...parts, parts[2]], names)[0], /c\.js is listed twice/);
});

test('changes in the card go back into the right part', async () => {
  const { splitCard } = await load();
  const parts = await read(sources);
  const changed = card.replace('const b = 1;\n', 'const b = 2;\nconst more = 3;\n');
  assert.deepEqual(splitCard(changed, parts),
    [sources['a.js'], '/**\n * B\n */\nconst b = 2;\nconst more = 3;\n', sources['c.js']]);
});

test('a part that cannot be found safely stops the split', async () => {
  const { splitCard } = await load();
  const parts = await read(sources);
  const [a, b, c] = Object.values(sources);
  assert.throws(() => splitCard(card.replace('const c = 1;', 'let c = 1;'), parts), /c\.js: no place/);
  assert.throws(() => splitCard(card + 'const c = 1;\n', parts), /c\.js: more than one place/);
  assert.throws(() => splitCard(a + c + b, parts), /c\.js: now starts before b\.js/);
});

const modules = {
  'core/a.js': 'export const a = 1;\nexport async function load() {}\nconst inner = 1;\n',
  'b.js': "import { a, load } from './core/a.js';\n\n// B\nexport class B { x = a; y = load(); }\n",
  'old.js': 'const old = [a, B];\n',
};
const problemsOf = async changes => {
  const { findNameProblems } = await load();
  return findNameProblems(await read({ ...modules, ...changes }));
};

test('import lines and the word export do not reach the card', async () => {
  const { joinParts } = await load();
  assert.equal(joinParts(await read(modules)),
    'const a = 1;\nasync function load() {}\nconst inner = 1;\n// B\nclass B { x = a; y = load(); }\nconst old = [a, B];\n');
  assert.deepEqual(await problemsOf({}), []);
});

test('split puts imports and exports back in', async () => {
  const { joinParts, splitCard, writeSource } = await load();
  const parts = await read(modules);
  for (const part of parts) assert.equal(writeSource(part), modules[part.name]);

  // A fix in the card: a constant became a function, new lines came along
  const fixed = joinParts(parts).replace('async function load() {}', 'const more = 2;\nfunction load() { return more; }')
    .replace('x = a', 'x = a + 1');
  const bodies = splitCard(fixed, parts);
  assert.equal(writeSource(parts[0], bodies[0]),
    'export const a = 1;\nconst more = 2;\nexport function load() { return more; }\nconst inner = 1;\n');
  assert.equal(writeSource(parts[1], bodies[1]), modules['b.js'].replace('x = a', 'x = a + 1'));
  assert.throws(() => writeSource(parts[0], 'const a = 1;\n'), /core\/a\.js: no longer in the card, but exported: load/);
});

test('missing, superfluous and doubled names are found with file and line', async () => {
  const b = modules['b.js'];
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('a, load', 'a') }), ['b.js:4: load from core/a.js is not imported']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('load()', '`${1 + load()}`').replace('a, load', 'a') }),
    ['b.js:4: load from core/a.js is not imported']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('load()', '1') }), ['b.js:1: load is imported but not used']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('load()', "'load' /* load */") }), ['b.js:1: load is imported but not used']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('load()', 'this.load({ load: 1 })') }), ['b.js:1: load is imported but not used']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('a, load', 'a, load, load') }), ['b.js:1: load is imported twice']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('a, load', 'a, load, inner').replace('= a', '= a + inner') }),
    ['b.js:1: core/a.js does not export inner']);
  assert.deepEqual(await problemsOf({ 'b.js': b.replace('core/a', 'core/x') }), ['b.js:1: core/x.js is not listed in parts.txt']);
  assert.deepEqual(await problemsOf({ 'old.js': modules['old.js'] + 'function inner() {}\n' }),
    ['old.js:2: inner is already defined in core/a.js:3']);
});

test('every other form of import and export stops the build with file and line', async () => {
  const { readSource } = await load();
  for (const line of [
    "import a from './core/a.js';", "import * as a from './core/a.js';", "import './core/a.js';",
    "import { a as b } from './core/a.js';", 'import { a } from "./core/a.js";', "import {a} from './core/a.js';",
    "import { a } from 'package';", '  export const z = 1;', 'export default 1;', 'export { b };', 'export * from "./core/a.js";',
    "export { a } from './core/a.js';", 'export var z = 1;', 'export const { z } = {};', 'const url = import.meta.url;',
  ]) {
    const problems = await problemsOf({ 'old.js': `const first = 1;\n${line}\n` });
    assert.match(problems[0] ?? '', /^old\.js:2: /, line);
  }
  // Also in the right form, but below other code or in a text
  assert.match((await problemsOf({ 'old.js': "const z = 1;\nimport { a } from './core/a.js';\n" }))[0], /^old\.js:2: this form of import/);
  assert.match((await problemsOf({ 'old.js': 'const z = `\nexport const w = 1;\n`;\n' }))[0], /^old\.js:2: export w is not at the top level/);
  assert.throws(() => readSource('x.js', "import { a } from './a.js';\nconst b = a;\n"), /^Error: x\.js:2: expected an empty line/);
  // These would hide names from the check
  assert.match((await problemsOf({ 'old.js': 'const z = 1, y = 2;\n' }))[0], /^old\.js:1: define one name per statement/);
  assert.match((await problemsOf({ 'old.js': '\nconst { z } = {};\n' }))[0], /^old\.js:2: only "const name/);
  // Loading a file later is no import line
  assert.deepEqual(await problemsOf({ 'old.js': "const old = () => import('/x.js');\n" }), []);
});

test('texts, comments and regular expressions are not read as code', async () => {
  const { tokens } = await import(pathToFileURL(path.join(__dirname, '..', 'frontend', 'names.mjs')).href);
  const words = code => tokens(code).filter(({ type }) => type === 'word').map(({ text }) => text).join(' ');
  assert.equal(words("a('b \\' c') // d\n/* e */ f"), 'a f');
  assert.equal(words('a`b ${c + `d ${e} f`} g ${ {h: 1}.h } i`'), 'a c e h h');
  assert.equal(words('a = /b[/"]c/gi.test(d); e / f / g; return /h`/'), 'a test d e f g return');
  assert.equal(words('x.return / a / b; 1e3 / c; d?.e ?.5 : 0xff'), 'x return a b c d e');
  assert.throws(() => tokens('a\n(b]'), /line 2/);
  assert.throws(() => tokens('`a'), /template without an end/);
});
