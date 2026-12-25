#!/usr/bin/env node
// Joins frontend/src/ into the one card file that Home Assistant loads, and
// takes changes made in that file back into the sources. No dependencies.
//
//   node frontend/card.mjs build   sources -> card
//   node frontend/card.mjs split   card -> sources, e.g. after merging beta
//   node frontend/card.mjs check   do both match, are all imports there?
//
// The parts are joined in the order of src/parts.txt. Lines with import and the
// word export are left out, everything else stays byte for byte. Each part is
// found again by its first lines, so those must not disappear from the card.
// How to work with it: docs/CARD_SOURCES.md
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, posix, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { definitions, isName, tokens } from './names.mjs';

const ROOT = dirname(fileURLToPath(import.meta.url));
export const SRC = join(ROOT, 'src');
export const CARD = join(ROOT, '..', 'custom_components', 'chatassistant', 'cards', 'chatassistant-card.js');

const lines = text => text.match(/[^\n]*\n|[^\n]+$/g) || [];
const count = text => lines(text).length;

// The only two forms that are allowed, always at the beginning of a line
const IMPORT = /^import \{ ([\w$]+(?:, [\w$]+)*) \} from '(\.\.?\/[\w./-]+\.js)';\n$/;
const EXPORT = /^export ((?:const|let|function|async function|class) ([\w$]+)\b.*)$/s;

/**
 * Take a source apart: { name, head, body, imports, exports }. The body is what
 * goes into the card, the head are the import lines and the empty line below.
 */
export function readSource(name, source) {
  const all = lines(source);
  const imports = [];
  while (IMPORT.test(all[imports.length] ?? '')) {
    const [, names, from] = IMPORT.exec(all[imports.length]);
    imports.push({ names: names.split(', '), from: posix.join(posix.dirname(name), from), line: imports.length + 1 });
  }
  if (imports.length && all[imports.length] !== '\n') {
    throw new Error(`${name}:${imports.length + 1}: expected an empty line after import { a, b } from './file.js';`);
  }
  const head = all.slice(0, imports.length && imports.length + 1);
  const exports = [];
  const body = all.slice(head.length).map((line, i) => {
    const found = EXPORT.exec(line);
    if (!found) return line;
    exports.push({ name: found[2], line: i + 1 });
    return found[1];
  });
  return { name, head: head.join(''), body: body.join(''), imports, exports };
}

/** Names of the parts in their order; empty lines and # comments are skipped. */
export function partNames(src = SRC) {
  return lines(readFileSync(join(src, 'parts.txt'), 'utf8'))
    .map(line => line.trim()).filter(line => line && !line.startsWith('#'));
}

export const readParts = (src = SRC) =>
  partNames(src).map(name => readSource(name, readFileSync(join(src, name), 'utf8')));

export const joinParts = parts => parts.map(part => part.body).join('');

/** Where a part begins: its first lines, as many as it takes to be unique. */
function findStart(all, at, first) {
  let found = at.get(first[0]) || [];
  for (let n = 1; found.length > 1 && n < first.length; n++) found = found.filter(i => all[i + n] === first[n]);
  return found;
}

/** Cut the card where the parts begin: the new bodies, in the same order. */
export function splitCard(card, parts) {
  const all = lines(card);
  const at = new Map();
  all.forEach((line, i) => { if (at.has(line)) at.get(line).push(i); else at.set(line, [i]); });
  const problems = [];
  const starts = parts.map(({ name, body }, i) => {
    if (!i) return 0;
    const first = lines(body).slice(0, 10);
    const found = findStart(all, at, first);
    if (found.length !== 1) {
      problems.push(`${name}: ${found.length ? 'more than one place' : 'no place'} in the card begins with ${JSON.stringify(first.slice(0, 2).join(''))}`);
    }
    return found[0];
  });
  if (!problems.length) {
    starts.forEach((start, i) => {
      if (i && start <= starts[i - 1]) problems.push(`${parts[i].name}: now starts before ${parts[i - 1].name}`);
    });
  }
  if (problems.length) {
    throw new Error(`Cannot split the card:\n  ${problems.join('\n  ')}\n`
      + 'Copy the new first lines into the part (or correct parts.txt), then run split again.');
  }
  return parts.map((_, i) => all.slice(starts[i], starts[i + 1]).join(''));
}

/** The source again: a body from the card with the imports and exports of its part. */
export function writeSource(part, body = part.body) {
  const wanted = new Set(part.exports.map(({ name }) => name));
  const text = lines(body).map(line => {
    const name = EXPORT.exec(`export ${line}`)?.[2];
    return wanted.delete(name) ? `export ${line}` : line;
  });
  if (wanted.size) {
    throw new Error(`${part.name}: no longer in the card, but exported: ${[...wanted].join(', ')}\n`
      + 'Remove export from it in the part, then run split again.');
  }
  return part.head + text.join('');
}

