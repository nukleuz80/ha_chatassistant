// Finds the names a piece of card code defines and uses, without a parser.
//
// It reads the code as words and signs and skips comments, strings, regular
// expressions and the fixed text of templates. That is enough to tell whether
// a name of the card appears in a module. What it cannot see is listed in
// docs/CARD_SOURCES.md.

const WORD = /[\p{ID_Start}$_#][\p{ID_Continue}$\u200c\u200d]*/uy;
const NUMBER = /(?:0[xXbBoO][\da-fA-F_]+|(?:\d[\d_]*)?\.?\d[\d_]*(?:[eE][+-]?\d+)?\.?)n?/y;
const SPACE = /\s+/y;
const REGEX = /\/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\[\n])+\/[a-z]*/y;
const STRING = /'(?:\\[\s\S]|[^'\\\n])*'|"(?:\\[\s\S]|[^"\\\n])*"/y;
const SIGN = /\?\.(?!\d)|\.\.\.|=>|[\s\S]/y;
// After these words a slash starts a regular expression, not a division
const BEFORE_REGEX = new Set(['return', 'typeof', 'case', 'do', 'else', 'in', 'of', 'new', 'delete', 'void', 'throw', 'await', 'yield', 'instanceof']);

/** Words and signs of the code: { type, text, line, depth }; lines start at 1. */
export function tokens(code) {
  const out = [];
  const open = [];
  let at = 0;
  let line = 1;
  const fail = what => { throw new SyntaxError(`line ${line}: ${what}`); };
  const take = pattern => {
    pattern.lastIndex = at;
    const text = pattern.exec(code)?.[0];
    if (!text) return '';
    at += text.length;
    return text;
  };
  const count = text => { for (const c of text) if (c === '\n') line += 1; };
  const push = (type, text) => { out.push({ type, text, line, depth: open.length }); count(text); };

  // The fixed text of a template up to its end or the next ${
  const template = () => {
    for (;;) {
      const c = code[at];
      if (c === undefined) fail('template without an end');
      if (c === '\\') { count(code.slice(at, at + 2)); at += 2; continue; }
      at += 1;
      if (c === '\n') line += 1;
      if (c === '`') { out.push({ type: 'string', text: '`', line, depth: open.length }); return; }
      if (c === '$' && code[at] === '{') { at += 1; out.push({ type: 'sign', text: '${', line, depth: open.length }); open.push('${'); return; }
    }
  };

  while (at < code.length) {
    const c = code[at];
    const next = code[at + 1];
    if (/\s/.test(c)) { count(take(SPACE)); continue; }
    if (c === '/' && next === '/') { at = code.indexOf('\n', at); if (at < 0) break; continue; }
    if (c === '/' && next === '*') {
      const end = code.indexOf('*/', at + 2);
      if (end < 0) fail('comment without an end');
      count(code.slice(at, end)); at = end + 2; continue;
    }
    if (c === '`') { at += 1; template(); continue; }
    if (c === "'" || c === '"') { push('string', take(STRING) || fail('string without an end')); continue; }
    if (/\d/.test(c) || (c === '.' && /\d/.test(next))) { push('number', take(NUMBER)); continue; }
    const word = take(WORD);
    if (word) { push('word', word); continue; }
    if (c === '/') {
      const last = out.at(-1);
      const value = last && (last.type === 'number' || last.type === 'string' || last.type === 'regex'
        || (last.type === 'word' ? !BEFORE_REGEX.has(last.text) || out.at(-2)?.text === '.' : [')', ']', '}'].includes(last.text)));
      if (!value) { push('regex', take(REGEX) || fail('regular expression without an end')); continue; }
    }
    if (c === '}' && open.at(-1) === '${') { open.pop(); at += 1; template(); continue; }
    if ('}])'.includes(c)) {
      if (open.pop() !== { '}': '{', ']': '[', ')': '(' }[c]) fail(`${c} without its beginning`);
    }
    push('sign', take(SIGN));
    if ('{[('.includes(c)) open.push(c);
  }
  if (open.length) fail(`${open.at(-1)} without an end`);
  return out;
}

/** Names defined at the top level: [{ name, line }]. */
export function definitions(list) {
  const found = [];
  list.forEach((token, i) => {
    if (token.depth || token.type !== 'word') return;
    const next = list[i + 1];
    if (['const', 'let', 'var'].includes(token.text)) {
      // One name per statement; a list or a pattern would hide names from this check
      if (next?.type !== 'word') throw new SyntaxError(`line ${token.line}: only "${token.text} name = …" is supported at the top level`);
      let j = i + 2;
      while (j < list.length && !(list[j].depth === 0 && [';', ','].includes(list[j].text))) j += 1;
      if (list[j]?.text === ',') throw new SyntaxError(`line ${token.line}: define one name per statement at the top level`);
      found.push({ name: next.text, line: token.line });
    } else if (['function', 'class'].includes(token.text) && list[i - 1]?.text !== '=' && next) {
      const name = next.text === '*' ? list[i + 2] : next;
      if (name.type === 'word') found.push({ name: name.text, line: token.line });
    }
  });
  return found;
}

/** Is this word a name of its own, not a property or the key of an object? */
export function isName(list, i) {
  const token = list[i];
  if (token.type !== 'word') return false;
  const before = list[i - 1]?.text;
  if (before === '.' || before === '?.') return false;
  return !(list[i + 1]?.text === ':' && ['{', ','].includes(before));
}
