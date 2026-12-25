#!/usr/bin/env node
// Joins frontend/src/ into the one card file that Home Assistant loads, and
// takes changes made in that file back into the sources. No dependencies.
//
//   node frontend/card.mjs build   sources -> card
//   node frontend/card.mjs split   card -> sources, e.g. after merging beta
//   node frontend/card.mjs check   do both match?
//
// The parts are joined byte for byte in the order of src/parts.txt. Each part
// is found again by its first lines, so those must not disappear from the card.
// How to work with it: docs/CARD_SOURCES.md
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = dirname(fileURLToPath(import.meta.url));
export const SRC = join(ROOT, 'src');
export const CARD = join(ROOT, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js');

const lines = text => text.match(/[^\n]*\n|[^\n]+$/g) || [];

/** Names of the parts in their order; empty lines and # comments are skipped. */
export function partNames(src = SRC) {
  return lines(readFileSync(join(src, 'parts.txt'), 'utf8'))
    .map(line => line.trim()).filter(line => line && !line.startsWith('#'));
}

export const readParts = (src = SRC) =>
  partNames(src).map(name => [name, readFileSync(join(src, name), 'utf8')]);

export const joinParts = parts => parts.map(([, text]) => text).join('');

/** Where a part begins: its first lines, as many as it takes to be unique. */
function findStart(all, at, first) {
  let found = at.get(first[0]) || [];
  for (let n = 1; found.length > 1 && n < first.length; n++) found = found.filter(i => all[i + n] === first[n]);
  return found;
}

/** Cut the card where the parts begin. */
export function splitCard(card, parts) {
  const all = lines(card);
  const at = new Map();
  all.forEach((line, i) => { if (at.has(line)) at.get(line).push(i); else at.set(line, [i]); });
  const problems = [];
  const starts = parts.map(([name, text], part) => {
    if (!part) return 0;
    const first = lines(text).slice(0, 10);
    const found = findStart(all, at, first);
    if (found.length !== 1) {
      problems.push(`${name}: ${found.length ? 'more than one place' : 'no place'} in the card begins with ${JSON.stringify(first.slice(0, 2).join(''))}`);
    }
    return found[0];
  });
  if (!problems.length) {
    starts.forEach((start, i) => {
      if (i && start <= starts[i - 1]) problems.push(`${parts[i][0]}: now starts before ${parts[i - 1][0]}`);
    });
  }
  if (problems.length) {
    throw new Error(`Cannot split the card:\n  ${problems.join('\n  ')}\n`
      + 'Copy the new first lines into the part (or correct parts.txt), then run split again.');
  }
  return parts.map(([name], i) => [name, all.slice(starts[i], starts[i + 1]).join('')]);
}

/** Everything that keeps the sources and the card from being the same thing. */
export function findProblems(card, parts, files) {
  const problems = [];
  const names = parts.map(([name]) => name);
  names.forEach((name, i) => { if (names.indexOf(name) !== i) problems.push(`${name} is listed twice in parts.txt`); });
  for (const file of files) if (!names.includes(file)) problems.push(`${file} is not listed in parts.txt`);
  const built = joinParts(parts);
  if (built !== card) {
    const [a, b] = [lines(built), lines(card)];
    let line = a.findIndex((text, i) => text !== b[i]);
    if (line < 0) line = a.length;
    let rest = line;
    const part = parts.find(([, text]) => (rest -= lines(text).length) < 0) || parts.at(-1);
    problems.push(`The card and its sources differ, first in ${part[0]} (line ${line + 1} of the card)`);
  } else {
    try {
      splitCard(card, parts).forEach(([name, text], i) => {
        if (text !== parts[i][1]) problems.push(`${name} would be cut differently`);
      });
    } catch (error) { problems.push(error.message); }
  }
  return problems;
}

export const sourceFiles = (src = SRC) => readdirSync(src, { recursive: true, withFileTypes: true })
  .filter(entry => entry.isFile() && entry.name !== 'parts.txt')
  .map(entry => relative(src, join(entry.parentPath, entry.name)).split(sep).join('/'));

function main(command) {
  const parts = readParts();
  if (command === 'build') {
    writeFileSync(CARD, joinParts(parts));
    console.log(`Built the card from ${parts.length} parts.`);
  } else if (command === 'split') {
    const changed = splitCard(readFileSync(CARD, 'utf8'), parts).filter(([, text], i) => text !== parts[i][1]);
    for (const [name, text] of changed) writeFileSync(join(SRC, name), text);
    console.log(changed.length ? `Updated: ${changed.map(([name]) => name).join(', ')}` : 'Nothing to update.');
  } else if (command === 'check') {
    const problems = findProblems(readFileSync(CARD, 'utf8'), parts, sourceFiles());
    if (problems.length) throw new Error(`${problems.join('\n')}\nChanged a source? Run build. Changed the card? Run split.`);
    console.log(`Card and sources match (${parts.length} parts).`);
  } else {
    throw new Error('Usage: node frontend/card.mjs build | split | check');
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try { main(process.argv[2]); } catch (error) { console.error(error.message); process.exitCode = 1; }
}
