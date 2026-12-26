// The 3D night scenes in a real browser: every shader compiles, the world moves, the flat
// picture takes over without WebGL, and stopping gives the 3D picture back.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import test from 'node:test';
import puppeteer from 'puppeteer';

const folder = new URL('../../custom_components/chatassistant/cards/babyphone/', import.meta.url);

test('the 3D night scenes draw, move, fall back and clean up', { timeout: 110000 }, async t => {
  const server = createServer(async (request, response) => {
    const name = /^\/(scenes|dreams)\.mjs/.exec(request.url)?.[1];
    response.setHeader('Content-Type', name ? 'text/javascript' : 'text/html');
    // Without a graphics chip, the browser of the test has to use the processor.
    response.end(name
      ? (await readFile(new URL(`${name}.mjs`, folder), 'utf8')).replace(', failIfMajorPerformanceCaveat: true', '')
      : '<!doctype html><canvas id="c" style="width:240px;height:160px"></canvas>');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await puppeteer.launch({ headless: 'shell', args: [
    '--use-angle=swiftshader', '--enable-unsafe-swiftshader', ...(process.env.CA_UI_NO_SANDBOX ? ['--no-sandbox'] : []),
  ] });
  t.after(async () => { await browser.close(); server.close(); });
  const page = await browser.newPage(), errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const result = await page.evaluate(async () => {
    const { scenes, play } = await import('/scenes.mjs?v=1');
    const worlds = await import('/dreams.mjs?v=1');
    const colors = canvas => {
      const c = document.createElement('canvas').getContext('2d');
      c.canvas.width = 60;
      c.canvas.height = 40;
      c.drawImage(canvas, 0, 0, 60, 40);
      return [...c.getImageData(0, 0, 60, 40).data];
    };
    const found = {};
    for (const [name, { world }] of Object.entries(scenes)) {
      if (!world) continue;
      const { draw, end } = worlds[world]();
      const [first, later] = [24, 60].map(time => colors(draw(240, 160, time)));
      const tall = draw(160, 240, 24);
      found[name] = {
        bright: first.filter((v, i) => i % 4 < 3 && v > 60).length,
        average: first.reduce((sum, v, i) => sum + (i % 4 < 3 ? v : 0), 0) / (first.length * 0.75),
        moved: first.filter((v, i) => Math.abs(v - later[i]) > 12).length,
        tall: [tall.width, tall.height],
      };
      end();
      await new Promise(resolve => setTimeout(resolve, 100));
      found[name].lost = draw(240, 160, 25);
    }
    // Without WebGL the flat picture appears, and nothing throws.
    const canvas = document.querySelector('#c'), original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...rest) { return type === 'webgl2' ? null : original.call(this, type, ...rest); };
    const stop = play(canvas, 'jars');
    await new Promise(resolve => setTimeout(resolve, 400));
    const flat = colors(canvas).filter((v, i) => i % 4 < 3 && v > 60).length;
    stop();
    HTMLCanvasElement.prototype.getContext = original;
    return { found, flat };
  });
  // Allowing motion again keeps the 3D picture instead of going back to the flat one.
  const motion = value => page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value }]);
  await motion('reduce');
  await page.evaluate(async () => {
    const { scenes, play } = await import('/scenes.mjs?v=1');
    const flat = scenes.jars.draw;
    window.flat = 0;
    scenes.jars.draw = (...all) => { window.flat++; flat(...all); };
    window.stop = play(document.querySelector('#c'), 'jars');
  });
  await new Promise(resolve => setTimeout(resolve, 6000));
  await page.evaluate(() => { window.flat = 0; });
  await motion('no-preference');
  await new Promise(resolve => setTimeout(resolve, 2500));
  assert.equal(await page.evaluate(() => { window.stop(); return window.flat; }), 0);
  // A device that misses frames even at the coarsest step gives up 3D for the flat picture.
  const weak = await page.evaluate(async () => {
    const { scenes, play } = await import('/scenes.mjs?v=1');
    const getExtension = WebGL2RenderingContext.prototype.getExtension, raf = window.requestAnimationFrame;
    let lost = 0, clock = 0;
    WebGL2RenderingContext.prototype.getExtension = function (name) {
      const found = getExtension.call(this, name);
      if (name !== 'WEBGL_lose_context' || !found) return found;
      return { loseContext: () => { lost++; found.loseContext(); }, restoreContext: () => found.restoreContext() };
    };
    window.requestAnimationFrame = callback => setTimeout(() => callback(clock += 150), 15);
    window.flat = 0;
    const stop = play(document.querySelector('#c'), 'jars');
    for (let i = 0; i < 100 && !lost; i++) await new Promise(resolve => setTimeout(resolve, 100));
    window.flat = 0;
    await new Promise(resolve => setTimeout(resolve, 300));
    const result = { lost, flat: window.flat };
    stop();
    window.requestAnimationFrame = raf;
    WebGL2RenderingContext.prototype.getExtension = getExtension;
    return result;
  });
  assert.equal(weak.lost, 1, '3D is given up once');
  assert.ok(weak.flat > 3, `the flat picture takes over: ${weak.flat}`);
  assert.deepEqual(errors, []);
  assert.ok(Object.keys(result.found).length >= 3);
  for (const [name, world] of Object.entries(result.found)) {
    assert.ok(world.bright > 200, `${name} is not empty: ${JSON.stringify(world)}`);
    assert.ok(world.average < 90, `${name} stays dark: ${world.average}`);
    assert.ok(world.moved > 200, `${name} moves: ${world.moved}`);
    assert.deepEqual(world.tall, [160, 240]);
    assert.equal(world.lost, null, `${name} reports a lost picture`);
  }
  assert.ok(result.flat > 100, `flat picture: ${result.flat}`);
  t.diagnostic(JSON.stringify(result.found));
});
