# Working on the card sources

Home Assistant loads one file, `custom_components/chatassistant/cards/chatassistant-card.js`. It stays in the repository, so that installing never needs a build. Its sources are the parts in `frontend/src/`. `frontend/src/parts.txt` lists them in the order in which they are joined. Only import lines and the word `export` are left out, everything else stays byte for byte.

You need Node 22 or newer and no packages:

```
node frontend/card.mjs build   # sources -> card
node frontend/card.mjs split   # card -> sources
node frontend/card.mjs check   # do both match, are all imports there?
```

`tests/test_card_sources.js` runs the same check with the other Node tests. If it fails, only one of the two was changed or an import is wrong. The message names the file and mostly the line.

## Which one do I edit?

Either. Commit the card and the sources together.

- **Edited a part:** run `build`.
- **Edited the card:** run `split`. It writes only the parts that changed.

Do not edit both before running one of them. `build` overwrites the card, `split` overwrites the parts.

## Modules

A part that uses `import` or `export` is a module. Node can load it on its own, so tests import it directly, see `tests/test_card_modules.js`. The other parts are still plain pieces of the card.

In the card all names share one scope. That is why the script can simply leave out the import lines, and why every name exists only once in the whole card. Only two forms are allowed:

```js
import { caT, caFmt } from './i18n.js';
import { caEscape } from './escape.js';

export const CA_EXAMPLE = 1;
export function caExample() {}
```

- Imports are the first lines of the file, one line per file, followed by one empty line. Paths are relative and end in `.js`.
- `export` stands at the beginning of the line, before `const`, `let`, `function`, `async function` or `class`.
- No `default`, no `as`, no `*`, no lists after `export`, no packages. `build` stops at anything else and does not touch the card.
- At the top level, define one name per `const` or `let`, without a pattern such as `const { a } = …`.
- `await import('…')` inside a function is not affected.

A module may only import from modules. The order in the card still comes from `parts.txt`, not from the imports. So code that runs while the file loads may only use names from parts further up. Functions that are called later do not have this limit.

### What the check finds, and what it does not

It knows every name defined at the top level of any part. It finds such a name when a module uses it without importing it, imports that are not used or not exported by the other file, and names defined twice.

It is not a full JavaScript parser and does not find:

- **Names that no part defines:** a typo in a function name, or a browser function that does not exist. Only running the code shows that.
- **Missing imports in parts that are not modules yet.** They are not checked.
- **A wrong order.** If code uses a later part while the card loads, only loading the card shows it.
- **Assignments to an imported name.** That works in the card, but not when Node loads the module.
- **Names in text,** such as `window['caExample']`.

It can also be too strict. A local variable, a parameter, a method or a class field with the same name as something in another part counts as a use of it. Then choose another name. A regular expression directly after `)` is read as a division. The card has no such place today; if the check reports something odd there, put the expression into a constant.

### Classes in several files

A large class is spread over several files and joined with `caMixin` (`core/mixin.js`), for example `CaBabyphone` in `babyphone/index.js`. The first part has the constructor and the fields. The other parts have only methods, getters and setters, no fields, nothing `static` and no `extends`. A name may exist only once in the whole class, otherwise the card stops while loading with a message that names the part and the method. A new class of this kind also gets a line in `JOINED` in `tests/test_card_mixin.js`.

## Taking over fixes from beta

As long as beta has no `frontend/` folder, fixes land there in the card alone. To bring them into the rebuild branch:

1. Start with a clean working tree where `check` passes.
2. `git merge --no-commit origin/beta`. If the card has conflicts, resolve them in the card, not in the parts.
3. `node frontend/card.mjs split`
4. `node frontend/card.mjs check` and the Node tests.
5. Commit the merge with the card and the parts.

`split` puts imports and `export` back in. If a fix uses another name from a different part, `split` writes the parts and then names the missing import. Add it and run `check`. If a fix removed or renamed something that was exported, `split` stops before writing.

`split` finds each part by its first lines. If a fix changed exactly those lines, it stops without writing anything and names the part. Copy the new first lines from the card to the top of that part and run `split` again. New code at a border goes to the part above it. Move it by hand if it belongs elsewhere, then run `check`.

## Adding, moving or renaming a part

Change the files and `parts.txt`, then run `check`. The order in `parts.txt` is the order of execution. A part must begin with lines that exist only once in the card, within its first ten lines.

## Releases

`release_tool.py bump` writes the version straight into the card, in the header comment and in `CA_VERSION`. Both are in `frontend/src/header.js`. Once a release branch contains `frontend/`:

- After `bump`, run `node frontend/card.mjs split` and commit `header.js` with the card. Without this step the Node tests fail, so it cannot be forgotten unnoticed.
- Better in the long run: `bump` runs `split` itself, and `check` also calls `node frontend/card.mjs check`.
- `release.yml` and the ZIP stay as they are. Only `custom_components/chatassistant` is packed, so `frontend/` is not part of an installation.
