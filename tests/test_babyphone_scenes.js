import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const scenesSource = (await readFile(new URL('../custom_components/chatassistant/cards/babyphone/scenes.mjs', import.meta.url), 'utf8'))
  .replace('const scenes = Object.assign', 'export const scenes = Object.assign');
const { scenes } = await import(`data:text/javascript;base64,${Buffer.from(scenesSource).toString('base64')}`);

function makeMockCanvas(w, h) {
  const ops = [];
  const gradient = () => ({ addColorStop() {} });
  const ctx = {
    canvas: { width: w, height: h },
    globalAlpha: 1,
    fillStyle: '',
    strokeStyle: '',
    lineWidth: 1,
    lineCap: 'butt',
    save() {},
    restore() {},
    translate() {},
    rotate() {},
    scale() {},
    beginPath() {},
    closePath() {},
    clip() {},
    fill() { ops.push({ op: 'fill', style: String(this.fillStyle), alpha: this.globalAlpha }); },
    stroke() { ops.push({ op: 'stroke', style: String(this.strokeStyle), alpha: this.globalAlpha }); },
    rect() {},
    roundRect() {},
    fillRect() {},
    strokeRect() {},
    setLineDash() {},
    drawImage() {},
    moveTo(x, y) { ops.push({ op: 'moveTo', x, y, alpha: this.globalAlpha }); },
    lineTo() {},
    quadraticCurveTo() {},
    bezierCurveTo() {},
    arc() {},
    ellipse() {},
    createLinearGradient: gradient,
    createRadialGradient: gradient,
  };
  return { ctx, ops };
}

globalThis.document ??= {
  createElement() {
    const { ctx } = makeMockCanvas(100, 100);
    return { width: 100, height: 100, getContext: () => ctx };
  },
};

test('porthole surprise ray moves left -> center -> right at 74, 77, 80 s without vanishing at peak', () => {
  const w = 900, h = 420, u = Math.min(w, h) / 100;
  const rayXAt = t => {
    const { ctx, ops } = makeMockCanvas(w, h);
    scenes.porthole.draw(ctx, w, h, u, t);
    const rayFillIdx = ops.findIndex(o => o.op === 'fill' && o.style === '#185468');
    if (rayFillIdx === -1) return null;
    const move = ops.slice(0, rayFillIdx).reverse().find(o => o.op === 'moveTo');
    return { x: move.x, alpha: ops[rayFillIdx].alpha };
  };

  assert.equal(rayXAt(60), null, 'no ray outside surprise window');
  const s74 = rayXAt(74);
  const s77 = rayXAt(77);
  const s80 = rayXAt(80);
  assert.ok(s74 && s77 && s80, 'ray must be drawn at 74, 77 and 80 s');
  assert.ok(s77.alpha > 0.8, `ray should be clearly visible at peak 77 s (alpha=${s77.alpha})`);
  assert.ok(s74.x < s77.x && s77.x < s80.x, `ray must move monotonically left->center->right (${s74.x} < ${s77.x} < ${s80.x})`);
});

test('burrow and hotspring surprises are active at 77 s and absent at 60 s', () => {
  const w = 900, h = 420, u = Math.min(w, h) / 100;
  for (const name of ['burrow', 'hotspring']) {
    const { ctx: c60, ops: ops60 } = makeMockCanvas(w, h);
    const { ctx: c77, ops: ops77 } = makeMockCanvas(w, h);
    scenes[name].draw(c60, w, h, u, 60);
    scenes[name].draw(c77, w, h, u, 77);
    assert.ok(ops77.length > ops60.length, `${name} should draw surprise elements at 77 s vs 60 s`);
  }
});