/** Wrong forms, missing, superfluous and doubled names, each with file and line. */
export function findNameProblems(parts) {
  const problems = [];
  let list;
  const starts = [];
  let line = 1;
  for (const part of parts) { starts.push(line); line += count(part.body); }
  const place = cardLine => {
    let i = starts.length - 1;
    while (i && starts[i] > cardLine) i -= 1;
    return { part: parts[i], where: `${parts[i].name}:${cardLine - starts[i] + 1 + count(parts[i].head)}` };
  };
  let defined;
  try {
    list = tokens(joinParts(parts));
    defined = definitions(list);
  } catch (error) {
    const cardLine = Number(/^line (\d+): /.exec(error.message)?.[1]);
    if (!cardLine) throw error;
    return [`${place(cardLine).where}: ${error.message.replace(/^line \d+: /, '')}`];
  }

  const home = new Map();
  for (const { name, line: at } of defined) {
    const { part, where } = place(at);
    if (home.has(name)) problems.push(`${where}: ${name} is already defined in ${home.get(name).where}`);
    else home.set(name, { part, where });
  }

  const modules = new Map(parts.map(part => [part.name, part]));
  for (const part of parts) {
    for (const { name, line: at } of part.exports) {
      if (home.get(name)?.part !== part) problems.push(`${part.name}:${at + count(part.head)}: export ${name} is not at the top level`);
    }
    const seen = new Set();
    for (const { names, from, line: at } of part.imports) {
      const source = modules.get(from);
      if (!source) problems.push(`${part.name}:${at}: ${from} is not listed in parts.txt`);
      if (source === part) problems.push(`${part.name}:${at}: imports from itself`);
      for (const name of names) {
        if (seen.has(name)) problems.push(`${part.name}:${at}: ${name} is imported twice`);
        seen.add(name);
        if (source && !source.exports.some(entry => entry.name === name)) problems.push(`${part.name}:${at}: ${from} does not export ${name}`);
      }
    }
  }

  const used = new Map(parts.map(part => [part, new Set()]));
  list.forEach((token, i) => {
    if (token.type !== 'word') return;
    if (['import', 'export'].includes(token.text) && isName(list, i) && !(token.text === 'import' && list[i + 1]?.text === '(')) {
      problems.push(`${place(token.line).where}: this form of ${token.text} is not supported, see docs/CARD_SOURCES.md`);
      return;
    }
    const source = home.get(token.text);
    if (!source || !isName(list, i)) return;
    const { part, where } = place(token.line);
    if (source.part === part) return;
    const names = used.get(part);
    if (names.has(token.text)) return;
    names.add(token.text);
    if (!part.imports.length && !part.exports.length) return; // not a module yet
    if (!part.imports.some(entry => entry.names.includes(token.text))) {
      problems.push(`${where}: ${token.text} from ${source.part.name} is not imported`);
    }
  });
  for (const part of parts) {
    for (const { names, line: at } of part.imports) {
      for (const name of names) if (!used.get(part).has(name)) problems.push(`${part.name}:${at}: ${name} is imported but not used`);
    }
  }
  return problems;
}

/** Everything that keeps the sources and the card from being the same thing. */
export function findProblems(card, parts, files) {
  const problems = [];
  const names = parts.map(({ name }) => name);
  names.forEach((name, i) => { if (names.indexOf(name) !== i) problems.push(`${name} is listed twice in parts.txt`); });
  for (const file of files) if (!names.includes(file)) problems.push(`${file} is not listed in parts.txt`);
  problems.push(...findNameProblems(parts));
  const built = joinParts(parts);
  if (built !== card) {
    const [a, b] = [lines(built), lines(card)];
    let line = a.findIndex((text, i) => text !== b[i]);
    if (line < 0) line = a.length;
    let rest = line;
    const part = parts.find(({ body }) => (rest -= count(body)) < 0) || parts.at(-1);
    problems.push(`The card and its sources differ, first in ${part.name} (line ${line + 1} of the card)`);
  } else {
    try {
      splitCard(card, parts).forEach((body, i) => {
        if (body !== parts[i].body) problems.push(`${parts[i].name} would be cut differently`);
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
    const problems = findNameProblems(parts);
    if (problems.length) throw new Error(`${problems.join('\n')}\nThe card was not changed.`);
    writeFileSync(CARD, joinParts(parts));
    console.log(`Built the card from ${parts.length} parts.`);
  } else if (command === 'split') {
    const bodies = splitCard(readFileSync(CARD, 'utf8'), parts);
    const changed = parts.map((part, i) => [part, bodies[i]]).filter(([part, body]) => body !== part.body)
      .map(([part, body]) => [part.name, writeSource(part, body)]);
    for (const [name, text] of changed) writeFileSync(join(SRC, name), text);
    console.log(changed.length ? `Updated: ${changed.map(([name]) => name).join(', ')}` : 'Nothing to update.');
    const problems = findNameProblems(readParts());
    if (problems.length) throw new Error(`${problems.join('\n')}\nThe parts are written. Correct these lines, then run check.`);
  } else if (command === 'check') {
    const problems = findProblems(readFileSync(CARD, 'utf8'), parts, sourceFiles());
    if (problems.length) throw new Error(`${problems.join('\n')}\nChanged a source? Run build. Changed the card? Run split.`);
    console.log(`Card and sources match (${parts.length} parts, ${parts.filter(part => part.imports.length || part.exports.length).length} modules).`);
  } else {
    throw new Error('Usage: node frontend/card.mjs build | split | check');
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try { main(process.argv[2]); } catch (error) { console.error(error.message); process.exitCode = 1; }
}
