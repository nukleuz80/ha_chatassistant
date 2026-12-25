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

const parts = [
  ['a.js', '/**\n * A\n */\nconst a = 1;\n'],
  ['b.js', '/**\n * B\n */\nconst b = 1;\n'],
  ['c.js', 'const c = 1;\n'],
];
const names = parts.map(([name]) => name);
const card = parts.map(([, text]) => text).join('');

test('a change in only one of the two is found', async () => {
  const { findProblems } = await load();
  assert.deepEqual(findProblems(card, parts, names), []);
  assert.match(findProblems(card.replace('b = 1', 'b = 2'), parts, names)[0], /differ, first in b\.js \(line 8 /);
  assert.match(findProblems(card + 'const d = 1;\n', parts, names)[0], /differ, first in c\.js \(line 10 /);
  assert.match(findProblems(card.slice(0, -1), parts, names)[0], /differ, first in c\.js/);
  assert.deepEqual(findProblems(card, parts, [...names, 'd.js']), ['d.js is not listed in parts.txt']);
  assert.match(findProblems(card, [...parts, parts[2]], names)[0], /c\.js is listed twice/);
});

test('changes in the card go back into the right part', async () => {
  const { splitCard, joinParts } = await load();
  const changed = card.replace('const b = 1;\n', 'const b = 2;\nconst more = 3;\n');
  const split = splitCard(changed, parts);
  assert.equal(joinParts(split), changed);
  assert.deepEqual(split, [parts[0], ['b.js', '/**\n * B\n */\nconst b = 2;\nconst more = 3;\n'], parts[2]]);
});

test('a part that cannot be found safely stops the split', async () => {
  const { splitCard } = await load();
  assert.throws(() => splitCard(card.replace('const c = 1;', 'let c = 1;'), parts), /c\.js: no place/);
  assert.throws(() => splitCard(card + 'const c = 1;\n', parts), /c\.js: more than one place/);
  assert.throws(() => splitCard(parts[0][1] + parts[2][1] + parts[1][1], parts), /c\.js: now starts before b\.js/);
});
