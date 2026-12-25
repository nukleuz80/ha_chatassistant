# Working on the card sources

Home Assistant loads one file, `custom_components/chatassistant/cards/chatassistant-card.js`. It stays in the repository, so that installing never needs a build. Its sources are the parts in `frontend/src/`. `frontend/src/parts.txt` lists them in the order in which they are joined, byte for byte.

You need Node 22 or newer and no packages:

```
node frontend/card.mjs build   # sources -> card
node frontend/card.mjs split   # card -> sources
node frontend/card.mjs check   # do both match?
```

`tests/test_card_sources.js` runs the same check with the other Node tests. If it fails, only one of the two was changed.

## Which one do I edit?

Either. Commit the card and the sources together.

- **Edited a part:** run `build`.
- **Edited the card:** run `split`. It writes only the parts that changed.

Do not edit both before running one of them. `build` overwrites the card, `split` overwrites the parts.

## Taking over fixes from beta

As long as beta has no `frontend/` folder, fixes land there in the card alone. To bring them into the rebuild branch:

1. Start with a clean working tree where `check` passes.
2. `git merge --no-commit origin/beta`. If the card has conflicts, resolve them in the card, not in the parts.
3. `node frontend/card.mjs split`
4. `node frontend/card.mjs check` and the Node tests.
5. Commit the merge with the card and the parts.

`split` finds each part by its first lines. If a fix changed exactly those lines, it stops without writing anything and names the part. Copy the new first lines from the card to the top of that part and run `split` again. New code at a border goes to the part above it. Move it by hand if it belongs elsewhere, then run `check`.

## Adding, moving or renaming a part

Change the files and `parts.txt`, then run `check`. The order in `parts.txt` is the order of execution. A part must begin with lines that exist only once in the card, within its first ten lines.

## Releases

`release_tool.py bump` writes the version straight into the card, in the header comment and in `CA_VERSION`. Both are in `frontend/src/header.js`. Once a release branch contains `frontend/`:

- After `bump`, run `node frontend/card.mjs split` and commit `header.js` with the card. Without this step the Node tests fail, so it cannot be forgotten unnoticed.
- Better in the long run: `bump` runs `split` itself, and `check` also calls `node frontend/card.mjs check`.
- `release.yml` and the ZIP stay as they are. Only `custom_components/chatassistant` is packed, so `frontend/` is not part of an installation.
