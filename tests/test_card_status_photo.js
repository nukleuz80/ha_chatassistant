// Status photos must fit through proxies that allow 1 MB per upload
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');

const source = readFileSync(
  join(__dirname, '../custom_components/chatassistant/cards/chatassistant-card.js'), 'utf8',
);
const start = source.indexOf('const CA_STATUS_PHOTO_MAX');
const code = source.slice(start, source.indexOf('// Safe storage utilities', start));

function load(sizes) {
  const sides = [];
  const context = {
    caImageToJpeg: async (_file, side) => { sides.push(side); return `data:image/jpeg;base64,${side}`; },
    caBase64ToBlob: (data, type) => ({ type, size: sizes[data] }),
  };
  runInNewContext(`${code}\nthis.caStatusPhoto = caStatusPhoto;`, context);
  return { photo: context.caStatusPhoto, sides };
}

test('small photos stay as they are', async () => {
  const { photo, sides } = load({});
  const file = { size: 900 * 1024 };
  assert.equal(await photo(file), file);
  assert.deepEqual(sides, []);
});

test('large photos shrink until they fit', async () => {
  const { photo, sides } = load({ 1920: 2e6, 1600: 1e6, 1280: 5e5 });
  const result = await photo({ size: 5e6 });
  assert.equal(result.size, 5e5);
  assert.equal(result.type, 'image/jpeg');
  assert.deepEqual(sides, [1920, 1600, 1280]);
});

test('an unreadable photo is reported', async () => {
  const context = { caImageToJpeg: async () => { throw new Error('unreadable'); } };
  runInNewContext(`${code}\nthis.caStatusPhoto = caStatusPhoto;`, context);
  await assert.rejects(context.caStatusPhoto({ size: 5e6 }));
});
