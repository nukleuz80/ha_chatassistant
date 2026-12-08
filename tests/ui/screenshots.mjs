import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import pixelmatch from 'pixelmatch';
import { PNG } from 'pngjs';

const baselineDir = join(import.meta.dirname, 'baseline');
const artifactDir = join(import.meta.dirname, 'artifacts', `run-${Date.now()}-${process.pid}`);
const maxChangedFraction = 0.001;

export async function capture(page) {
  await page.mouse.move(0, 0);
  await page.evaluate(async () => {
    // Keep the frame stable even for components without reduced-motion styles.
    const sheet = new CSSStyleSheet();
    sheet.replaceSync('* { animation: none !important; transition: none !important; caret-color: transparent !important; }');
    const roots = [document, ...Array.from(
      document.querySelectorAll('chatassistant-card, chatassistant-dock'), (el) => el.shadowRoot,
    )];
    for (const root of roots) {
      if (root) root.adoptedStyleSheets.push(sheet);
    }

    await document.fonts.ready;
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
  return page.screenshot({ type: 'png' });
}

export async function compare(name, screenshot) {
  const baselinePath = join(baselineDir, `${name}.png`);
  const saveActual = async () => {
    await mkdir(artifactDir, { recursive: true });
    const path = join(artifactDir, `${name}-actual.png`);
    await writeFile(path, screenshot);
    return path;
  };

  let baseline;
  try {
    baseline = PNG.sync.read(await readFile(baselinePath));
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    assert.fail(`Referenzbild fehlt: ${baselinePath}\nAktuelles Bild: ${await saveActual()}`);
  }

  const actual = PNG.sync.read(Buffer.from(screenshot));
  if (actual.width !== baseline.width || actual.height !== baseline.height) {
    assert.fail(
      `Bildgröße ${actual.width}×${actual.height}, erwartet ${baseline.width}×${baseline.height}.\n`
      + `Aktuelles Bild: ${await saveActual()}`,
    );
  }

  const { width, height } = baseline;
  const diff = new PNG({ width, height });
  const changed = pixelmatch(baseline.data, actual.data, diff.data, width, height, { threshold: 0.1 });
  const fraction = changed / (width * height);
  if (fraction <= maxChangedFraction) return;

  const actualPath = await saveActual();
  const diffPath = join(artifactDir, `${name}-diff.png`);
  await writeFile(diffPath, PNG.sync.write(diff));
  assert.fail(
    `${changed} Pixel weichen ab (${(100 * fraction).toFixed(3)} %, erlaubt ${100 * maxChangedFraction} %).\n`
    + `Referenz: ${baselinePath}\nAktuelles Bild: ${actualPath}\nDifferenzbild: ${diffPath}`,
  );
}

export async function writeBaselines(screenshots) {
  await mkdir(baselineDir, { recursive: true });
  for (const [name, screenshot] of screenshots) {
    await writeFile(join(baselineDir, `${name}.png`), screenshot);
  }
}
