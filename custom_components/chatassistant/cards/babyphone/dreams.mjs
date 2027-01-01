// Small worlds in real 3D for the baby monitor screensaver: islands() floats above a sea of
// clouds, jars() keeps dreams in glasses and lets one out now and then, cave() shows a
// Stone Age family asleep by the fire, reef() lets turtles sleep under jellyfish, and
// globe() is a snow globe on a music box whose carousel turns now and then.
// Everything is built and drawn here with WebGL, without image files or libraries.
// Loaded only when such a scene is selected. scenes.mjs paints a flat picture without WebGL.
// y points up. All colors are dim and warm, all motion is slow.

const TAU = Math.PI * 2;
const { sin, cos, tan, abs, floor, min, max, sqrt, hypot, exp, atan2 } = Math;
const mix = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, x) => { const k = max(0, min(1, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
const LONGEST = 1280; // pixels; the picture is soft enough to be scaled up

// Fixed seeds build the same world on every device.
function randomizer(seed) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647;
}

// ── Vectors and column-major matrices ─────────────────────────────────
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => { const l = hypot(...a) || 1; return a.map(v => v / l); };
const ONE = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
function times(a, b) {
  const out = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    out[c * 4 + r] = a[r] * b[c * 4] + a[r + 4] * b[c * 4 + 1] + a[r + 8] * b[c * 4 + 2] + a[r + 12] * b[c * 4 + 3];
  }
  return out;
}
const move = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
const size = (x, y = x, z = x) => [x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0, 0, 0, 0, 1];
const turnX = a => [1, 0, 0, 0, 0, cos(a), sin(a), 0, 0, -sin(a), cos(a), 0, 0, 0, 0, 1];
const turnY = a => [cos(a), 0, -sin(a), 0, 0, 1, 0, 0, sin(a), 0, cos(a), 0, 0, 0, 0, 1];
const turnZ = a => [cos(a), sin(a), 0, 0, -sin(a), cos(a), 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
const chain = (...all) => all.reduce(times);
const apply = (m, [x, y, z]) => [0, 1, 2].map(i => m[i] * x + m[i + 4] * y + m[i + 8] * z + m[i + 12]);
function look(eye, target) {
  const z = unit(sub(eye, target)), x = unit(cross([0, 1, 0], z)), y = cross(z, x);
  const dot = a => -(a[0] * eye[0] + a[1] * eye[1] + a[2] * eye[2]);
  return { view: [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, dot(x), dot(y), dot(z), 1], x, y, z };
}
function perspective(f, aspect, near, far) {
  return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0];
}
const orthographic = (r, far) => [1 / r, 0, 0, 0, 0, 1 / r, 0, 0, 0, 0, -2 / far, 0, 0, 0, -1, 1];

// ── Modelling: every shape is a list of triangles with a color per face ──
const rgb = hex => [16, 8, 0].map(s => ((parseInt(hex, 16) >> s & 255) / 255) ** 2.2);
const C = Object.fromEntries(Object.entries({
  grass: '5f7a4a', moss: '4a6642', meadow: '7d8c52', rock: '7a6470', deep: '4d3f56', clay: '8b6758',
  bark: '6a4a3c', leaf: '4f7350', leafy: '6b8a55', plum: '8a5f7d', rose: 'a8727c', pine: '3d6052',
  wall: 'c9b092', beam: '6b4a3a', roof: '9a4f42', roofy: '7d3f3c', stone: '8d8088', sand: 'b39a74', wool: 'cfc3b4',
  dark: '3a3038', cap: 'b0574a', whale: '56658f', belly: 'b9b3c4', fin: '46547c', cream: 'e0cfae', gold: 'd9a45a',
  lamp: 'ffc27a', petal: 'd6a0b0',
}).map(([name, hex]) => [name, rgb(hex)]));
const shade = (color, k) => color.map(v => v * k);

class Mesh {
  constructor() {
    this.data = [];
    this.matrix = ONE;
    this.random = randomizer(7321);
  }

  place(matrix, build) {
    const before = this.matrix;
    this.matrix = times(before, matrix);
    build();
    this.matrix = before;
  }

  /** One face. glow makes it shine by itself, sway lets the wind move it. */
  face(points, color, { glow = 0, sway = 0, normals } = {}) {
    const p = points.map(point => apply(this.matrix, point));
    const flat = unit(cross(sub(p[1], p[0]), sub(p[2], p[0])));
    for (let i = 2; i < p.length; i++) for (const k of [0, i - 1, i]) {
      const m = this.matrix, n = normals && normals[k];
      const normal = n ? unit([0, 1, 2].map(r => m[r] * n[0] + m[r + 4] * n[1] + m[r + 8] * n[2])) : flat;
      const bend = typeof sway === 'function' ? sway(points[k]) : sway;
      this.data.push(...p[k], ...normal, ...color, glow, bend);
    }
  }

  /** A round shape from [radius, height] rings, from the bottom up. */
  lathe(rings, sides, color, options = {}) {
    const { rough = 0, ...rest } = options;
    const points = rings.map(([r, y]) => Array.from({ length: sides }, (_, i) => {
      const a = i / sides * TAU, k = r * (1 + (this.random() - 0.5) * rough);
      return [cos(a) * k, y + (this.random() - 0.5) * rough * r * 0.6, sin(a) * k];
    }));
    for (let j = 0; j + 1 < rings.length; j++) for (let i = 0; i < sides; i++) {
      const n = (i + 1) % sides;
      const tone = typeof color === 'function' ? color(i, j) : shade(color, 0.9 + this.random() * 0.2);
      const face = [points[j][i], points[j + 1][i], points[j + 1][n], points[j][n]];
      if (rings[j + 1][0] < 0.001) this.face([face[0], face[1], face[3]], tone, rest);
      else if (rings[j][0] < 0.001) this.face([face[0], face[1], face[2]], tone, rest);
      else this.face(face, tone, rest);
    }
  }

  ball(rx, ry, rz, color, options = {}, detail = 5) {
    const rings = Array.from({ length: detail + 1 }, (_, i) => [sin(i / detail * TAU / 2), -cos(i / detail * TAU / 2)]);
    this.place(size(rx, ry, rz), () => this.lathe(rings.map(([r, y]) => [r < 1e-6 ? 0 : r, y]), detail + 4, color, options));
  }

  box(w, h, d, color, options) {
    const [x, z] = [w / 2, d / 2];
    const p = [[-x, 0, -z], [x, 0, -z], [x, 0, z], [-x, 0, z], [-x, h, -z], [x, h, -z], [x, h, z], [-x, h, z]];
    for (const side of [[3, 2, 6, 7], [1, 0, 4, 5], [2, 1, 5, 6], [0, 3, 7, 4], [7, 6, 5, 4], [0, 1, 2, 3]]) {
      this.face(side.map(i => p[i]), color, options);
    }
  }
}

// ── The world ────────────────────────────────────────────────────────
const LAKE = [3.6, 2.4];
const FALL = 0.62; // direction of the stream and the waterfall, as an angle
// The rim of an island: never a circle.
const rim = (r, a, seed) => r * (1 + 0.1 * sin(a * 3 + seed) + 0.06 * sin(a * 5 + seed * 2.3) + 0.035 * sin(a * 11 + seed * 5));

function ground(x, z) {
  const hill = 2.5 * exp(-((x + 4) ** 2 + (z + 3) ** 2) / 15) + 0.9 * exp(-((x - 5) ** 2 + (z + 5) ** 2) / 9);
  const bumps = 0.16 * sin(x * 1.3 + z * 0.7) + 0.13 * sin(z * 1.7 - x * 0.6 + 2);
  const basin = 1 - smooth(1.9, 3.3, hypot((x - LAKE[0]) * 0.85, z - LAKE[1]));
  const along = (x - LAKE[0]) * cos(FALL) + (z - LAKE[1]) * sin(FALL);
  const aside = abs(-(x - LAKE[0]) * sin(FALL) + (z - LAKE[1]) * cos(FALL));
  const bed = along > 0 ? 1 - smooth(0.45, 1.25, aside) : 0;
  return mix(hill + bumps, -0.75, max(basin, bed));
}

function island(mesh, radius, depth, seed, height, tones) {
  const sides = 26 + floor(radius * 3), rings = 4 + floor(radius * 1.1);
  const top = (i, j) => {
    const a = i / sides * TAU, r = rim(radius, a, seed) * (j / rings);
    const x = cos(a) * r, z = sin(a) * r;
    return [x, height(x, z) - smooth(0.86, 1, j / rings) * 0.3, z];
  };
  for (let j = 0; j < rings; j++) for (let i = 0; i < sides; i++) {
    const points = j ? [top(i, j), top(i + 1, j), top(i + 1, j + 1), top(i, j + 1)] : [top(0, 0), top(i + 1, 1), top(i, 1)];
    const low = min(...points.map(p => p[1]));
    const pick = mesh.random();
    const tone = low < -0.5 ? C.sand : pick < 0.25 ? tones[1] : pick > 0.85 ? tones[2] : tones[0];
    mesh.face(points, shade(tone, 0.88 + mesh.random() * 0.24));
  }
  // The rock below: layers of earth and stone, ending in hanging points.
  const levels = 8;
  const below = (i, j) => {
    const n = (i % sides + sides) % sides, a = n / sides * TAU, k = j / levels;
    const edge = top(n, rings);
    if (!j) return edge;
    const wild = 0.5 + 0.5 * sin(n * 12.9898 + j * 4.1 + seed);
    const r = rim(radius, a, seed) * (1 - k ** 1.35) * (0.9 + wild * 0.2) + (j === levels ? 0 : 0.1);
    const y = edge[1] - depth * k ** 0.9 * (0.82 + 0.28 * sin(a * 4 + seed) * (1 - k) + wild * 0.16 * (1 - k));
    return j === levels ? [0, -depth, 0] : [cos(a) * r, y, sin(a) * r];
  };
  for (let j = 0; j < levels; j++) for (let i = 0; i < sides; i++) {
    const tone = j === 0 ? C.clay : j < 3 ? C.rock : C.deep;
    const face = [below(i, j), below(i + 1, j), below(i + 1, j + 1), below(i, j + 1)];
    mesh.face(j === levels - 1 ? face.slice(0, 3) : face, shade(tone, 0.8 + mesh.random() * 0.4));
  }
}

const wind = height => ([, y]) => max(0, y / height) ** 2;
function pine(mesh, h, tone = C.pine) {
  mesh.lathe([[0.12, 0], [0.09, h * 0.35]], 6, C.bark);
  for (let i = 0; i < 4; i++) {
    const y = h * (0.2 + i * 0.19), r = h * (0.27 - i * 0.055);
    mesh.lathe([[r * 0.35, y + 0.02], [r, y], [0, y + h * 0.3]], 9, shade(tone, 1 + i * 0.12), { rough: 0.16, sway: wind(h * 1.6) });
  }
}
function mushroom(mesh, h, color = C.cap) {
  mesh.lathe([[h * 0.16, 0], [h * 0.11, h * 0.6]], 7, C.cream, { glow: 0.12 });
  mesh.lathe([[h * 0.1, h * 0.52], [h * 0.52, h * 0.55], [h * 0.42, h * 0.82], [h * 0.2, h], [0, h * 1.05]], 10, color, { glow: 0.16 });
}
function lampPost(mesh, h) {
  mesh.lathe([[0.06, 0], [0.045, h]], 5, C.dark);
  mesh.place(move(0, h, 0), () => mesh.lathe([[0.1, 0], [0.17, 0.06], [0.17, 0.32], [0, 0.46]], 6, (i, j) => j === 1 ? C.lamp : C.dark, { glow: 0.9 }));
}
function dreamTree(mesh) { // old and crooked, with little lights between the leaves
  let x = 0;
  for (let i = 0; i < 6; i++) {
    mesh.place(chain(move(x, i * 0.62, 0), turnZ(-0.16 + i * 0.05)), () => mesh.lathe([[0.62 - i * 0.075, -0.05], [0.55 - i * 0.075, 0.75]], 8, C.bark, { rough: 0.12 }));
    x += 0.13 - i * 0.02;
  }
  for (const [a, length] of [[0.4, 2], [2.3, 1.8], [4.1, 2.1], [5.3, 1.5]]) {
    mesh.place(chain(move(x, 2.9, 0), turnY(a), turnZ(-0.95)), () => mesh.lathe([[0.2, 0], [0.08, length]], 6, C.bark));
  }
  const crown = [[0.4, 4.7, 0, 1.9], [1.8, 4.1, 0.6, 1.35], [-1.2, 4.2, 0.9, 1.4], [0.2, 4.1, -1.5, 1.4], [0.7, 3.9, 1.7, 1.2], [-0.6, 5.7, -0.3, 1.2], [1.4, 5.4, -0.6, 1.1]];
  crown.forEach(([cx, cy, cz, r], i) => mesh.place(move(cx, cy, cz), () => {
    mesh.ball(r, r * 0.78, r, [C.leaf, C.leafy, C.plum, C.leaf, C.rose, C.plum, C.leafy][i], { rough: 0.2, sway: 0.25 }, 6);
  }));
}
function cottage(mesh) {
  mesh.place(move(0, -0.4, 0), () => mesh.box(3.1, 0.6, 2.3, C.stone));
  mesh.box(2.8, 1.55, 2, C.wall);
  for (const x of [-1.4, 1.4]) for (const z of [-1, 1]) mesh.place(move(x, 0, z), () => mesh.box(0.16, 1.55, 0.16, C.beam));
  mesh.place(move(0, 1.45, 0), () => mesh.box(2.95, 0.14, 2.15, C.beam));
  // Gables, and a roof of overlapping rows of shingles.
  for (const s of [-1, 1]) mesh.face(s > 0 ? [[1.4, 1.55, 1], [1.4, 1.55, -1], [1.4, 2.85, 0]] : [[-1.4, 1.55, -1], [-1.4, 1.55, 1], [-1.4, 2.85, 0]], C.wall);
  for (const s of [-1, 1]) for (let row = 0; row < 5; row++) for (let i = 0; i < 9; i++) {
    const y0 = 3 - row * 0.37, z0 = row * 0.29 * s, x = -1.71 + i * 0.38, drop = 0.07 * mesh.random();
    const p = [[x, y0, z0], [x + 0.38, y0, z0], [x + 0.38, y0 - 0.41 - drop, z0 + 0.34 * s], [x, y0 - 0.41 - drop, z0 + 0.34 * s]].map(([a, b, c]) => [a, b + 0.05, c]);
    mesh.face(s > 0 ? p.reverse() : p, shade(mesh.random() < 0.4 ? C.roofy : C.roof, 0.85 + mesh.random() * 0.3));
  }
  mesh.place(move(0.8, 2.1, -0.45), () => mesh.box(0.42, 1.4, 0.42, C.stone));
  // Door, round window and warm light behind the panes.
  mesh.place(move(-0.55, 0, 1.01), () => mesh.box(0.62, 1.12, 0.08, C.roofy));
  const pane = (x, y, z, turn) => mesh.place(chain(move(x, y, z), turnY(turn)), () => {
    mesh.box(0.66, 0.66, 0.06, C.beam);
    for (const [px, py] of [[-0.14, 0.08], [0.14, 0.08], [-0.14, 0.36], [0.14, 0.36]]) {
      mesh.place(move(px, py, 0.02), () => mesh.box(0.23, 0.23, 0.05, C.lamp, { glow: 1.5 }));
    }
  });
  pane(0.62, 0.5, 1.01, 0);
  pane(1.41, 0.5, 0, TAU / 4);
  pane(-1.41, 0.5, 0, -TAU / 4);
  mesh.place(chain(move(1.42, 2.1, 0), turnZ(-TAU / 4)), () => mesh.lathe([[0.2, 0], [0.2, 0.04], [0, 0.05]], 10, C.lamp, { glow: 1.4 }));
}
function sheep(mesh, tone = 1) {
  mesh.place(move(0, 0.38, 0), () => mesh.ball(0.62, 0.42, 0.44, shade(C.wool, tone), { rough: 0.22 }, 6));
  mesh.place(chain(move(0.62, 0.32, 0.08), turnZ(-0.5)), () => mesh.ball(0.24, 0.17, 0.17, C.dark, {}, 5));
  for (const z of [-0.16, 0.28]) mesh.place(chain(move(0.5, 0.44, z), turnX(z * 3)), () => mesh.ball(0.06, 0.03, 0.14, C.dark, {}, 4));
  mesh.place(move(0.45, 0.56, 0.05), () => mesh.ball(0.18, 0.13, 0.17, shade(C.wool, tone), { rough: 0.2 }, 4));
}
function windmill(mesh) {
  mesh.lathe([[1.15, -0.4], [1.1, 0.2], [0.72, 3.3]], 10, C.wall);
  mesh.lathe([[1.24, 0.12], [1.24, 0.24], [1.05, 0.3]], 10, C.stone);
  mesh.place(move(0, 3.2, 0), () => mesh.lathe([[0.92, 0], [0.8, 0.45], [0, 1.15]], 10, C.roof));
  mesh.place(move(0, 0, 1.02), () => mesh.box(0.55, 1, 0.14, C.roofy));
  mesh.place(chain(move(0, 1.85, 0.86), turnX(-0.13)), () => mesh.box(0.36, 0.42, 0.08, C.lamp, { glow: 1.3 }));
}
function sails(mesh) {
  mesh.place(turnX(TAU / 4), () => mesh.lathe([[0.16, -0.5], [0.16, 0.16], [0, 0.24]], 8, C.beam));
  for (let i = 0; i < 4; i++) mesh.place(turnZ(i * TAU / 4 + 0.3), () => {
    mesh.box(0.1, 2.7, 0.06, C.beam);
    for (let k = 0; k < 5; k++) mesh.place(move(0.3, 0.6 + k * 0.42, 0.02), () => mesh.box(0.5, 0.36, 0.03, shade(C.cream, 0.9 - k * 0.04)));
  });
}
function balloon(mesh) {
  const rings = Array.from({ length: 11 }, (_, i) => { const a = i / 10; return [2 * sin(a * TAU / 2) ** 0.8 * (0.55 + 0.45 * smooth(0, 0.6, a)) + (i === 0 ? 0.42 : 0), a * 4.6]; });
  rings[10][0] = 0;
  mesh.lathe(rings, 16, i => [C.roof, C.cream, C.gold, C.cream][i % 4], { glow: 0.34 });
  mesh.place(move(0, -1.5, 0), () => mesh.lathe([[0.32, 0], [0.42, 0.55]], 8, C.beam));
  for (const [x, z] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) mesh.face([[x * 0.28, -0.95, z * 0.28], [x * 0.31, -0.95, z * 0.28], [x * 0.3, 0.05, z * 0.3]], C.dark);
  mesh.place(move(0, -0.78, 0.05), () => mesh.ball(0.17, 0.2, 0.16, C.clay, {}, 5)); // a bear looks over the edge
  for (const x of [-0.12, 0.12]) mesh.place(move(x, -0.6, 0.05), () => mesh.ball(0.06, 0.06, 0.05, C.clay, {}, 4));
}
function bridge(mesh, from, to) {
  const planks = 22, way = sub(to, from), turn = atan2(-way[2], way[0]);
  const at = k => [from[0] + way[0] * k, from[1] + way[1] * k - sin(k * TAU / 2) * 1.1, from[2] + way[2] * k];
  const side = unit([-way[2], 0, way[0]]);
  for (let i = 0; i <= planks; i++) {
    const p = at(i / planks);
    mesh.place(chain(move(...p), turnY(turn)), () => mesh.box(0.3, 0.07, 1.05, shade(C.beam, 1 + mesh.random() * 0.5)));
  }
  for (const s of [-0.5, 0.5]) for (let i = 0; i < planks; i++) {
    const [a, b] = [at(i / planks), at((i + 1) / planks)].map((p, n) => [p[0] + side[0] * s, p[1] + 0.62 + ((i + n) % 2) * 0.04, p[2] + side[2] * s]);
    mesh.face([a, b, [b[0], b[1] + 0.06, b[2]], [a[0], a[1] + 0.06, a[2]]], C.sand);
    mesh.face([[a[0], a[1] + 0.06, a[2]], [b[0], b[1] + 0.06, b[2]], b, a], C.sand);
    if (i % 3 === 0) mesh.place(move(a[0], a[1] - 0.6, a[2]), () => mesh.box(0.05, 0.64, 0.05, C.beam));
  }
}

const HOMES = [ // the smaller islands: position, radius, depth, seed
  [-19, 1.6, 3, 4.6, 6, 2.1],
  [13.5, 4.4, -11, 3.7, 5, 4.4],
  [10.5, -2.6, 12, 2.5, 3.6, 0.7],
  [-10.5, 5.6, -15, 2.7, 4, 5.9],
];
// The height y at x, z moved over or under every island, so that a whale never swims through one.
function above(x, z, y) {
  for (const [ix, iy, iz, r, d] of [[0, 0, 0, 10, 9.5], ...HOMES]) {
    const near = smooth(r + 8, r + 3, hypot(x - ix, z - iz)), top = iy + 8.5, bottom = iy - d - 2.5;
    if (near > 0 && y > bottom && y < top) y = mix(y, y > (top + bottom) / 2 ? top : bottom, near);
  }
  return y;
}
const soft = seed => (x, z) => 0.14 * sin(x * 1.4 + seed) + 0.12 * sin(z * 1.6 - seed) + 0.3 * exp(-(x * x + z * z) / 5);

function world() {
  const mesh = new Mesh(), { random } = mesh;
  island(mesh, 10, 9.5, 1.3, ground, [C.grass, C.moss, C.meadow]);
  HOMES.forEach(([x, y, z, r, d, seed], i) => mesh.place(move(x, y, z), () => {
    island(mesh, r, d, seed, soft(seed), i === 3 ? [C.plum, C.moss, C.rose] : [C.grass, C.meadow, C.moss]);
  }));
  const put = (x, z, scale, turn, build, home) => {
    const [ox, oy, oz, , , seed] = home === undefined ? [0, 0, 0] : HOMES[home];
    const y = home === undefined ? ground(x, z) : soft(seed)(x, z);
    mesh.place(chain(move(ox + x, oy + y - 0.04, oz + z), turnY(turn), size(scale)), build);
  };
  put(-4, -3, 1.12, 0.5, () => dreamTree(mesh));
  put(0.9, -3.4, 1, -0.22, () => cottage(mesh));
  put(-0.6, -1.2, 1, 0, () => lampPost(mesh, 1.5));
  put(-8.2, 1.9, 1, 0, () => lampPost(mesh, 1.5));
  for (const [x, z, h] of [[5.2, -5.4, 3.2], [6.4, -4.2, 2.5], [4, -6.6, 2.7], [7.4, -2.6, 2.1], [-0.4, -7, 2.8], [-1.8, -7.4, 2.1], [-7.6, -2.8, 2.2], [7.9, 0, 1.7]]) {
    put(x, z, 1, h * 5, () => pine(mesh, h));
  }
  for (const [x, z, turn, tone] of [[-4.6, 4.2, 0.4, 1], [-3.1, 5.4, 2.6, 0.9], [-5.9, 5.3, -0.9, 0.95]]) put(x, z, tone, turn, () => sheep(mesh, tone));
  for (const [x, z, h, color] of [[-2.3, 1.9, 0.8], [-1.9, 2.5, 0.5, C.plum], [-6.4, -0.4, 0.7, C.plum], [-6.9, 0.2, 0.45], [0.6, 6, 0.75], [1.1, 6.6, 0.45, C.plum], [8, 3, 0.6]]) {
    put(x, z, 1, h * 9, () => mushroom(mesh, h, color));
  }
  // Stepping stones from the door to the bridge.
  for (let i = 0; i < 17; i++) {
    const k = i / 16, x = mix(0.2, -8.6, k), z = mix(-1.7, 2.3, k) + sin(k * 7) * 0.6;
    put(x, z, 0.8 + random() * 0.4, i, () => mesh.lathe([[0.3, -0.05], [0.3, 0.07], [0, 0.09]], 6, C.stone, { rough: 0.3 }));
  }
  // Reeds and stones at the lake, flowers and grass all over the meadow.
  for (let i = 0; i < 26; i++) {
    const a = 1.2 + random() * 4.6, r = 2.75 + random() * 0.5, x = LAKE[0] + cos(a) * r / 0.85, z = LAKE[1] + sin(a) * r;
    if (i % 3) put(x, z, 1, a, () => mesh.lathe([[0.035, 0], [0, 0.75 + random() * 0.6]], 3, C.leafy, { sway: wind(1.2) }));
    else put(x, z, 1, a, () => mesh.ball(0.2 + random() * 0.2, 0.16, 0.22, C.stone, { rough: 0.3 }, 4));
  }
  for (let i = 0; i < 420; i++) {
    const a = random() * TAU, r = sqrt(random()) * 9, x = cos(a) * r, z = sin(a) * r;
    if (ground(x, z) < -0.15) continue;
    if (i % 5) put(x, z, 1, a, () => { for (const s of [-0.05, 0.05]) mesh.face([[s - 0.04, 0, 0], [s + 0.04, 0, 0], [s * 3, 0.24 + random() * 0.2, 0.05]], C.leafy, { sway: wind(0.6) }); });
    else put(x, z, 1, a, () => {
      mesh.lathe([[0.015, 0], [0.012, 0.26]], 3, C.leafy, { sway: wind(0.6) });
      mesh.place(move(0, 0.26, 0), () => mesh.lathe([[0.02, 0], [0.09, 0.05], [0, 0.09]], 5, [C.petal, C.gold, C.cream][i % 3], { glow: 0.3, sway: 0.15 }));
    });
  }
  put(0, 0, 1, 0.5, () => windmill(mesh), 0);
  put(-2.6, 1.2, 1, 1, () => pine(mesh, 1.9), 0);
  put(-1.7, -2.4, 1, 2, () => pine(mesh, 2.4), 0);
  put(2.4, 1.7, 0.9, 2.5, () => sheep(mesh), 0);
  put(0, -0.3, 0.75, 2, () => dreamTree(mesh), 1);
  put(-1.6, 1.3, 1, 0, () => mushroom(mesh, 0.9), 1);
  put(1.6, 1.4, 1, 0, () => mushroom(mesh, 0.6, C.plum), 1);
  put(0, 0, 1, 1, () => pine(mesh, 2.7), 2);
  put(1, 0.9, 1, 0, () => lampPost(mesh, 1.2), 2);
  for (const [x, z, h] of [[0, 0, 2.5], [-0.9, 0.5, 1.6], [0.9, -0.3, 1.4], [0.2, 1.3, 1]]) put(x, z, 1, h, () => mushroom(mesh, h, h > 2 ? C.cap : C.plum), 3);
  bridge(mesh, [-9.4, 0.25, 2.4], [-15.2, 1.75, 3]);
  // Loose rocks float between the islands.
  for (let i = 0; i < 26; i++) {
    const a = random() * TAU, r = 12 + random() * 12;
    mesh.place(chain(move(cos(a) * r, -4 + random() * 7, sin(a) * r), turnX(random() * 6), size(0.15 + random() * 0.3)), () => mesh.ball(1, 0.7, 0.8, C.rock, { rough: 0.45 }, 4));
  }
  return mesh;
}

// The whale swims towards -x. Smooth normals make its back shine.
function whale(calf) {
  const mesh = new Mesh(), rings = 26, sides = 20;
  const radius = k => (k < 0.32 ? sqrt(1 - ((0.32 - k) / 0.32) ** 2.3) : (1 - smooth(0.25, 1.06, k)) * 0.98 + 0.02) * 1.25;
  const point = (i, j) => {
    const k = i / rings, a = j / sides * TAU, r = max(0.001, radius(k));
    return [-3.6 + k * 7.6, cos(a) * r * (cos(a) < 0 ? 0.86 : 0.8) + (k > 0.7 ? (k - 0.7) * 0.9 : 0), sin(a) * r];
  };
  const normal = (i, j) => {
    const [a, b] = [point(max(0, i - 1), j), point(min(rings, i + 1), j)], [c, d] = [point(i, j - 1), point(i, j + 1)];
    return i === 0 ? [-1, 0, 0] : unit(cross(sub(d, c), sub(b, a)));
  };
  for (let i = 0; i < rings; i++) for (let j = 0; j < sides; j++) {
    const corners = [[i, j], [i, j + 1], [i + 1, j + 1], [i + 1, j]], up = cos((j + 0.5) / sides * TAU);
    const color = up < -0.35 && i < 17 ? shade(C.belly, j % 2 ? 0.95 : 0.72) : C.whale;
    mesh.face(corners.map(c => point(...c)), color, { normals: corners.map(c => normal(...c)) });
  }
  for (const s of [-1, 1]) {
    const fin = [[-1.5, -0.35, s * 0.9], [-0.5, -0.4, s * 0.95], [0.4, -0.9, s * 2.7], [-0.25, -0.75, s * 2.5]];
    mesh.face(fin, C.fin, { sway: ([, , z]) => abs(z) > 1 ? 1 : 0 });
    mesh.face([...fin].reverse(), C.fin, { sway: ([, , z]) => abs(z) > 1 ? 1 : 0 });
    const fluke = [[3.7, 0.24, 0], [4.35, 0.32, s * 0.75], [5.35, 0.5, s * 1.65], [4.75, 0.36, s * 0.35], [4.6, 0.32, 0]];
    mesh.face(fluke, C.fin);
    mesh.face([...fluke].reverse(), C.fin);
    // Closed, smiling eyes and a line of little stars along the side.
    for (let i = 0; i < 5; i++) {
      const a = i / 4 * TAU / 2, x = -2.35 - cos(a) * 0.17, y = -0.12 - sin(a) * 0.1;
      mesh.place(move(x, y, s * (1.075 + (x + 2.5) * 0.18)), () => mesh.ball(0.045, 0.03, 0.04, C.dark, {}, 3));
    }
    for (let i = 0; i < (calf ? 6 : 13); i++) {
      const k = 0.3 + i * 0.047, r = radius(k), a = 0.95 + sin(i * 2.4) * 0.3;
      mesh.place(move(-3.6 + k * 7.6, cos(a) * r * 0.82 + (k > 0.7 ? (k - 0.7) * 0.9 : 0), s * sin(a) * r * 1.01), () => mesh.ball(0.05, 0.05, 0.03, C.lamp, { glow: 1.2 }, 3));
    }
  }
  return mesh;
}

// Water: the lake with its stream, and the waterfall. The color holds the flow: [along, aside, fall].
function water() {
  const mesh = new Mesh(), sides = 30;
  const flow = ([x, , z]) => [(x - LAKE[0]) * cos(FALL) + (z - LAKE[1]) * sin(FALL), -(x - LAKE[0]) * sin(FALL) + (z - LAKE[1]) * cos(FALL)];
  const quad = (points, fall) => points.length === 4 ? [[0, 1, 2], [0, 2, 3]].forEach(t => tri(t.map(i => points[i]), fall)) : tri(points, fall);
  const tri = (points, fall) => { for (const p of points) mesh.data.push(...p, 0, 1, 0, ...flow(p), fall, 0, 0); };
  for (let i = 0; i < sides; i++) {
    const at = n => [LAKE[0] + cos(n / sides * TAU) * 3.35 / 0.85, -0.22, LAKE[1] + sin(n / sides * TAU) * 3.35];
    quad([[LAKE[0], -0.22, LAKE[1]], at(i + 1), at(i)], 0);
  }
  const point = (d, s, y) => [LAKE[0] + cos(FALL) * d - sin(FALL) * s, y, LAKE[1] + sin(FALL) * d + cos(FALL) * s];
  // Where the stream leaves the island.
  let edge = 4;
  for (let d = 3; d < 9; d += 0.05) {
    const [x, , z] = point(d, 0, 0);
    if (hypot(x, z) < rim(10, atan2(z, x), 1.3)) edge = d + 0.12;
  }
  for (let d = 2.4; d < edge - 0.01; d += 0.3) {
    const next = min(edge, d + 0.3);
    quad([point(d, -0.95, -0.24), point(d, 0.95, -0.24), point(next, 0.95, -0.24), point(next, -0.95, -0.24)], 0);
  }
  const steps = 18, arc = k => point(edge + sqrt(k) * 1.5, 0, -0.24 - k * k * 7.2 - k * 0.6);
  for (let i = 0; i < steps; i++) for (let j = 0; j < 4; j++) {
    const corner = (n, m) => {
      const k = n / steps, [x, y, z] = arc(k), s = (m / 4 - 0.5) * (1.9 + k * 1.1);
      return [x - sin(FALL) * s, y - abs(s) * 0.05, z + cos(FALL) * s];
    };
    for (const t of [[[i, j], [i, j + 1], [i + 1, j + 1]], [[i, j], [i + 1, j + 1], [i + 1, j]]]) {
      for (const [n, m] of t) mesh.data.push(...corner(n, m), cos(FALL), 0.3, sin(FALL), n / steps, m / 4, 1, 0, 0);
    }
  }
  return { mesh, foot: arc(0.86), lip: arc(0) };
}

// ── Lights that are only points: kind, position, color, size, phase ──
const KIND = { star: 0, firefly: 1, lantern: 2, mist: 3, smoke: 4, halo: 5, dust: 6, shooting: 7, flame: 8, ember: 9 };
function points({ foot, lip }) {
  const data = [], random = randomizer(90210);
  const add = (kind, [x, y, z], color, r, phase = random()) => data.push(x, y, z, ...color, r, phase, KIND[kind]);
  for (let i = 0; i < 1100; i++) {
    const a = random() * TAU, y = random() ** 1.3 * 0.98 + 0.01, r = sqrt(1 - y * y), k = random();
    if (hypot(cos(a) * r + 0.36, y - 0.125, sin(a) * r + 0.92) < 0.08) continue; // the moon
    add('star', [cos(a) * r, y, sin(a) * r], k < 0.2 ? [1, 0.75, 0.55] : k < 0.3 ? [0.8, 0.8, 1] : [1, 0.93, 0.82], 0.7 + random() ** 5 * 2.6);
  }
  add('shooting', [0, 0, 0], [1, 0.9, 0.75], 3, 0);
  for (let i = 0; i < 46; i++) {
    const a = random() * TAU, r = sqrt(random()) * 8.6, x = cos(a) * r, z = sin(a) * r;
    add('firefly', [x, max(-0.1, ground(x, z)) + 0.5 + random() * 1.6, z], [0.95, 0.8, 0.35], 0.3);
  }
  for (let i = 0; i < 12; i++) add('firefly', [-4 + random() * 5 - 2, 6 + random() * 3, -3 + random() * 5 - 2], [1, 0.7, 0.4], 0.36);
  for (let i = 0; i < 34; i++) {
    const a = random() * TAU, r = 15 + random() * 26;
    add('lantern', [cos(a) * r, 0, sin(a) * r], [1, 0.58, 0.26], 0.85 + random() * 0.4);
  }
  for (let i = 0; i < 46; i++) add('mist', [foot[0] + (random() - 0.5) * 2, foot[1] - 0.6, foot[2] + (random() - 0.5) * 2], [0.5, 0.5, 0.62], 2.6 + random() * 2);
  for (let i = 0; i < 6; i++) add('mist', [lip[0], lip[1] - 0.6, lip[2]], [0.4, 0.4, 0.5], 1.2);
  const chimney = apply(chain(move(0.9, ground(0.9, -3.4), -3.4), turnY(-0.22)), [0.8, 3.6, -0.45]);
  for (let i = 0; i < 16; i++) add('smoke', chimney, [0.42, 0.36, 0.42], 1, i / 16);
  for (let i = 0; i < 90; i++) add('dust', [random() * 40 - 20, random() * 14 - 5, random() * 40 - 20], [0.9, 0.72, 0.5], 0.09 + random() * 0.08);
  const lamps = [[-0.6, -1.2, 1.7], [-8.2, 1.9, 1.7]].map(([x, z, h]) => [x, ground(x, z) + h, z]);
  for (const lamp of lamps) add('halo', lamp, [1, 0.62, 0.28], 2.6);
  add('halo', [0.9, ground(0.9, -3.4) + 0.9, -2], [1, 0.58, 0.25], 4.2);
  add('halo', [HOMES[0][0] + 0.4, HOMES[0][1] + 2.2, HOMES[0][2] + 0.9], [1, 0.58, 0.25], 3);
  add('halo', [HOMES[2][0] + 1, HOMES[2][1] + 1.6, HOMES[2][2] + 0.9], [1, 0.62, 0.28], 2.2);
  return { data, lamps };
}

// ── Shaders ───────────────────────────────────────────────────────────
const HEAD = '#version 300 es\nprecision highp float;\nprecision highp sampler2DShadow;\n';
// Colors are calculated in linear light. Everything ends here: dim, warm, without hard bands.
const LIGHT = `
uniform vec3 uEye; uniform float uTime; uniform sampler2D uNoise;
const vec3 MOON = normalize(vec3(-.36, .125, -.92));
const vec3 HORIZON = vec3(.005, .01, .042);
const vec3 ZENITH = vec3(.0008, .002, .015);
float ebb(float a, float b, float x) { return 1. - smoothstep(a, b, x); }
vec3 finish(vec3 c) {
  c = c * (1. + c * .2) / (1. + c * .9);
  c = pow(max(c, 0.), vec3(.4545));
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
  return c + (grain - .5) / 160.;
}
vec3 haze(vec3 c, vec3 world) {
  float far = distance(world, uEye);
  float low = ebb(-8.6, -1.5, world.y);
  float side = pow(max(0., dot(normalize(world - uEye), MOON)), 6.);
  vec3 air = HORIZON * 1.1 + vec3(.06, .044, .04) * side;
  return mix(c, air, clamp(1. - exp(-far * .0062) + low * .93, 0., 1.));
}`;

const SOLID_V = `${HEAD}
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNormal; layout(location=2) in vec3 aColor; layout(location=3) in vec2 aFx;
uniform mat4 uModel, uView, uShadow; uniform float uTime, uSwim;
out vec3 vWorld, vNormal, vColor; out vec4 vShadow; out float vGlow;
void main() {
  vec3 p = aPos;
  if (uSwim > 0.) {
    float tail = smoothstep(-1., 5., p.x);
    p.y += sin(uTime * .9 - p.x * .55) * tail * .75 * uSwim;
    p.y += sin(uTime * .9 + .8) * aFx.y * .55;
  }
  vec4 world = uModel * vec4(p, 1.);
  if (uSwim == 0.) world.xz += aFx.y * .16 * vec2(sin(uTime * .8 + world.x * .6), cos(uTime * .63 + world.z * .5));
  vWorld = world.xyz; vNormal = mat3(uModel) * aNormal; vColor = aColor; vGlow = aFx.x;
  vShadow = uShadow * vec4(world.xyz + normalize(vNormal) * .09, 1.);
  gl_Position = uView * world;
}`;
const SOLID_F = `${HEAD}${LIGHT}
in vec3 vWorld, vNormal, vColor; in vec4 vShadow; in float vGlow;
uniform sampler2DShadow uDepth; uniform vec3 uSun; uniform vec4 uLamps[5]; uniform float uSwim;
out vec4 color;
void main() {
  vec3 n = normalize(vNormal), toEye = normalize(uEye - vWorld);
  float light = 0.;
  vec3 s = vShadow.xyz * .5 + .5;
  if (all(lessThan(abs(s - .5), vec3(.5)))) {
    for (int x = 0; x < 3; x++) for (int y = 0; y < 3; y++) light += texture(uDepth, vec3(s.xy + (vec2(x, y) - 1.) * .0007, s.z - .0012));
    light /= 9.;
  } else light = 1.;
  if (uSwim > 0.) light = 1.;
  vec3 c = vec3(.50, .47, .72) * max(0., dot(n, uSun)) * light * 1.05;
  c += mix(vec3(.085, .05, .07), vec3(.075, .088, .19), n.y * .5 + .5);
  c += vec3(.20, .13, .11) * max(0., dot(n, normalize(vec3(.35, .25, .9)))) * .55;
  for (int i = 0; i < 5; i++) {
    vec3 way = uLamps[i].xyz - vWorld; float d = dot(way, way);
    c += vec3(1., .5, .19) * uLamps[i].w * (max(0., dot(n, normalize(way))) * .8 + .2) / (1. + d * .55);
  }
  c *= vColor * mix(.42, 1., smoothstep(-7.5, -.5, vWorld.y));
  float edge = pow(1. - max(0., dot(n, toEye)), 3.) * max(0., dot(-toEye, MOON) * .6 + .4);
  c += vec3(.34, .29, .36) * edge * (uSwim > 0. ? .55 : .28) * light;
  float flicker = .92 + .08 * sin(uTime * 2.1 + vWorld.x * 3.) * sin(uTime * 1.3 + vWorld.z);
  c = mix(c, c * .35 + vColor * 1.25 * flicker, min(1., vGlow) * .8) + vColor * max(0., vGlow - 1.) * .8;
  color = vec4(finish(haze(c, vWorld)), 1.);
}`;
const DEPTH_F = `${HEAD}void main() {}`;

const FULL_V = `${HEAD}
out vec2 vAt;
void main() { vAt = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4. - 1.; gl_Position = vec4(vAt, .99999, 1.); }`;
const SKY_F = `${HEAD}${LIGHT}
in vec2 vAt; uniform vec3 uRight, uUp, uBack; uniform vec2 uLens; out vec4 color;
void main() {
  vec3 d = normalize(uRight * vAt.x * uLens.x + uUp * vAt.y * uLens.y - uBack);
  float up = max(d.y, 0.); // the clouds cover the rest
  vec3 c = mix(HORIZON * 1.15, ZENITH, pow(up, .42));
  c += vec3(.02, .016, .026) * exp(-up * 9.);
  // The milky way, and ribbons of light that wander across the sky.
  vec3 axis = normalize(vec3(.55, .62, -.3));
  float band = exp(-pow(dot(d, axis) * 3.4, 2.));
  vec2 at = vec2(atan(d.x, -d.z) * .3183, d.y);
  float dust = texture(uNoise, at * 1.7).r * texture(uNoise, at * 4.3 + .3).g;
  c += vec3(.03, .04, .085) * band * smoothstep(.12, .5, dust) * smoothstep(0., .3, up) * .45;
  float wave = texture(uNoise, vec2(at.x * .8 + uTime * .0011, uTime * .0007)).r;
  float curtain = texture(uNoise, vec2(at.x * 1.3 + wave * .5 - uTime * .0016, .21)).g;
  float ribbon = exp(-pow((up - .2 - wave * .34) * 7.5, 2.)) + .5 * exp(-pow((up - .5 - wave * .2) * 8., 2.));
  c += mix(vec3(.03, .07, .065), vec3(.06, .04, .1), smoothstep(.15, .6, up + wave * .2)) * ribbon * smoothstep(.3, .8, curtain) * .16;
  // The moon with its seas and a wide halo.
  float m = dot(d, MOON), r = acos(min(m, 1.)) / .068;
  c += vec3(.15, .11, .08) * exp(-r * 1.15) + vec3(.008, .012, .028) * exp(-r * .55);
  if (r < 1.03) {
    vec3 side = normalize(cross(MOON, vec3(0., 1., 0.))), top = cross(side, MOON);
    vec2 face = vec2(dot(d, side), dot(d, top)) / .068;
    float seas = texture(uNoise, face * .13 + .42).r * .65 + texture(uNoise, face * .41 + .1).g * .35;
    float ball = sqrt(max(0., 1. - r * r));
    vec3 lit = vec3(.60, .46, .31) * mix(.42, 1.1, smoothstep(.36, .72, seas)) * (.5 + .5 * ball);
    c = mix(c, lit, ebb(.97, 1.03, r));
  }
  color = vec4(finish(c), 1.);
}`;

// The sea of clouds: stacked, half-transparent layers of the same slow noise.
const CLOUD_V = `${HEAD}
layout(location=0) in vec2 aAt; uniform mat4 uView; uniform vec3 uEye; uniform float uLayer; out vec3 vWorld;
void main() { vWorld = vec3(aAt.x + uEye.x, -12.8 + uLayer * 4.2, aAt.y + uEye.z); gl_Position = uView * vec4(vWorld, 1.); }`;
const CLOUD_F = `${HEAD}${LIGHT}
in vec3 vWorld; uniform float uLayer; uniform vec4 uLamps[5]; out vec4 color;
float puffs(vec2 p) {
  vec2 wind = vec2(uTime * .0011, uTime * .0005);
  float big = texture(uNoise, p * .0061 + wind).r, small = texture(uNoise, p * .021 - wind * 1.7).g;
  return big * .68 + small * .32 + texture(uNoise, p * .069 + wind * 3.).r * .1 - .05;
}
void main() {
  float d = puffs(vWorld.xz), need = mix(.2, .66, uLayer);
  float far = distance(vWorld, uEye);
  float a = smoothstep(need, need + .16, d) * mix(.9, .5, uLayer);
  a *= smoothstep(1.5, 9., far); // never a wall in front of the camera
  if (a < .004) discard;
  float toward = puffs(vWorld.xz + MOON.xz * 3.2);
  float lit = clamp(.32 + (d - toward) * 5., 0., 1.) * smoothstep(.25, .7, d);
  lit = mix(lit, .3, smoothstep(30., 110., far)); // calm at the horizon
  float glare = pow(max(0., dot(normalize(vWorld - uEye), MOON)), 5.);
  vec3 c = mix(vec3(.004, .006, .022), vec3(.11, .125, .21), lit * (.4 + .6 * uLayer));
  c += vec3(.34, .21, .13) * glare * lit;
  for (int i = 0; i < 5; i++) { vec3 way = uLamps[i].xyz - vWorld; c += vec3(.3, .13, .05) * uLamps[i].w * .5 / (1. + dot(way, way) * .03); }
  c = mix(c, HORIZON * 1.15 + vec3(.012, .012, .02) + vec3(.06, .044, .04) * glare, 1. - exp(-far * .0065));
  color = vec4(finish(c), a * ebb(90., 205., far));
}`;

const WATER_F = `${HEAD}${LIGHT}
in vec3 vWorld, vNormal, vColor; in vec4 vShadow; in float vGlow; uniform vec4 uLamps[5]; out vec4 color;
void main() {
  if (vColor.z > .5) {
    // The waterfall: strands that stretch while they fall and turn into mist.
    float k = vColor.x, x = vColor.y;
    float strand = texture(uNoise, vec2(x * .42 + .1, k * .22 - uTime * .062)).r * .6 + texture(uNoise, vec2(x * 1.4, k * .5 - uTime * .11)).g * .55;
    float a = smoothstep(.36, .74, strand + .1 * (1. - k)) * smoothstep(0., .16, x) * ebb(.84, 1., x) * ebb(.6, .97, k);
    vec3 c = mix(vec3(.16, .15, .25), vec3(.56, .51, .60), smoothstep(.45, .85, strand));
    color = vec4(finish(haze(c, vWorld)), a * .85 + .12 * ebb(.5, .97, k) * smoothstep(0., .2, x) * ebb(.8, 1., x));
    return;
  }
  vec2 p = vWorld.xz; float stream = smoothstep(2., 4., vColor.x);
  vec2 down = vec2(cos(.62), sin(.62)) * uTime;
  vec2 calm = vec2(texture(uNoise, p * .09 + uTime * .003).r, texture(uNoise, p * .11 - uTime * .0025).g);
  vec2 quick = vec2(texture(uNoise, p * .1 - down * .02).r, texture(uNoise, p * .12 - down * .027).g);
  vec2 ripple = mix(calm, quick, stream) - .5;
  vec3 n = normalize(vec3(ripple.x * .5, 1., ripple.y * .5)), toEye = normalize(uEye - vWorld), back = reflect(-toEye, n);
  float fresnel = .06 + .8 * pow(1. - max(0., dot(n, toEye)), 3.);
  vec3 c = vec3(.012, .02, .034) + mix(HORIZON * 1.6, ZENITH * 3., clamp(back.y * 1.5, 0., 1.)) * fresnel * 1.4;
  c += vec3(1.1, .85, .6) * pow(max(0., dot(back, MOON)), 90.) * .9 + vec3(.3, .22, .18) * pow(max(0., dot(back, MOON)), 8.) * .16;
  for (int i = 0; i < 5; i++) { vec3 way = uLamps[i].xyz - vWorld; c += vec3(1., .5, .2) * uLamps[i].w * pow(max(0., dot(back, normalize(way))), 22.) * .5; }
  color = vec4(finish(haze(c, vWorld)), 1.);
}`;

const POINT_V = `${HEAD}
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aColor; layout(location=2) in vec3 aFx;
uniform mat4 uView; uniform vec3 uEye, uFire; uniform float uTime, uPixels; out vec3 vColor; out float vKind; out float vTurn;
void main() {
  vec3 p = aPos; float phase = aFx.y, kind = aFx.z, light = 1., grow = 1.; vKind = kind; vTurn = 0.;
  if (kind < .5) { // stars stay at the end of the world
    gl_Position = (uView * vec4(uEye + p * 100., 1.)).xyww; gl_Position.z *= .9999;
    light = (.7 + .5 * sin(uTime * (.5 + phase) + phase * 60.)) * smoothstep(.02, .22, p.y);
    vColor = aColor * light; gl_PointSize = aFx.x * uPixels / 620. + .6; return;
  }
  if (kind < 1.5) {
    p += vec3(sin(uTime * .23 + phase * 40.), .5 * sin(uTime * .31 + phase * 70.), cos(uTime * .19 + phase * 90.)) * 1.1;
    light = pow(.5 + .5 * sin(uTime * (.6 + phase * .5) + phase * 80.), 2.);
  } else if (kind < 2.5) {
    float way = fract(uTime * .0042 + phase); p.y = -8. + way * 34.;
    p.xz += vec2(sin(uTime * .11 + phase * 50.), cos(uTime * .09 + phase * 30.)) * 1.6;
    light = smoothstep(0., .1, way) * (1. - smoothstep(.72, 1., way)) * (.9 + .1 * sin(uTime * 3. + phase * 99.)); vTurn = sin(uTime * .4 + phase * 20.) * .14;
  } else if (kind < 3.5) {
    float way = fract(uTime * .05 + phase); p += vec3(sin(phase * 44.) * 1.8, 1.6, cos(phase * 71.) * 1.8) * way; light = sin(way * 3.14) * .03; grow = .7 + way;
  } else if (kind < 4.5) {
    float way = fract(uTime * .035 + phase); p += vec3(way * way * 2.4 + sin(uTime * .3 + way * 5.) * .25 * way, way * 4.2, way * .6); light = smoothstep(0., .12, way) * (1. - way) * .2; grow = .4 + way * 1.9;
  } else if (kind < 5.5) light = .30 + .025 * sin(uTime * 1.7 + p.x);
  else if (kind < 6.5) {
    p = mod(p + vec3(uTime * .06, uTime * .025, uTime * .04) + 20., 40.) - 20.; light = .3 + .3 * sin(uTime * .7 + phase * 50.);
  } else if (kind > 7.5) { // flames and sparks rise from the fire
    float way = fract(uTime * (kind < 8.5 ? .55 + phase * .3 : .14) + phase * 7.);
    if (kind < 8.5) {
      p.xz = uFire.xz + (p.xz - uFire.xz) * (1. - way * .8); p += vec3(sin(uTime * 1.7 + way * 5. + phase * 9.) * .16 * way, way * (1.5 + phase * .8), 0.);
      light = smoothstep(0., .15, way) * (1. - way) * .95; grow = 1.15 - way * .75;
    } else {
      p += vec3(sin(way * 9. + phase * 40.) * .8 * way + way * 1.4, way * 7.5, cos(way * 7. + phase * 20.) * .6 * way);
      light = smoothstep(0., .1, way) * (1. - way) * .9;
    }
  } else { // a shooting star now and then
    float turn = floor(uTime / 47.), way = fract(uTime / 47.) * 47. / 1.6; float a = fract(sin(turn * 12.99) * 4375.5) * 1.6 - 2.4;
    vec3 from = normalize(vec3(sin(a), .62, -abs(cos(a)) - .2)); p = uEye + normalize(from + vec3(.32, -.2, .05) * way) * 90.;
    light = way < 1. ? sin(way * 3.14) : 0.;
    gl_Position = (uView * vec4(p, 1.)); vColor = aColor * light; gl_PointSize = light > 0. ? uPixels / 34. : 0.; return;
  }
  gl_Position = uView * vec4(p, 1.);
  float far = max(gl_Position.w, .1);
  light *= smoothstep(1., 5., far) * exp(-max(0., far - 20.) * .012);
  vColor = aColor * light; gl_PointSize = clamp(aFx.x * grow * uPixels / far, 1.5, uPixels * .5);
}`;
const POINT_F = `${HEAD}
in vec3 vColor; in float vKind; in float vTurn; out vec4 color;
void main() {
  vec2 p = gl_PointCoord * 2. - 1.; float r = length(p), a = 0.; vec3 c = vColor;
  if (vKind > 1.5 && vKind < 2.5) { // a paper lantern with the flame at its lower end
    p = mat2(cos(vTurn), -sin(vTurn), sin(vTurn), cos(vTurn)) * p;
    float wide = mix(.2, .3, (1. - smoothstep(-.3, .42, p.y))), body = (1. - smoothstep(-.02, .03, abs(p.x) - wide)) * (1. - smoothstep(.4, .44, p.y)) * smoothstep(-.44, -.36, p.y + p.x * p.x);
    a = body * mix(.42, 1.15, smoothstep(-.4, .42, p.y)) + exp(-r * r * 5.) * .26 * (1. - smoothstep(.6, 1., r));
  } else if (vKind > 6.5 && vKind < 7.5) { vec2 q = mat2(.85, .53, -.53, .85) * p; a = exp(-abs(q.y) * 38.) * smoothstep(-1., .7, q.x) * (1. - smoothstep(.7, .85, q.x)); }
  else if (vKind < .5) a = exp(-r * r * 4.5);
  else if (vKind > 2.5 && vKind < 4.5) a = pow(max(0., 1. - r), 1.5);
  else a = pow(max(0., 1. - r), 2.2) + (vKind < 1.5 ? 1. - smoothstep(.05, .22, r) : 0.);
  color = vec4(c * a, 1.);
}`;
const FRAME_F = `${HEAD}
in vec2 vAt; out vec4 color;
void main() { float r = dot(vAt, vAt); color = vec4(vec3(mix(1., .52, smoothstep(.35, 2.1, r))), 1.); }`;

// Two channels of soft noise that repeats without a seam.
function noise(side) {
  const data = new Uint8Array(side * side * 2);
  for (let channel = 0; channel < 2; channel++) {
    const random = randomizer(4242 + channel * 977), sum = new Float32Array(side * side);
    let low = 9, high = -9;
    for (let cells = 5, weight = 1; cells < side / 2; cells *= 2, weight *= 0.52) {
      const grid = Array.from({ length: cells * cells }, random);
      for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) {
        const gx = x / side * cells, gy = y / side * cells, x0 = floor(gx), y0 = floor(gy);
        const [fx, fy] = [gx - x0, gy - y0].map(k => k * k * (3 - 2 * k));
        const at = (a, b) => grid[(b % cells) * cells + a % cells];
        sum[y * side + x] += weight * mix(mix(at(x0, y0), at(x0 + 1, y0), fx), mix(at(x0, y0 + 1), at(x0 + 1, y0 + 1), fx), fy);
      }
    }
    for (const v of sum) { low = min(low, v); high = max(high, v); }
    sum.forEach((v, i) => { data[i * 2 + channel] = (v - low) / (high - low) * 255; });
  }
  return data;
}

// The 3D canvas with everything both worlds need. Throws without WebGL 2, and also where
// the processor would have to draw it: the baby monitor needs that for the detection.
function stage() {
  const canvas = document.createElement('canvas');
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: true, powerPreference: 'low-power', failIfMajorPerformanceCaveat: true });
  if (!(gl instanceof globalThis.WebGL2RenderingContext)) throw Error('WebGL 2 is not available');
  let lost = false;
  canvas.addEventListener('webglcontextlost', () => { lost = true; });

  // Browsers allow only a few 3D pictures at a time, so give this one back first.
  const fail = text => { end(); throw Error(text); };
  const program = (vertex, fragment) => {
    const p = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) fail(gl.getShaderInfoLog(shader));
      gl.attachShader(p, shader);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) fail(gl.getProgramInfoLog(p));
    const at = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const name = gl.getActiveUniform(p, i).name.replace('[0]', '');
      at[name] = gl.getUniformLocation(p, name);
    }
    return { p, at };
  };
  const buffer = (data, ...sizes) => {
    const array = gl.createVertexArray(), stride = sizes.reduce((a, b) => a + b);
    gl.bindVertexArray(array);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
    let offset = 0;
    sizes.forEach((count, i) => {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, count, gl.FLOAT, false, stride * 4, offset * 4);
      offset += count;
    });
    return { array, count: data.length / stride };
  };
  const model = build => { const mesh = new Mesh(); build(mesh); return buffer(mesh.data, 3, 3, 3, 2); };

  const grain = gl.createTexture();
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, grain);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RG8, 256, 256, 0, gl.RG, gl.UNSIGNED_BYTE, noise(256));
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);

  // What never moves needs its shadows only once. sun is the way to the light, reach the
  // half width of the lit square around center.
  const shadows = (thing, sun, center, reach) => {
    const SHADOW = 2048, shadow = program(SOLID_V, DEPTH_F);
    const from = look(sun.map((v, i) => v * 45 + (i ? 0 : center[0] + 2)), center);
    const shadowView = times(orthographic(reach, 90), from.view);
    const depth = gl.createTexture();
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, depth);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, SHADOW, SHADOW, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
    for (const [key, value] of [['MIN_FILTER', 'LINEAR'], ['MAG_FILTER', 'LINEAR'], ['COMPARE_MODE', 'COMPARE_REF_TO_TEXTURE'], ['WRAP_S', 'CLAMP_TO_EDGE'], ['WRAP_T', 'CLAMP_TO_EDGE']]) {
      gl.texParameteri(gl.TEXTURE_2D, gl[`TEXTURE_${key}`], gl[value]);
    }
    const target = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, target);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth, 0);
    gl.drawBuffers([gl.NONE]);
    gl.viewport(0, 0, SHADOW, SHADOW);
    gl.enable(gl.DEPTH_TEST);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(shadow.p);
    gl.uniformMatrix4fv(shadow.at.uModel, false, ONE);
    gl.uniformMatrix4fv(shadow.at.uView, false, shadowView);
    gl.bindVertexArray(thing.array);
    gl.drawArrays(gl.TRIANGLES, 0, thing.count);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return shadowView;
  };
  // Fits the picture and starts a new one. Returns nothing while the 3D picture is lost.
  const begin = (w, h) => {
    if (lost) return null;
    const scale = min(1, LONGEST / max(w, h)), width = Math.round(w * scale), height = Math.round(h * scale);
    if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
    gl.viewport(0, 0, width, height);
    gl.disable(gl.BLEND);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LESS);
    gl.depthMask(true);
    gl.clear(gl.DEPTH_BUFFER_BIT | gl.COLOR_BUFFER_BIT);
    return { aspect: width / height, height };
  };
  const put = (at, thing, matrix, swim = 0) => {
    gl.uniformMatrix4fv(at.uModel, false, matrix);
    gl.uniform1f(at.uSwim ?? null, swim);
    gl.bindVertexArray(thing.array);
    gl.drawArrays(gl.TRIANGLES, 0, thing.count);
  };
  // Browsers allow only a few 3D pictures at a time, so give this one back at once.
  const end = () => gl.getExtension('WEBGL_lose_context')?.loseContext();
  return { canvas, gl, program, buffer, model, begin, put, end, shadows };
}

/** The floating dream islands. draw() returns the canvas with the finished picture, or nothing. */
export function islands() {
  const { canvas, gl, program, buffer, model, begin, put, end, shadows } = stage();
  const solid = program(SOLID_V, SOLID_F), wet = program(SOLID_V, WATER_F);
  const sky = program(FULL_V, SKY_F), frame = program(FULL_V, FRAME_F), cloud = program(CLOUD_V, CLOUD_F), dots = program(POINT_V, POINT_F);
  const lake = water(), lights = points(lake);
  const still = buffer(world().data, 3, 3, 3, 2), pool = buffer(lake.mesh.data, 3, 3, 3, 2);
  const mother = buffer(whale(false).data, 3, 3, 3, 2), child = buffer(whale(true).data, 3, 3, 3, 2);
  const wings = model(sails), air = model(balloon), sprites = buffer(lights.data, 3, 3, 3);
  // Cloud rings get wider with the distance.
  const plane = [];
  for (let i = 0; i < 9; i++) for (let j = 0; j < 28; j++) {
    const at = (r, a) => [cos(a / 28 * TAU) * (r / 9) ** 1.7 * 210, sin(a / 28 * TAU) * (r / 9) ** 1.7 * 210];
    for (const [r, a] of [[i, j], [i + 1, j + 1], [i + 1, j], [i, j], [i, j + 1], [i + 1, j + 1]]) plane.push(...at(r, a));
  }
  const sheet = buffer(plane, 2);
  const empty = gl.createVertexArray();

  // Light from behind the moon's side gives the islands their shape.
  const sun = unit([-0.62, 0.66, -0.3]), shadowView = shadows(still, sun, [-2, 0, 0], 27);

  const [mx, my, mz] = HOMES[0];
  const lamps = new Float32Array([
    ...lights.lamps[0], 0.9, ...lights.lamps[1], 0.9, 1.4, ground(0.9, -3.4) + 0.9, -1.7, 1.2,
    mx + 0.7, my + 1.8, mz + 1.7, 1, HOMES[2][0] + 1, HOMES[2][1] + 1.7, HOMES[2][2] + 0.9, 0.8,
  ]);

  const draw = (w, h, t) => {
    const picture = begin(w, h);
    if (!picture) return null;
    const { aspect, height } = picture;
    // The camera drifts around the islands, comes closer and moves away again. Every
    // motion has its own length, so the way only repeats after hours.
    const upright = smooth(1.2, 0.6, aspect);
    const around = 0.5 * sin(t * TAU / 263) + 0.16 * sin(t * TAU / 101 + 1) + 0.08;
    const away = (31.5 + 5.5 * sin(t * TAU / 181 + 2.2)) * mix(1, 1.18, upright);
    const eye = [sin(around) * away, 6.4 + 3.1 * sin(t * TAU / 223 + 0.6), cos(around) * away];
    const aim = [-1.6 + 1.6 * sin(t * TAU / 197), 1.9 + 0.7 * sin(t * TAU / 149) + upright * 1.2 + 0.9, 0];
    const { view, x, y, z } = look(eye, aim);
    const half = min(tan(0.52), max(tan(0.355), tan(0.285) / aspect));
    const camera = times(perspective(1 / half, aspect, 0.5, 400), view);

    const use = ({ p, at }) => {
      gl.useProgram(p);
      gl.uniform3fv(at.uEye ?? null, eye);
      gl.uniform1f(at.uTime ?? null, t);
      gl.uniform1i(at.uNoise ?? null, 0);
      gl.uniform1i(at.uDepth ?? null, 1);
      gl.uniform3fv(at.uSun ?? null, sun);
      gl.uniform4fv(at.uLamps ?? null, lamps);
      gl.uniformMatrix4fv(at.uView ?? null, false, camera);
      gl.uniformMatrix4fv(at.uShadow ?? null, false, shadowView);
      return at;
    };
    let at = use(solid);
    put(at, still, ONE);
    put(at, wings, chain(move(mx, my + soft(HOMES[0][5])(0, 0) + 3.35, mz), turnY(0.5), move(0, 0, 1.12), turnZ(-t * 0.16)));
    const drift = t * TAU / 420;
    put(at, air, chain(move(sin(drift + 0.9) * 19, 6.2 + sin(t * 0.13) * 0.9, -7 + cos(drift + 0.9) * 13), turnY(t * 0.03), turnZ(sin(t * 0.31) * 0.035)));
    // The whales swim a wide loop, dive into the clouds and rise again, never through an island.
    const swim = (thing, time, offset, scale) => {
      const path = k => { const a = k * TAU / 340 + 2.55, x = cos(a) * 26 - 2, z = sin(a) * 19 - 5; return [x, above(x, z, 1.4 + sin(a * 2 + 0.7) * 5.6), z]; };
      const [here, next] = [path(time), path(time + 1)], way = unit(sub(next, here));
      put(at, thing, chain(move(here[0], here[1] + offset, here[2]), turnY(atan2(way[2], -way[0])), turnZ(-way[1] * 0.8), turnX(0.12 * sin(time * 0.17)), size(scale)), 1);
    };
    swim(mother, t, 0, 1.15);
    swim(child, t - 13.5, 0.9 + sin(t * 0.21) * 0.7, 0.48);

    gl.depthFunc(gl.LEQUAL);
    gl.depthMask(false);
    gl.bindVertexArray(empty);
    at = use(sky);
    gl.uniform3fv(at.uRight, x);
    gl.uniform3fv(at.uUp, y);
    gl.uniform3fv(at.uBack, z);
    gl.uniform2f(at.uLens, half * aspect, half);
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    at = use(cloud);
    gl.bindVertexArray(sheet.array);
    for (let i = 0; i < 7; i++) {
      gl.uniform1f(at.uLayer, i / 6);
      gl.drawArrays(gl.TRIANGLES, 0, sheet.count);
    }
    put(use(wet), pool, ONE); // it hangs above the clouds
    gl.blendFunc(gl.ONE, gl.ONE);
    at = use(dots);
    gl.uniform1f(at.uPixels, height / (2 * half));
    gl.bindVertexArray(sprites.array);
    gl.drawArrays(gl.POINTS, 0, sprites.count);
    gl.blendFunc(gl.ZERO, gl.SRC_COLOR);
    use(frame);
    gl.bindVertexArray(empty);
    gl.disable(gl.DEPTH_TEST);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    return canvas;
  };
  return { draw, end };
}

// ── The dream jars ───────────────────────────────────────────────────
// Three shelves with six jars each. Every jar keeps a small, softly glowing dream.
const COLUMNS = 6, ROWS = 3, STEP = 3, RISE = 4.1;
const TURN = 46; // seconds from one dream to the next
const place = i => [((i % COLUMNS) - (COLUMNS - 1) / 2) * STEP + 0.22 * sin(i * 5.1), (floor(i / COLUMNS) - 1) * RISE, 0.25 * sin(i * 2.7)];
const GLOWS = [[0.42, 0.55, 1], [1, 0.72, 0.38], [1, 0.45, 0.36], [0.62, 0.95, 0.5], [1, 0.62, 0.25], [1, 0.5, 0.62], [0.72, 0.5, 1], [1, 0.86, 0.5], [0.4, 0.85, 0.85], [1, 0.56, 0.34], [1, 0.78, 0.45]];

function smoothLathe(mesh, rings, sides, color) {
  const slope = i => { const [a, b] = [rings[max(0, i - 1)], rings[min(rings.length - 1, i + 1)]]; return unit([b[1] - a[1], a[0] - b[0], 0]); };
  const point = (i, j) => { const a = j / sides * TAU; return [cos(a) * rings[i][0], rings[i][1], sin(a) * rings[i][0]]; };
  const normal = (i, j) => { const a = j / sides * TAU, [r, y] = slope(i); return [cos(a) * r, y, sin(a) * r]; };
  for (let i = 0; i + 1 < rings.length; i++) for (let j = 0; j < sides; j++) {
    const corners = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]];
    mesh.face(corners.map(c => point(...c)), color, { normals: corners.map(c => normal(...c)) });
  }
}
const jar = mesh => smoothLathe(mesh, [[0.02, 0.03], [0.8, 0.03], [0.95, 0.1], [1.02, 0.28], [1.04, 1], [1.03, 1.65], [0.97, 1.95], [0.78, 2.16], [0.66, 2.24], [0.64, 2.36], [0.72, 2.42], [0.72, 2.5], [0.64, 2.53]], 30, [1, 1, 1]);
function cork(mesh) {
  mesh.lathe([[0.55, -0.16], [0.62, 0.2], [0.58, 0.26], [0, 0.27]], 14, C.sand, { rough: 0.03 });
}
function teddy(mesh) {
  const fur = shade(C.clay, 1.15);
  mesh.place(move(0, 0.5, 0), () => mesh.ball(0.42, 0.5, 0.36, fur, {}, 7));
  mesh.place(move(0, 1.16, 0.04), () => mesh.ball(0.36, 0.33, 0.32, fur, {}, 7));
  mesh.place(move(0, 1.08, 0.31), () => mesh.ball(0.15, 0.11, 0.1, C.cream, {}, 5));
  mesh.place(move(0, 1.13, 0.41), () => mesh.ball(0.045, 0.035, 0.03, C.dark, {}, 4));
  for (const s of [-1, 1]) {
    mesh.place(move(s * 0.27, 1.43, 0), () => mesh.ball(0.13, 0.13, 0.08, fur, {}, 5));
    mesh.place(chain(move(s * 0.4, 0.62, 0.12), turnZ(s * 0.7)), () => mesh.ball(0.13, 0.3, 0.14, fur, {}, 5));
    mesh.place(move(s * 0.27, 0.13, 0.36), () => mesh.ball(0.17, 0.15, 0.28, fur, {}, 5));
    mesh.place(move(s * 0.13, 1.2, 0.335), () => mesh.ball(0.05, 0.014, 0.02, C.dark, {}, 4)); // asleep
  }
}
function room() {
  const mesh = new Mesh(), { random } = mesh, wood = rgb('5d4238'), wall = rgb('3e3340');
  // Wall of old boards, each a little different.
  for (let x = -15; x < 15; x += 1.25) mesh.place(move(x, -11, -1.9 - random() * 0.07), () => mesh.box(1.22, 22, 0.2, shade(wall, 0.75 + random() * 0.5)));
  for (let row = -1; row <= ROWS; row++) {
    const y = (row - 1) * RISE;
    for (let i = 0; i < 6; i++) mesh.place(move(-12.5 + i * 5, y - 0.3, -0.35 + random() * 0.03), () => mesh.box(4.97, 0.3, 3.1, shade(wood, 0.85 + random() * 0.35)));
    for (let x = -11; x <= 11; x += 5.5) mesh.place(move(x, y - 0.75, -1.3), () => mesh.box(0.22, 0.46, 1.1, shade(wood, 0.7)));
  }
  for (const x of [-10.4, 10.4]) mesh.place(move(x, -11, -0.4), () => mesh.box(0.5, 22, 3, shade(wood, 0.8)));
  // Books and a sleeping bear in the gaps at the ends. No books on the left: through the
  // first jar they looked like a loose pane of glass.
  const covers = ['7d3f3c', '46547c', '4f7350', '8a5f7d', 'b39a74'].map(rgb);
  for (let row = 0; row < ROWS + 1; row++) for (const s of [-1, 1]) {
    const y = (row - 1) * RISE;
    if ((row + (s > 0)) % 2 && s > 0) for (let i = 0, x = 9.9; i < 3; i++) {
      const h = 1.5 + random() * 0.8, w = 0.24 + random() * 0.16;
      x -= w;
      mesh.place(move(s * x, y, -0.7), () => mesh.box(w - 0.03, h, 1.3, covers[floor(random() * 5)]));
    } else mesh.place(chain(move(s * 9.35, y, 0.35), turnY(-s * 0.5), size(0.95)), () => teddy(mesh));
  }
  // Paper stars on threads hang from the boards.
  for (let i = 0; i < 16; i++) {
    const [x, y, z] = [-8.8 + i * 1.18, (i * 7 % 4 - 1) * RISE + 3.8, 1.02], long = 0.35 + random() * 0.5;
    mesh.place(move(x, y - long, z), () => mesh.box(0.012, long, 0.012, C.cream));
    mesh.place(chain(move(x, y - long - 0.1, z), turnZ(random()), turnY(random() - 0.5)), () => {
      for (const side of [1, -1]) for (let k = 0; k < 5; k++) {
        const at = (a, r) => [sin(a) * r * side, cos(a) * r, 0], a = k / 5 * TAU;
        mesh.face([[0, 0, 0.03 * side], at(a + TAU / 10, 0.055), at(a, 0.14)], C.gold, { glow: 0.35 });
        mesh.face([[0, 0, 0.03 * side], at(a, 0.14), at(a - TAU / 10, 0.055)], C.gold, { glow: 0.35 });
      }
    });
  }
  return mesh;
}

// What the jars keep: [size, height of its middle, build]. Some have moving parts, see jars().
function crescent(mesh) {
  const sides = 26;
  for (const s of [1, -1]) for (let i = 0; i < sides; i++) {
    const at = (k, out) => { const a = mix(-2.05, 2.05, k); return out ? [-cos(a) * 1.7, sin(a) * 1.7, 0] : [-cos(a * 0.93) * 1.32 - 0.02 + 0.62 * (1 - abs(2 * k - 1) ** 2) - 0.02, sin(a) * 1.58, 0]; };
    const ridge = k => { const [a, b] = [at(k, true), at(k, false)]; return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, s * 0.34 * (1 - abs(2 * k - 1) ** 3)]; };
    const [a, b] = [i / sides, (i + 1) / sides];
    for (const out of [true, false]) {
      const points = [at(a, out), at(b, out), ridge(b), ridge(a)];
      mesh.face((s > 0) === out ? points.reverse() : points, C.gold, { glow: 0.45 });
    }
  }
  mesh.place(chain(move(0.1, -1.36, 0), turnZ(0.05), size(0.8)), () => sheep(mesh));
}
function boat(mesh) {
  for (const s of [1, -1]) {
    const hull = [[-1.7, 0.75, 0], [-1, 0.5, s * 0.55], [0.7, 0.48, s * 0.6], [1.9, 0.85, 0], [1, 0, 0], [-1.1, 0, 0]];
    for (const [a, b, c] of [[0, 1, 5], [1, 2, 4], [1, 4, 5], [2, 3, 4]]) mesh.face(s > 0 ? [hull[b], hull[a], hull[c]].reverse() : [hull[b], hull[a], hull[c]], C.roof);
    mesh.face(s > 0 ? [hull[0], hull[1], hull[2], hull[3]] : [hull[3], hull[2], hull[1], hull[0]], C.beam);
    const sail = [[[0.1, 0.95, 0], [1.45, 1, 0.12 * s], [0.12, 3.4, 0]], [[-0.1, 1.05, 0], [-1.2, 1.1, 0.1 * s], [-0.08, 2.9, 0]]];
    for (const [i, points] of sail.entries()) mesh.face((s > 0) === !i ? points : [...points].reverse(), i ? C.petal : C.cream, { glow: 0.12 });
  }
  mesh.place(move(0, 0.4, 0), () => mesh.lathe([[0.05, 0], [0.03, 3.2]], 6, C.beam));
  mesh.place(move(-1.55, 0.8, 0), () => mesh.lathe([[0.09, 0], [0.09, 0.2], [0, 0.3]], 6, C.lamp, { glow: 1.4 }));
}
function sea(mesh) { // little waves around the boat
  const wave = (x, z) => 0.13 * sin(x * 2.3) + 0.1 * cos(z * 2.7 + x);
  for (let r = 0; r < 6; r++) for (let i = 0; i < 22; i++) {
    const at = (k, j) => { const a = j / 22 * TAU, d = k / 6 * 2.5, [x, z] = [cos(a) * d, sin(a) * d]; return [x, 0.18 + wave(x, z) * (k < 6) - (k === 6) * 0.3, z]; };
    const tone = shade(C.whale, 0.75 + mesh.random() * 0.5);
    mesh.face(r ? [at(r, i), at(r, i + 1), at(r + 1, i + 1), at(r + 1, i)] : [at(0, 0), at(1, i + 1), at(1, i)], tone);
  }
}
const onIsland = (radius, build) => mesh => { island(mesh, radius, radius * 0.95, 2.1, (x, z) => 0.05 * sin(x * 2 + z), [C.grass, C.moss, C.meadow]); build(mesh); };

function redPandaBranch(mesh) {
  const fur = rgb('c95a2b'), darkFur = rgb('3a1c13');
  // Gnarled branch with a small leafy twig
  mesh.place(chain(move(-1.25, 0.05, 0), turnZ(-1.42)), () => mesh.lathe([[0.18, 0], [0.16, 1.3], [0.14, 2.5]], 8, C.bark, { rough: 0.06 }));
  mesh.place(chain(move(1.15, 0.38, 0.08), turnZ(-0.7), turnY(0.3)), () => mesh.lathe([[0.05, 0], [0.025, 0.65]], 6, C.bark));
  mesh.place(chain(move(1.52, 0.75, 0.16), turnZ(-0.4)), () => mesh.ball(0.14, 0.08, 0.05, C.leafy, {}, 4));
  // Tucked dark belly & paws on the branch
  mesh.place(move(-0.08, 0.28, 0), () => mesh.ball(0.56, 0.22, 0.34, darkFur, {}, 6));
  // Curled rusty-chestnut body
  mesh.place(chain(move(0.05, 0.45, 0), turnZ(-0.08)), () => mesh.ball(0.62, 0.36, 0.4, fur, {}, 7));
  // Head resting on paws (with pointed white-rimmed ears, cream face mask, dark tear stripes)
  mesh.place(chain(move(-0.56, 0.56, 0.04), turnY(0.25), turnZ(0.1)), () => {
    mesh.ball(0.34, 0.28, 0.3, fur, {}, 7);
    mesh.place(move(-0.22, -0.05, 0.16), () => mesh.ball(0.12, 0.09, 0.09, C.cream, {}, 5)); // muzzle
    mesh.place(move(-0.32, -0.03, 0.21), () => mesh.ball(0.04, 0.035, 0.03, darkFur, {}, 4)); // nose
    for (const s of [-1, 1]) {
      // Pointed ears: rusty back + cream inside
      mesh.place(chain(move(0.02, 0.27, s * 0.21), turnX(s * 0.32), turnZ(-0.2)), () => {
        mesh.lathe([[0.12, 0], [0.06, 0.16], [0, 0.24]], 6, fur);
        mesh.place(move(-0.03, 0.02, 0), () => mesh.lathe([[0.07, 0], [0.03, 0.12], [0, 0.18]], 5, C.cream));
      });
      // Cream cheek patch & dark tear-track + closed sleeping eye
      mesh.place(move(-0.18, -0.04, s * 0.17), () => mesh.ball(0.11, 0.08, 0.08, C.cream, {}, 5));
      mesh.place(chain(move(-0.16, 0.02, s * 0.21), turnZ(0.35)), () => mesh.ball(0.04, 0.09, 0.035, darkFur, {}, 4));
      mesh.place(move(-0.2, 0.05, s * 0.22), () => mesh.ball(0.05, 0.015, 0.02, darkFur, {}, 4));
    }
  });
}

function redPandaTail(mesh) {
  const fur = rgb('c95a2b'), darkFur = rgb('3a1c13');
  for (let i = 0; i < 7; i++) {
    const k = i / 6, x = i * 0.18, y = -k * k * 0.32, r = 0.17 * (1 - k * 0.3);
    mesh.place(move(x, y, 0), () => mesh.ball(0.14, r, r, i % 2 ? darkFur : fur, {}, 5));
  }
}

function dreamCarousel(mesh) {
  mesh.lathe([[1.05, 0], [1.08, 0.14], [0, 0.18]], 18, i => i % 2 ? C.beam : C.gold);
  mesh.lathe([[0.12, 0.14], [0.09, 1.52]], 10, C.gold, { glow: 0.25 });
  mesh.lathe([[1.16, 1.48], [1.18, 1.58], [0.64, 1.92], [0, 2.2]], 14, i => i % 2 ? C.cream : C.roof);
  mesh.place(move(0, 2.26, 0), () => mesh.ball(0.1, 0.1, 0.1, C.lamp, { glow: 1.3 }, 5));
  for (let i = 0; i < 12; i++) {
    const a = i * TAU / 12;
    mesh.place(move(cos(a) * 1.12, 1.48, sin(a) * 1.12), () => mesh.ball(0.05, 0.05, 0.05, C.lamp, { glow: 1.2 }, 4));
  }
  for (let i = 0; i < 3; i++) {
    const a = i * TAU / 3;
    mesh.place(move(cos(a) * 0.72, 0.14, sin(a) * 0.72), () => mesh.lathe([[0.024, 0], [0.024, 1.36]], 6, C.gold, { glow: 0.3 }));
  }
}

function carouselHorse(mesh) {
  const coat = C.cream, saddle = C.roof, mane = C.gold;
  mesh.place(move(0, 0.22, 0), () => mesh.ball(0.13, 0.14, 0.28, coat, {}, 6)); // body
  mesh.place(move(0, 0.31, -0.01), () => mesh.ball(0.135, 0.06, 0.12, saddle, {}, 5)); // saddle
  mesh.place(chain(move(0, 0.36, 0.19), turnX(-0.55)), () => mesh.ball(0.075, 0.16, 0.085, coat, {}, 5)); // neck
  mesh.place(chain(move(0, 0.49, 0.27), turnX(0.45)), () => mesh.ball(0.068, 0.07, 0.13, coat, {}, 5)); // head
  mesh.place(chain(move(0, 0.42, 0.13), turnX(-0.55)), () => mesh.ball(0.035, 0.13, 0.04, mane, {}, 4)); // mane
  mesh.place(chain(move(0, 0.22, -0.28), turnX(0.45)), () => mesh.ball(0.035, 0.14, 0.045, mane, {}, 4)); // tail
  for (const sx of [-0.065, 0.065]) for (const [sz, ang] of [[0.15, -0.35], [-0.16, 0.3]]) {
    mesh.place(chain(move(sx, 0.11, sz), turnX(ang)), () => mesh.ball(0.03, 0.13, 0.03, coat, {}, 4));
  }
}

const DREAMS = [
  [4.6, 0, null], // whale and calf
  [2.9, 0.1, onIsland(2.3, () => {})], // sheep jump over the fence
  [3.5, 1.6, balloon],
  [4.3, 2.4, onIsland(2.4, dreamTree)],
  [3.7, 1.5, onIsland(2.2, windmill)],
  [3.1, 0.6, onIsland(2.6, mesh => { mesh.place(move(0, 0, -0.3), () => cottage(mesh)); mesh.place(move(-1.9, 0, 0.9), () => pine(mesh, 1.5)); mesh.place(move(1.7, 0, 1.1), () => lampPost(mesh, 1.1)); })],
  [2.3, 0.6, onIsland(1.7, mesh => { for (const [x, z, h] of [[0, 0, 2.1], [-0.9, 0.5, 1.2], [0.85, 0.45, 1.4], [0.1, 1.15, 0.7]]) mesh.place(move(x, 0, z), () => mushroom(mesh, h, h > 2 ? C.plum : C.cap)); })],
  [2.1, 0, mesh => mesh.place(turnZ(-0.3), () => crescent(mesh))],
  [2.9, 1.1, mesh => { boat(mesh); sea(mesh); }],
  [2.6, 0.45, redPandaBranch],
  [2.6, 1.05, null], // carousel with three horses turning slowly
];

// The names a dream jar of the family post is saved with, in the order of DREAMS.
export const DREAM_NAMES = ['whale', 'sheep', 'balloon', 'tree', 'windmill', 'cottage', 'mushrooms', 'moon', 'boat', 'redpanda', 'carousel'];
const GOLD = [1.5, 0.92, 0.3], GOLDEN = COLUMNS + 2; // its place on the middle shelf

const ROOM_F = `${HEAD}${LIGHT}
in vec3 vWorld, vNormal, vColor; in float vGlow; in vec4 vShadow;
uniform vec4 uJars[18]; uniform vec3 uGlows[18]; uniform vec4 uDream; uniform vec3 uDreamGlow; uniform float uInside, uDim;
out vec4 color;
void main() {
  vec3 n = normalize(vNormal), c = vec3(0.);
  if (uInside < .5) {
    // Each jar lights the boards, the wall and its neighbours.
    for (int i = 0; i < 18; i++) {
      vec3 way = uJars[i].xyz - vWorld; float d = dot(way, way);
      c += uGlows[i] * uJars[i].w * (max(0., dot(n, normalize(way))) * .85 + .15) / (1. + d * d * .22 + d * .35);
    }
    c *= 1.15 * uDim;
    c += mix(vec3(.030, .022, .034), vec3(.036, .034, .066), n.y * .5 + .5);
    c += vec3(.06, .065, .13) * max(0., dot(n, normalize(vec3(-.5, .45, .7)))) * uDim; // moonlight from a window
  } else {
    c = vec3(.34, .27, .30) + uDreamGlow * .28;
    c += vec3(.62, .52, .46) * max(0., dot(n, normalize(vec3(-.45, .75, .55))));
    float edge = pow(1. - max(0., dot(n, normalize(uEye - vWorld))), 3.);
    c += uDreamGlow * edge * .55;
  }
  vec3 way = uDream.xyz - vWorld; float d = dot(way, way);
  if (uInside < .5) c += uDreamGlow * uDream.w * (max(0., dot(n, normalize(way))) * .9 + .1) * 2.6 / (1. + d * .28);
  c *= vColor;
  float flicker = .93 + .07 * sin(uTime * 1.9 + vWorld.x * 2.);
  c = mix(c, c * .4 + vColor * flicker, min(1., vGlow) * .75) + vColor * max(0., vGlow - 1.) * .7;
  color = vec4(finish(c), 1.);
}`;

const GLASS_F = `${HEAD}${LIGHT}
in vec3 vWorld, vNormal, vColor; in float vGlow; in vec4 vShadow;
uniform vec4 uJar; uniform vec3 uGlow; uniform float uSeed, uAway; out vec4 color;
void main() {
  vec3 n = normalize(vNormal), v = normalize(vWorld - uEye), r = reflect(v, n);
  float edge = 1. - abs(dot(n, v));
  // Inside, the dream turns slowly like light smoke. A few steps through the jar are enough.
  vec3 p = vWorld - uJar.xyz; float smoke = 0.;
  for (int i = 0; i < 6; i++) {
    p += v * .3;
    float rr = length(p.xz), a = atan(p.z, p.x) + uTime * .16 + rr * 1.4 - p.y * .55;
    float inside = (1. - smoothstep(.62, 1., rr)) * smoothstep(.02, .3, p.y) * (1. - smoothstep(1.5, 2.2, p.y));
    float s = texture(uNoise, vec2(a * .1592 + uSeed, p.y * .13 - uTime * .008 + uSeed)).r * .6 + texture(uNoise, vec2(a * .3184 - uSeed, rr * .3 + p.y * .2)).g * .5;
    smoke += inside * smoothstep(.42, .85, s);
  }
  float breath = .85 + .15 * sin(uTime * .5 + uSeed * 40.);
  vec3 c = uGlow * smoke * .17 * breath * (1. - uAway * .8);
  c += uGlow * .06 * breath * (1. - uAway * .7) * exp(-pow((vWorld.y - uJar.y - 1.) * .9, 2.));
  c += (uGlow * .22 + vec3(.07, .075, .11)) * pow(edge, 2.6);
  // Reflections of the window and of a warm lamp.
  float window = 1. - smoothstep(.0, .05, abs(abs(dot(r, normalize(vec3(-.62, .38, .68))) - 1.) - .02) - .02);
  c += vec3(.20, .22, .33) * window * .5 + vec3(.5, .35, .2) * pow(max(0., dot(r, normalize(vec3(.7, .35, .62)))), 60.) * .4;
  float cover = .06 + .22 * pow(edge, 4.);
  color = vec4(pow(max(c, 0.) / (1. + c * .7), vec3(.7)), cover);
}`;

// Sparks: motes around the shelves, the stream out of the open jar and the ring around the dream.
const SPARK_V = `${HEAD}
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aFx;
uniform mat4 uView; uniform vec3 uFrom, uTo, uEye, uDreamGlow; uniform float uTime, uPixels, uFlow, uOut; out vec3 vColor;
void main() {
  vec3 p; float light, r = aFx.x, phase = aFx.y; vec3 tint = uDreamGlow;
  if (aFx.z < .5) {
    p = aPos + vec3(sin(uTime * .07 + phase * 40.), sin(uTime * .09 + phase * 70.), cos(uTime * .06 + phase * 20.)) * .8;
    light = .16 + .16 * sin(uTime * .6 + phase * 60.); tint = vec3(1., .78, .5);
  } else if (aFx.z < 1.5) {
    float k = fract(uTime * .085 + phase), a = k * 9. + phase * 44. + uTime * .3;
    vec3 above = uFrom + vec3(0., 1.9, .4);
    p = mix(mix(uFrom, above, k), mix(above, uTo, k), k);
    p += vec3(cos(a), sin(a * .7) * .5, sin(a)) * (.12 + aPos.x * .75 * k);
    light = sin(k * 3.1416) * uFlow * .85;
  } else {
    float a = phase * 6.2832 + uTime * (.12 + aPos.y * .1), d = 2.3 + aPos.x * 1.5;
    p = uTo + vec3(cos(a) * d, sin(a * 2. + aPos.z * 6.) * .55 + (aPos.y - .5) * 2.6, sin(a) * d * .7);
    light = uOut * (.45 + .4 * sin(uTime * 1.1 + phase * 90.));
  }
  gl_Position = uView * vec4(p, 1.);
  vColor = mix(tint, vec3(1., .92, .8), aPos.z * .4) * light;
  gl_PointSize = clamp(r * uPixels / max(.1, gl_Position.w), 1.5, 60.);
}`;
const SPARK_F = `${HEAD}
in vec3 vColor; out vec4 color;
void main() { float r = length(gl_PointCoord * 2. - 1.); color = vec4(vColor * (pow(max(0., 1. - r), 2.4) + (1. - smoothstep(.05, .2, r)) * .8), 1.); }`;

// The soft light behind the free dream: a round veil that always faces the camera.
const VEIL_V = `${HEAD}
uniform mat4 uView; uniform vec3 uTo, uRight, uUp; uniform float uOut; out vec2 vAt;
void main() { vAt = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4. - 1.; gl_Position = uView * vec4(uTo + (uRight * vAt.x + uUp * vAt.y) * mix(.6, 4.6, uOut), 1.); }`;
const VEIL_F = `${HEAD}
in vec2 vAt; uniform sampler2D uNoise; uniform vec3 uDreamGlow; uniform float uOut, uTime; out vec4 color;
void main() {
  float r = length(vAt); if (r > 1.) discard;
  float a = atan(vAt.y, vAt.x) * .1592;
  float s = texture(uNoise, vec2(a + r * .35 - uTime * .008, r * .4 - uTime * .012)).r * .6 + texture(uNoise, vec2(a * 2. - r * .5, r * .7 + uTime * .01)).g * .5;
  float cloud = smoothstep(.3, .85, s) * (1. - smoothstep(.35, 1., r)), core = exp(-r * r * 5.);
  color = vec4(mix(uDreamGlow, vec3(.55, .5, .8), .35) * (cloud * .26 + core * .16) * uOut, 1.);
}`;

/**
 * The dream jars. draw() returns the canvas with the finished picture, or nothing.
 * post is the golden jar of the family: { dream, fresh, open }. Its place in the picture
 * comes back in canvas.golden as [x, y, radius], parts of the width, height and height.
 */
export function jars() {
  const { canvas, gl, program, buffer, model, begin, put, end } = stage();
  const solid = program(SOLID_V, ROOM_F), glass = program(SOLID_V, GLASS_F), sparks = program(SPARK_V, SPARK_F);
  const veil = program(VEIL_V, VEIL_F), frame = program(FULL_V, FRAME_F);
  const shelves = buffer(room().data, 3, 3, 3, 2), bottle = model(jar), stopper = model(cork);
  const scenes = DREAMS.map(([, , build]) => build && model(build));
  const wings = model(sails), lamb = model(sheep), fence = model(mesh => {
    for (const x of [-0.45, 0.45]) mesh.place(move(x, -0.1, 0), () => mesh.box(0.1, 0.85, 0.1, C.beam));
    for (const y of [0.2, 0.5]) mesh.place(move(0, y, 0), () => mesh.box(1.2, 0.1, 0.07, C.beam));
  });
  const pandaTail = model(redPandaTail), merry = model(dreamCarousel), pony = model(carouselHorse);
  const mother = buffer(whale(false).data, 3, 3, 3, 2), child = buffer(whale(true).data, 3, 3, 3, 2);
  const random = randomizer(5150), motes = [];
  for (let i = 0; i < 380; i++) {
    const kind = i < 90 ? 0 : i < 250 ? 1 : 2;
    motes.push(...kind ? [random(), random(), random()] : [random() * 22 - 11, random() * 13 - 6.5, random() * 5 + 0.5], kind ? 0.16 + random() * 0.2 : 0.1 + random() * 0.1, random(), kind);
  }
  const dust = buffer(motes, 3, 3), empty = gl.createVertexArray();
  const count = COLUMNS * ROWS, places = Array.from({ length: count }, (_, i) => place(i));
  const kind = i => (i * 7 + floor(i / COLUMNS) * 3) % DREAMS.length;
  const glows = new Float32Array(places.flatMap((_, i) => GLOWS[kind(i)]));
  let golden = 0, opened = 0, shine = 0, letter = 7, before; // the golden jar, each fades from 0 to 1

  // Moves the parts of one dream. m places and scales it.
  const dream = (at, which, m, t) => {
    const thing = scenes[which];
    if (thing) put(at, thing, m);
    if (which === 0) {
      put(at, mother, chain(m, turnZ(0.08 * sin(t * 0.4)), move(0, 0.3 * sin(t * 0.5), 0)), 1);
      put(at, child, chain(m, move(1.4 + 0.5 * sin(t * 0.3), -2 + 0.3 * sin(t * 0.6 + 1), 1.6), size(0.42)), 1);
    } else if (which === 1) {
      put(at, fence, chain(m, turnY(TAU / 4)));
      for (let i = 0; i < 3; i++) { // one after the other, in a circle
        const k = ((t * 0.075 + i / 3) % 1 + 1) % 1, a = (k - 0.25) * TAU, jump = max(0, 1 - abs(k - 0.25) / 0.085);
        const [x, z] = [cos(a) * 1.35, sin(a) * 1.35 + 1.35];
        const hop = jump ? sin(jump * TAU / 4) * 1.05 : abs(sin(k * 60)) * 0.09;
        put(at, lamb, chain(m, move(x, hop, z - 0.9), turnY(-a - TAU / 4), turnZ(jump ? (k < 0.25 ? 0.3 : -0.3) * (1 - jump) : 0), size(0.72)));
      }
    } else if (which === 4) put(at, wings, chain(m, move(0, 3.35, 1.12), turnZ(-t * 0.35)));
    else if (which === 9) put(at, pandaTail, chain(m, move(0.55, 0.46, 0), turnZ(-0.2 + 0.08 * sin(t * 0.9))));
    else if (which === 10) {
      const spin = chain(m, turnY(t * 0.25));
      put(at, merry, spin);
      for (let i = 0; i < 3; i++) {
        const a = i * TAU / 3, bob = 0.48 + 0.14 * sin(t * 1.3 + i * TAU / 3);
        put(at, pony, chain(spin, move(cos(a) * 0.72, bob, sin(a) * 0.72), turnY(-a)));
      }
    }
  };

  const draw = (w, h, t, post = null) => {
    const picture = begin(w, h);
    if (!picture) return null;
    // A still picture, or the first one, shows the golden jar at once.
    const passed = before === undefined || t === before ? Infinity : max(0, t - before);
    const toward = (value, goal, seconds) => value + max(-passed / seconds, min(passed / seconds, goal - value));
    before = t;
    opened = toward(opened, post?.open ? 1 : 0, 6);
    golden = toward(golden, post || opened ? 1 : 0, 4);
    shine = toward(shine, post?.fresh ? 1 : 0, 3);
    // A dream that is still outside goes back before the next one may be chosen.
    if (post && !opened) letter = max(0, DREAM_NAMES.indexOf(post.dream));
    const { aspect, height } = picture, upright = smooth(1.2, 0.6, aspect);
    // The view wanders along the shelves. Upright it sees fewer jars, so it wanders further.
    const wander = time => (1.6 + 2.6 * upright) * sin(time * TAU / 311 + 0.4) + 0.7 * sin(time * TAU / 127);
    // The golden jar has to stay in reach of a small hand, so the view keeps close to it.
    const close = smooth(0, 1, golden), x0 = mix(wander(t), places[GOLDEN][0] + 0.7 * sin(t * TAU / 97), close), eye = [x0 + 1.4 * sin(t * TAU / 83), 1.3 + 0.8 * sin(t * TAU / 109 + 1), 16.5 + 1.1 * sin(t * TAU / 151)];
    const { view, x, y, z } = look(eye, [x0, 1.15 + 0.35 * sin(t * TAU / 173), 0]);
    const half = min(tan(0.47), max(tan(0.33), tan(0.245) / aspect));
    const camera = times(perspective(1 / half, aspect, 0.5, 80), view);

    // Which jar opens, and how far. The next dream always comes from a jar in view.
    const n = floor(t / TURN), p = t - n * TURN, middle = wander(n * TURN + 10);
    const column = max(0, min(COLUMNS - 1, Math.round(middle / STEP + (COLUMNS - 1) / 2) + [0, 1, -1, 0][n & 3])), row = [1, 0, 1, 2, 0][n % 5];
    const mail = opened > 0, chosen = mail ? GOLDEN : row * COLUMNS + column;
    const dreamOf = i => golden && i === GOLDEN ? letter : kind(i);
    const glowOf = i => i === GOLDEN ? GLOWS[dreamOf(i)].map((v, n) => mix(v, GOLD[n], close)) : GLOWS[kind(i)];
    const glow = glowOf(chosen), home = places[chosen], alone = 1 - close; // while the golden jar waits, the others stay closed
    const lift = mail ? smooth(0, 0.35, opened) : (smooth(3, 6, p) - smooth(40.5, 43.5, p)) * alone; // the cork
    const out = mail ? smooth(0.15, 1, opened) : (smooth(6, 13.5, p) - smooth(33, 40.5, p)) * alone; // the dream on its way
    const flow = mail ? smooth(0.1, 0.5, opened) : (smooth(5, 8, p) - smooth(37, 41, p)) * alone;
    const pulse = close * (0.35 + shine * (0.75 + 0.35 * sin(t * 1.4)));
    glows.set(glowOf(GOLDEN), GOLDEN * 3);
    const from = [home[0], home[1] + 1, home[2]], over = [home[0], home[1] + 4, home[2] + 1.2];
    const to = [x0 * 0.9 + 0.5 * sin(t * 0.11), 1.7 + 0.25 * sin(t * 0.23), 5.4];
    const here = [0, 1, 2].map(i => mix(mix(from[i], over[i], out), mix(over[i], to[i], out), out));

    const use = ({ p: shader, at }) => {
      gl.useProgram(shader);
      gl.uniform3fv(at.uEye ?? null, eye);
      gl.uniform1f(at.uTime ?? null, t);
      gl.uniform1i(at.uNoise ?? null, 0);
      gl.uniformMatrix4fv(at.uView ?? null, false, camera);
      gl.uniformMatrix4fv(at.uShadow ?? null, false, ONE);
      gl.uniform3fv(at.uFrom ?? null, [home[0], home[1] + 2.3, home[2]]);
      gl.uniform3fv(at.uTo ?? null, here);
      gl.uniform3fv(at.uDreamGlow ?? null, glow);
      gl.uniform1f(at.uOut ?? null, out);
      return at;
    };
    let at = use(solid);
    gl.uniform4fv(at.uJars, places.flatMap(([a, b, c], i) => [a, b + 1.05, c, (0.8 + 0.12 * sin(t * 0.5 + i * 2.1)) * (i === chosen ? 1 - out * 0.8 : 1) * (i === GOLDEN ? 1 + pulse : 1)]));
    gl.uniform3fv(at.uGlows, glows);
    gl.uniform4fv(at.uDream, [...here, out]);
    gl.uniform1f(at.uDim, 1 - out * 0.5);
    gl.uniform1f(at.uInside, 0);
    put(at, shelves, ONE);
    places.forEach(([a, b, c], i) => {
      const up = i === chosen ? lift : 0;
      put(at, stopper, chain(move(a + up * 0.95, b + 2.47 + up * 0.75 + up * 0.08 * sin(t * 0.9), c + up * 0.3), turnZ(-up * 0.55), turnY(i)));
    });
    gl.uniform1f(at.uInside, 1);
    places.forEach((spot, i) => {
      const [extent, center] = DREAMS[dreamOf(i)], own = i === chosen;
      const scale = mix(0.72, 2.5 - 0.35 * upright, own ? out : 0) / extent;
      const [a, b, c] = own ? here : [spot[0], spot[1] + 1.02 + 0.05 * sin(t * 0.6 + i * 1.7), spot[2]];
      gl.uniform3fv(at.uDreamGlow, glowOf(i));
      dream(at, dreamOf(i), chain(move(a, b, c), turnX(0.1), turnY(0.35 * sin(t * 0.13 + i) + (own ? out * 0.5 * sin(t * 0.21) : 0)), size(scale), move(0, -center, 0)), t + i * 7);
    });

    gl.enable(gl.BLEND);
    gl.depthMask(false);
    gl.depthFunc(gl.LEQUAL);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.CULL_FACE);
    gl.cullFace(gl.BACK);
    at = use(glass);
    places.forEach((spot, i) => {
      gl.uniform4fv(at.uJar, [...spot, 1]);
      gl.uniform3fv(at.uGlow, glowOf(i).map(v => v * (1 - out * 0.4) * (i === GOLDEN ? 1 + pulse * 1.6 : 1)));
      gl.uniform1f(at.uSeed, i * 0.137);
      gl.uniform1f(at.uAway, i === chosen ? out : 0);
      put(at, bottle, move(...spot));
    });
    gl.disable(gl.CULL_FACE);
    gl.blendFunc(gl.ONE, gl.ONE);
    if (out > 0) {
      at = use(veil);
      gl.uniform3fv(at.uRight, x);
      gl.uniform3fv(at.uUp, y);
      gl.uniform3fv(at.uTo, here.map((v, i) => v - z[i] * 2.2)); // behind the dream
      gl.bindVertexArray(empty);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    at = use(sparks);
    gl.uniform1f(at.uPixels, height / (2 * half));
    gl.uniform1f(at.uFlow, flow);
    gl.bindVertexArray(dust.array);
    gl.drawArrays(gl.POINTS, 0, dust.count);
    gl.blendFunc(gl.ZERO, gl.SRC_COLOR);
    use(frame);
    gl.bindVertexArray(empty);
    gl.disable(gl.DEPTH_TEST);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    const spot = places[GOLDEN].map((v, i) => i === 1 ? v + 1.2 : v), [px, py] = apply(camera, spot);
    const deep = camera[3] * spot[0] + camera[7] * spot[1] + camera[11] * spot[2] + camera[15];
    canvas.golden = post && [0.5 + px / deep / 2, 0.5 - py / deep / 2, 1.5 / half / deep / 2];
    return canvas;
  };
  return { draw, end };
}

// ── The Stone Age night ──────────────────────────────────────────────
const HEARTH = [0.6, 0, 3.2], CAVE = [4.6, 0, -1.5], DOME = 8.2;
const S = Object.fromEntries(Object.entries({
  skin: 'b98a68', tan: '9c6f52', pale: 'c49a7c', black: '2c2430', brown: '5a3b2c', grey: '9a939a', blond: 'b08a4e',
  fur: '7a5a42', spots: '4f382c', cream: 'a8906f', cat: 'b98d58', stripe: '4a3550', bone: 'd8c9a8', mammoth: '5c463d',
  paint: 'c06a3a', soot: '3b2a28', cave: '6d5650', cliff: '5a4c55', teal: '3fa79a', pink: 'c25a92', violet: '7a5bc0', jungle: '3f6a4a', reed: '557a45',
}).map(([name, hex]) => [name, rgb(hex)]));

function plain(x, z) {
  const far = hypot(x, z), near = 1 - smooth(5, 13, hypot(x - 2, z - 1));
  return (0.22 * sin(x * 0.7 + z * 0.4) + 0.18 * sin(z * 0.9 - x * 0.3)) * (1 - near * 0.8) + smooth(26, 80, far) * (3 + 2.6 * sin(x * 0.09) + 1.6 * sin(z * 0.13 + x * 0.05)) - smooth(9, 20, z) * 0.6;
}

/** A bent round shape: path(k) gives [x, y, z, radius] for k from 0 to 1. */
function tube(mesh, path, steps, sides, color, options) {
  const rings = Array.from({ length: steps + 1 }, (_, i) => {
    const k = i / steps, [x, y, z, r] = path(k), before = path(max(0, k - 0.01)), after = path(min(1, k + 0.01));
    const way = unit(sub(after, before)), side = unit(cross(abs(way[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0], way)), up = cross(way, side);
    return Array.from({ length: sides }, (_, j) => {
      const a = j / sides * TAU;
      return [0, 1, 2].map(n => [x, y, z][n] + (side[n] * cos(a) + up[n] * sin(a)) * r);
    });
  });
  for (let i = 0; i < steps; i++) for (let j = 0; j < sides; j++) {
    const n = (j + 1) % sides;
    mesh.face([rings[i][j], rings[i][n], rings[i + 1][n], rings[i + 1][j]], typeof color === 'function' ? color(i / steps, j) : shade(color, 0.92 + mesh.random() * 0.16), options);
  }
}
function leafStrip(mesh, length, width, rise, droop, color, options = {}) {
  const at = (k, s) => [k * length * (1 - droop * k * 0.25), rise * sin(k * 1.9) - droop * k * k * length * 0.45, s * width * sin(min(1, k * 1.15 + 0.08) * 3) * 0.5];
  for (let i = 0; i < 6; i++) for (const s of [-1, 1]) {
    const [a, b] = [i / 6, (i + 1) / 6], fold = p => [p[0], p[1] - 0.12 * width, p[2]];
    const points = [at(a, 0), fold(at(a, s)), fold(at(b, s)), at(b, 0)];
    mesh.face(s > 0 ? points : points.reverse(), shade(color, 0.85 + mesh.random() * 0.3), { sway: ([x]) => (x / length) ** 2 * 1.3, ...options });
  }
}
function fern(mesh, h, color = S.jungle) {
  for (let i = 0; i < 9; i++) mesh.place(turnY(i * 2.4), () => leafStrip(mesh, h * (0.8 + mesh.random() * 0.4), h * 0.24, h * 0.62, 0.9, color));
}
function palm(mesh, h) {
  tube(mesh, k => [sin(k * 1.3) * h * 0.16, k * h, 0, 0.32 - k * 0.14], 9, 7, k => shade(C.bark, floor(k * 18) % 2 ? 0.8 : 1.15));
  for (let i = 0; i < 10; i++) mesh.place(chain(move(sin(1.3) * h * 0.16, h, 0), turnY(i * 0.63 + (i % 2) * 0.2)), () => leafStrip(mesh, 2.9, 0.75, 1, 1.3, i % 2 ? S.jungle : S.reed));
}
function lightFlower(mesh, h, color) {
  tube(mesh, k => [sin(k * 2.2) * h * 0.18, k * h, 0, 0.05 - k * 0.02], 6, 5, S.reed, { sway: 0.1 });
  mesh.place(chain(move(sin(2.2) * h * 0.18, h, 0), turnZ(-0.5)), () => {
    for (let i = 0; i < 6; i++) mesh.place(turnY(i * TAU / 6), () => leafStrip(mesh, h * 0.34, h * 0.2, h * 0.2, 0.5, color, { glow: 0.55, sway: 0.1 }));
    mesh.ball(h * 0.09, h * 0.12, h * 0.09, C.cream, { glow: 1.3, sway: 0.1 }, 4);
  });
}
function hairs(mesh, r, color, count, long = 1) { // a wild mop of thick strands
  for (let i = 0; i < count; i++) {
    const a = i * 2.4, up = 1 - i / count * 1.25;
    mesh.place(chain(turnY(a), turnZ(-(1.45 - up * 1.35))), () => mesh.lathe([[r * 0.36, r * 0.55], [r * 0.24, r * (1.05 + 0.2 * long)], [0, r * (1.25 + 0.45 * long + mesh.random() * 0.25)]], 5, shade(color, 0.85 + mesh.random() * 0.4)));
  }
}
/** A sleeping head, looking towards +z: heavy brow, big nose, closed eyes, content smile. */
function head(mesh, r, skin, hair, { beard, long = 1, bone, flower } = {}) {
  mesh.ball(r, r * 0.96, r * 0.92, skin, {}, 7);
  mesh.place(move(0, -r * 0.42, r * 0.3), () => mesh.ball(r * 0.74, r * 0.5, r * 0.66, beard || skin, beard ? { rough: 0.22 } : {}, 6));
  mesh.place(move(0, -r * 0.05, r * 0.98), () => mesh.ball(r * 0.27, r * 0.22, r * 0.24, shade(skin, 1.12), {}, 5));
  mesh.place(move(0, r * 0.3, r * 0.7), () => mesh.ball(r * 0.66, r * 0.13, r * 0.26, shade(skin, 0.93), {}, 5));
  for (const s of [-1, 1]) {
    for (let i = 0; i < 4; i++) { const a = (i + 0.5) / 4 * TAU / 2; mesh.place(move(s * r * 0.4 - cos(a) * r * 0.16, r * 0.1 - sin(a) * r * 0.08, r * 0.9), () => mesh.ball(r * 0.06, r * 0.035, r * 0.04, S.black, {}, 3)); }
    mesh.place(move(s * r * 0.98, 0, 0), () => mesh.ball(r * 0.14, r * 0.24, r * 0.17, skin, {}, 4));
  }
  for (let i = 0; i < 5; i++) { const a = (i + 0.5) / 5 * TAU / 2; mesh.place(move(-cos(a) * r * 0.28, -r * 0.42 - sin(a) * r * 0.1, r * 0.94 - abs(cos(a)) * r * 0.05), () => mesh.ball(r * 0.06, r * 0.03, r * 0.04, beard ? S.soot : shade(skin, 0.45), {}, 3)); }
  mesh.place(move(0, r * 0.12, -r * 0.18), () => hairs(mesh, r * 0.95, hair, 17, long));
  if (bone) mesh.place(chain(move(-r * 0.5, r * 1.35, 0), turnZ(-TAU / 4 + 0.15)), () => mesh.lathe([[r * 0.12, 0], [r * 0.07, r * 0.15], [r * 0.07, r * 0.95], [r * 0.12, r * 1.1], [0, r * 1.15]], 6, S.bone));
  if (flower) mesh.place(chain(move(r * 0.75, r * 0.6, r * 0.55), turnX(1.1)), () => { for (let i = 0; i < 5; i++) mesh.place(turnY(i * TAU / 5), () => leafStrip(mesh, r * 0.42, r * 0.3, r * 0.1, 0.2, S.pink, { glow: 0.35, sway: 0 })); });
}
function spotted(mesh, rx, ry, rz, base = S.fur) { // a fur cover with dark spots
  mesh.ball(rx, ry, rz, base, { rough: 0.13 }, 8);
  for (let i = 0; i < 9; i++) {
    const a = i * 2.4, e = 0.35 + (i % 4) * 0.27, p = [cos(a) * cos(e) * rx, sin(e) * ry, sin(a) * cos(e) * rz];
    mesh.place(move(p[0] * 1.02, p[1] * 1.02, p[2] * 1.02), () => mesh.ball(rx * 0.09, ry * 0.08, rz * 0.1, S.spots, {}, 4));
  }
}
const limb = (mesh, from, to, r, color) => tube(mesh, k => [mix(from[0], to[0], k), mix(from[1], to[1], k) + sin(k * TAU / 2) * r * 0.5, mix(from[2], to[2], k), r * (1 - k * 0.25)], 4, 7, color);

function father(mesh) { // on his back, the big belly goes up and down
  spotted(mesh, 1.05, 0.72, 0.8);
  limb(mesh, [-0.7, 0.1, 0.55], [-0.9, -0.42, 1.25], 0.24, S.skin);
  limb(mesh, [0.7, 0, 0.3], [2, -0.38, 0.45], 0.27, S.skin);
  limb(mesh, [0.7, 0, -0.3], [1.9, -0.1, -0.4], 0.27, S.skin);
  for (const [x, y, z] of [[2.1, -0.18, 0.47], [2, 0.08, -0.42]]) mesh.place(move(x, y, z), () => mesh.ball(0.16, 0.34, 0.2, S.skin, {}, 5));
}
function baby(mesh) {
  mesh.ball(0.36, 0.24, 0.28, S.cream, { rough: 0.15 }, 6);
  mesh.place(chain(move(-0.38, 0.12, 0.05), turnY(0.3), turnX(-0.25)), () => head(mesh, 0.24, S.pale, S.brown, { long: 0.6 }));
  for (const s of [-1, 1]) mesh.place(move(0.36, -0.06, s * 0.15), () => mesh.ball(0.1, 0.07, 0.07, S.pale, {}, 4));
}
function sleeper(mesh, big, cover) { // on the side, under a fur
  spotted(mesh, 1.15 * big, 0.5 * big, 0.62 * big, cover);
  mesh.place(move(0.75 * big, -0.1 * big, 0.12 * big), () => mesh.ball(0.75 * big, 0.36 * big, 0.5 * big, shade(cover, 0.9), { rough: 0.12 }, 6));
  limb(mesh, [-0.85 * big, 0.12 * big, 0.45 * big], [-1.35 * big, -0.32 * big, 0.65 * big], 0.13 * big, S.tan);
}
function grandmother(mesh) { // sits against the wall and nods over her stick
  mesh.place(move(0, 0.55, 0), () => spotted(mesh, 0.62, 0.75, 0.55, S.cream));
  for (const s of [-1, 1]) limb(mesh, [s * 0.3, 0.3, 0.35], [s * 0.36, 0.08, 1.15], 0.17, S.tan);
  limb(mesh, [0.55, 0.85, 0.15], [0.62, 0.75, 0.75], 0.1, S.tan);
  tube(mesh, k => [0.66 + sin(k * 5) * 0.05, k * 2.5, 0.8, 0.06], 8, 6, C.bark);
  mesh.place(move(0.66, 2.55, 0.8), () => mesh.ball(0.17, 0.2, 0.17, S.teal, { glow: 0.5 }, 5));
}
function sabreCat(mesh) { // curled up like a kitten, only much bigger
  const bend = k => { const a = -0.5 + k * 3.7; return [cos(a) * 1.75, 0.62 + 0.42 * sin(k * TAU / 2), -sin(a) * 1.35, 0.3 + 0.82 * sin(min(1, k * 1.05 + 0.06) * TAU / 2) ** 0.7]; };
  tube(mesh, bend, 22, 13, (k, j) => floor(k * 22) % 4 === 1 && j !== 3 ? S.stripe : shade(S.cat, 0.9 + mesh.random() * 0.2));
  mesh.place(move(...bend(1).slice(0, 3)), () => mesh.ball(0.5, 0.55, 0.5, S.cat, {}, 6));
  tube(mesh, k => { const a = -0.35 - k * 2; return [cos(a) * (1.9 + k * 0.5), 0.25, -sin(a) * (1.6 + k * 0.6), 0.2 - k * 0.07]; }, 14, 7, k => floor(k * 14) % 3 === 1 || k > 0.88 ? S.stripe : S.cat);
}
function catHead(mesh) { // looks towards +z
  mesh.ball(0.78, 0.62, 0.7, S.cat, {}, 7);
  mesh.place(move(0, -0.16, 0.6), () => mesh.ball(0.44, 0.3, 0.34, S.bone, {}, 6));
  mesh.place(move(0, 0, 0.92), () => mesh.ball(0.14, 0.09, 0.07, S.pink, {}, 4));
  for (const s of [-1, 1]) {
    mesh.place(chain(move(s * 0.2, -0.24, 0.86), turnX(0.12), turnZ(TAU / 2)), () => mesh.lathe([[0.075, 0], [0.055, 0.28], [0, 0.58]], 6, S.bone));
    mesh.place(chain(move(s * 0.48, 0.5, -0.05), turnZ(-s * 0.4)), () => mesh.lathe([[0.24, 0], [0.2, 0.18], [0, 0.42]], 6, i => i % 2 ? S.cat : S.stripe));
    for (let i = 0; i < 5; i++) { const a = (i + 0.5) / 5 * TAU / 2; mesh.place(move(s * 0.33 - cos(a) * 0.14, 0.12 - sin(a) * 0.08, 0.62 - abs(s * 0.33 - cos(a) * 0.14) * 0.14), () => mesh.ball(0.045, 0.03, 0.04, S.black, {}, 3)); }
    for (let i = 0; i < 2; i++) mesh.place(chain(move(s * 0.62, 0.12 - i * 0.24, 0.2), turnZ(s * 0.2)), () => mesh.ball(0.18, 0.05, 0.22, S.stripe, {}, 4));
  }
  for (const x of [-0.18, 0, 0.18]) mesh.place(chain(move(x, 0.55, 0.22), turnX(0.7)), () => mesh.ball(0.05, 0.05, 0.26, S.stripe, {}, 4));
  for (const s of [-1, 1]) mesh.place(move(s * 0.45, -0.5, 0.55), () => mesh.ball(0.3, 0.2, 0.45, S.cat, {}, 5)); // the paws below
}
function mammoth(mesh) { // walks towards +x
  mesh.place(move(0, 2.7, 0), () => mesh.ball(1.9, 1.35, 1.15, S.mammoth, { rough: 0.16 }, 8));
  mesh.place(move(0.7, 3.4, 0), () => mesh.ball(1, 0.95, 0.95, S.mammoth, { rough: 0.18 }, 7));
  mesh.place(move(1.95, 3.35, 0), () => mesh.ball(0.85, 1, 0.8, shade(S.mammoth, 1.1), { rough: 0.16 }, 7));
  mesh.place(move(1.9, 4.25, 0), () => mesh.ball(0.5, 0.45, 0.5, S.spots, { rough: 0.3 }, 5));
  tube(mesh, k => [2.65 + sin(k * 2.6) * 0.5, 3.2 - k * 2.5, 0, 0.36 - k * 0.22], 9, 8, S.mammoth);
  for (const s of [-1, 1]) {
    tube(mesh, k => [2.55 + sin(k * 2.7) * 1.25, 2.75 - sin(k * 3) * 0.75 + k * 0.7, s * (0.45 + sin(k * 3.1) * 0.35), 0.15 - k * 0.12], 9, 6, S.bone);
    mesh.place(chain(move(1.7, 3.35, s * 0.85), turnZ(0.2)), () => mesh.ball(0.4, 0.55, 0.1, shade(S.mammoth, 0.8), {}, 5));
    mesh.place(move(2.55, 3.6, s * 0.52), () => mesh.ball(0.07, 0.06, 0.05, C.lamp, { glow: 0.8 }, 3));
  }
  tube(mesh, k => [-1.85 - k * 0.35, 2.9 - k * 1.2, 0, 0.1 - k * 0.04], 4, 5, S.spots);
}
const mammothLeg = mesh => mesh.lathe([[0.36, -2.1], [0.38, -1.9], [0.32, -1], [0.45, 0.2], [0, 0.4]], 8, S.mammoth, { rough: 0.08 });
// The paintings on the wall wake up in the firelight. They are flat and walk towards +x.
function painted(mesh, kindOf) {
  const flat = (...points) => mesh.face(points.map(([x, y]) => [x, y, 0]), S.paint, { glow: 0.16 });
  if (kindOf) { // a deer with big antlers
    flat([-0.6, 0.62], [0.42, 0.6], [0.5, 0.98], [-0.05, 0.92], [-0.62, 0.88]);
    flat([0.35, 0.7], [0.5, 0.62], [0.82, 1.32], [0.66, 1.38]);
    flat([0.64, 1.25], [1.02, 1.2], [1, 1.32], [0.72, 1.46]);
    for (const [a, b] of [[[0.7, 1.42], [0.45, 2]], [[0.55, 1.75], [0.25, 1.8]], [[0.74, 1.42], [0.95, 2]], [[0.86, 1.72], [1.12, 1.78]]]) flat(a, b, [b[0] + 0.05, b[1]], [a[0] + 0.07, a[1]]);
  } else {
    flat([-0.85, 0.6], [0.45, 0.62], [0.72, 1.05], [0.45, 1.42], [0, 1.52], [-0.6, 1.35], [-0.9, 1]);
    flat([0.4, 0.9], [0.8, 0.8], [1.08, 1.15], [1, 1.5], [0.7, 1.66], [0.42, 1.4]);
    flat([0.95, 1.1], [1.1, 1.15], [1.22, 0.55], [1.12, 0.5]);
    flat([0.9, 0.98], [1.38, 0.78], [1.5, 1.02], [1.34, 0.9]);
    flat([-0.86, 1.1], [-1.02, 0.72], [-0.97, 0.7], [-0.8, 0.98]);
  }
}
const paintedLeg = mesh => mesh.face([[-0.08, 0.12, 0], [0.08, 0.12, 0], [0.045, -0.62, 0], [-0.045, -0.62, 0]], S.paint, { glow: 0.16 });

function valley() {
  const mesh = new Mesh(), { random } = mesh;
  // The ground gets coarser with the distance.
  const rings = 34, sides = 72, at = (i, j) => { const n = j % sides, wild = i && i < rings, d = ((i + wild * 0.35 * sin(n * 12.9 + i * 7.3)) / rings) ** 2.1 * 118, a = (n + (i % 2) * 0.5 + wild * 0.3 * sin(n * 5.7 + i * 11.1)) / sides * TAU; const [x, z] = [2 + cos(a) * d, 1 + sin(a) * d]; return [x, plain(x, z), z]; };
  for (let i = 0; i < rings; i++) for (let j = 0; j < sides; j++) {
    const points = i ? [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)] : [at(0, 0), at(1, j + 1), at(1, j)];
    const near = hypot(points[0][0] - 2, points[0][2] - 1), pick = random();
    const green = pick < 0.3 ? C.moss : pick > 0.9 ? C.grass : S.jungle, worn = 1 - smooth(4.6, 8.2, near + pick);
    mesh.face(points, green.map((v, n) => mix(v, C.clay[n] * 0.85, worn) * (0.9 + random() * 0.04 + pick * 0.12)));
  }
  // The cave: a dome of rock that is open to the front, with a thick, broken edge.
  const wide = 20, high = 9, start = 0.93 * Math.PI, stop = 2.1 * Math.PI;
  const wall = (i, j, r) => {
    const a = mix(start, stop, i / wide), e = j / high * 1.42, wild = 0.5 + 0.5 * sin(i * 12.9 + j * 7.7), d = r * (0.95 + wild * 0.09);
    const front = max(0, e - 0.75) * 3.4; // the roof comes forward
    return [CAVE[0] + cos(a) * cos(e) * d * 1.08, sin(e) * d * 0.86 - 0.3, CAVE[2] + sin(a) * cos(e) * d + front];
  };
  for (let i = 0; i < wide; i++) for (let j = 0; j < high; j++) {
    const inner = [wall(i, j, DOME), wall(i + 1, j, DOME), wall(i + 1, j + 1, DOME), wall(i, j + 1, DOME)];
    mesh.face(inner, shade(S.cave, 0.75 + random() * 0.45));
    mesh.face([wall(i, j, DOME + 2), wall(i, j + 1, DOME + 2.4), wall(i + 1, j + 1, DOME + 2.4), wall(i + 1, j, DOME + 2)], shade(S.cliff, 0.7 + random() * 0.5));
  }
  const rock = (x, y, z, r, tone = S.cliff) => mesh.place(chain(move(x, y, z), turnY(random() * 6)), () => mesh.ball(r, r * (0.7 + random() * 0.4), r * 0.9, shade(tone, 0.8 + random() * 0.4), { rough: 0.32 }, 5));
  for (let j = 0; j <= high; j++) for (const i of [0, wide]) { const [x, y, z] = wall(i, j, DOME + 0.9); rock(x, y, z, 1.35 - j * 0.03); }
  for (let i = 0; i <= wide; i += 1) { const [x, y, z] = wall(i, high, DOME + 1); rock(x, y + 0.3, z + 0.4, 1.3); }
  for (let i = 0; i < 9; i++) { // stones hang from the roof
    const [x, y, z] = wall(3 + i * 1.7, 7, DOME - 0.4);
    mesh.place(chain(move(x, y + 0.3, z + 0.6), turnX(TAU / 2)), () => mesh.lathe([[0.32, 0], [0.18, 0.5 + random() * 0.4], [0, 1.1 + random() * 0.7]], 6, S.cave, { rough: 0.15 }));
  }
  // Hand prints, a sun and stars that somebody painted long ago.
  const onWall = (a, y, r, build) => mesh.place(chain(move(CAVE[0], y, CAVE[2]), turnY(a), move(0, 0, -r)), build);
  const dab = (x, y, rx, ry, turn = 0, tone = S.paint) => mesh.place(chain(move(x, y, 0), turnZ(turn)), () => mesh.ball(rx, ry, 0.02, tone, { glow: 0.14 }, 4));
  for (const [a, y, tone] of [[0.72, 2, S.paint], [0.79, 2.7, S.teal], [0.66, 3.1, S.bone]]) onWall(a, y, 7.05, () => {
    dab(0, 0, 0.17, 0.2, 0, tone);
    for (let i = 0; i < 5; i++) dab(sin(-0.75 + i * 0.36) * 0.34, cos(-0.75 + i * 0.36) * 0.34, 0.04, 0.16, 0.75 - i * 0.36, tone);
  });
  onWall(-0.05, 4.9, 5.7, () => { dab(0, 0, 0.32, 0.32); for (let i = 0; i < 10; i++) dab(sin(i * 0.628) * 0.6, cos(i * 0.628) * 0.6, 0.035, 0.15, -i * 0.628); });
  // Fireplace.
  for (let i = 0; i < 11; i++) rock(HEARTH[0] + cos(i * 0.571) * 0.95, 0.12, HEARTH[2] + sin(i * 0.571) * 0.95, 0.24, C.stone);
  for (let i = 0; i < 5; i++) mesh.place(chain(move(HEARTH[0], 0.1, HEARTH[2]), turnY(i * 1.26), move(0.42, 0, 0), turnZ(0.75)), () => mesh.lathe([[0.1, 0], [0.09, 0.95], [0, 1]], 6, (_, j) => j ? C.lamp : C.bark, { glow: 0.5 }));
  mesh.place(move(HEARTH[0], 0.02, HEARTH[2]), () => mesh.lathe([[0.75, 0], [0, 0.12]], 9, rgb('c2502a'), { glow: 0.9, rough: 0.2 }));
  // A home: furs to sleep on, a pile of wood, pots, bones and a drum by the wall.
  for (const [x, z, rx, rz, turn, tone] of [[6.8, 0.5, 2.9, 1.9, 0.2, S.fur], [0.2, -1.3, 2.4, 1.8, -0.2, S.cream], [3, -5.3, 1.2, 1, 0, S.stripe]]) {
    mesh.place(chain(move(x, plain(x, z) + 0.04, z), turnY(turn), size(rx, 1, rz)), () => {
      mesh.lathe(Array.from({ length: 5 }, (_, i) => [1 - i / 4, 0.1 * (1 - (1 - i / 4) ** 2)]), 16, (i, j) => shade(tone, 0.8 + ((i * 7 + j * 3) % 5) * 0.07), {});
    });
  }
  for (let i = 0; i < 7; i++) mesh.place(chain(move(-2.7 + (i % 4) * 0.36 + (i > 3) * 0.18, 0.16 + (i > 3) * 0.3, 3.3), turnY(0.9), turnX(TAU / 4)), () => mesh.lathe([[0.15, -0.8], [0.15, 0.8], [0, 0.82]], 7, C.bark, { rough: 0.08 }));
  for (const [x, z, r, tone] of [[9.6, -2.6, 0.42, S.paint], [10.4, -2.1, 0.3, C.clay], [9.9, -1.6, 0.25, S.paint]]) mesh.place(move(x, 0, z), () => {
    mesh.lathe([[r * 0.5, 0], [r, r * 0.6], [r * 0.95, r * 1.3], [r * 0.55, r * 1.7], [r * 0.62, r * 1.85], [r * 0.5, r * 1.85]], 10, (i, j) => j === 2 && i % 2 ? S.soot : tone, { rough: 0.05 });
  });
  mesh.place(move(-0.9, 0, -3.6), () => { mesh.lathe([[0.45, 0], [0.5, 0.55], [0.47, 0.62], [0, 0.63]], 12, (i, j) => j === 2 ? S.bone : j ? S.paint : C.bark); });
  for (const [x, z, a] of [[1.9, 4.6, 0.4], [-0.9, 2.2, 2]]) mesh.place(chain(move(x, 0.06, z), turnY(a), turnZ(TAU / 4)), () => mesh.lathe([[0.07, -0.4], [0.05, 0.35], [0.11, 0.42], [0, 0.48]], 6, S.bone));
  for (const [x, z, turn] of [[-1.3, 4.5, 0.5], [2.7, 4.6, -0.6]]) mesh.place(chain(move(x, 0.3, z), turnY(turn), move(0, 0, -0.8), turnX(TAU / 4)), () => mesh.lathe([[0, -0.02], [0.32, 0], [0.33, 1.7], [0, 1.72]], 9, C.bark, { rough: 0.05 }));
  // The jungle: ferns, palms, shining flowers and mushrooms frame the picture.
  const put = (x, z, turn, build) => mesh.place(chain(move(x, plain(x, z) - 0.05, z), turnY(turn)), build);
  for (const [x, z, h] of [[-8, -3, 6.5], [-11.5, 1, 7.8], [-10, -9, 8.5], [-15, -6, 9], [15.5, -1, 7.5], [17, 4, 6.4], [-19, -14, 9.5], [-6.5, -14, 7.5], [20, -7, 9]]) put(x, z, x, () => palm(mesh, h));
  for (let i = 0; i < 46; i++) {
    const side = i % 3 ? -1 : 1, x = side < 0 ? -5.2 - random() * 16 : 14 + random() * 8, z = 7 - random() * 24;
    put(x, z, random() * 6, () => fern(mesh, 1 + random() * 1.5, [S.jungle, S.reed, C.pine, C.leafy][i % 4]));
  }
  for (let i = 0; i < 26; i++) {
    const side = i % 4 ? -1 : 1, x = side < 0 ? -4.4 - random() * 10 : 13.4 + random() * 4, z = 6.5 - random() * 14;
    put(x, z, random() * 6, () => i % 5 ? lightFlower(mesh, 0.9 + random() * 1.3, [S.teal, S.pink, S.violet][i % 3]) : mushroom(mesh, 1 + random(), S.violet));
  }
  for (let i = 0; i < 420; i++) { const a = random() * TAU, d = 6 + random() * 13; put(2 + cos(a) * d, 1 + sin(a) * d, a, () => { for (const lean of [-0.4, 0.5]) mesh.place(turnY(lean), () => leafStrip(mesh, 0.16 + random() * 0.2, 0.07, 0.3 + random() * 0.2, 0.4, S.reed)); }); }
  for (let i = 0; i < 12; i++) { const a = random() * TAU, d = 9 + random() * 16, [x, z] = [cos(a) * d - 6, sin(a) * d]; if (hypot(x - CAVE[0], z - CAVE[2]) > 12 && z < 9) rock(x, plain(x, z), z, 0.5 + random() * 1.1); }
  // A sleepy volcano at the end of the valley.
  mesh.place(move(-17, 0, -62), () => mesh.lathe([[23, -1], [14, 4], [7, 9.5], [3.4, 13.4], [2.3, 13], [0, 11.8]], 18, (_, j) => j > 2 ? rgb('c2502a') : S.cliff, { rough: 0.1 }));
  for (const a of [1.1, 1.75]) mesh.place(move(-17, 0, -62), () => tube(mesh, k => { const d = 3.3 + k * 6; return [cos(a + sin(k * 7) * 0.08) * d, 13.4 - k * 7.4 + 0.3, sin(a + sin(k * 7) * 0.08) * d, 0.42 - k * 0.3]; }, 10, 5, rgb('d8622e'), { glow: 0.8 }));
  return mesh;
}
function caveLights() {
  const data = [], random = randomizer(31415);
  const add = (kind, [x, y, z], color, r, phase = random()) => data.push(x, y, z, ...color, r, phase, KIND[kind]);
  for (let i = 0; i < 900; i++) {
    const a = random() * TAU, y = random() ** 1.3 * 0.98 + 0.01, r = sqrt(1 - y * y);
    if (hypot(cos(a) * r + 0.36, y - 0.125, sin(a) * r + 0.92) < 0.08) continue;
    add('star', [cos(a) * r, y, sin(a) * r], random() < 0.25 ? [1, 0.75, 0.55] : [1, 0.93, 0.82], 0.7 + random() ** 5 * 2.6);
  }
  add('shooting', [0, 0, 0], [1, 0.9, 0.75], 3, 0);
  for (let i = 0; i < 64; i++) { const a = random() * TAU, d = random() * 0.45; add('flame', [HEARTH[0] + cos(a) * d, 0.22, HEARTH[2] + sin(a) * d], i % 3 ? [1, 0.36, 0.09] : [1, 0.62, 0.2], 0.85); }
  for (let i = 0; i < 26; i++) add('ember', [HEARTH[0], 0.6, HEARTH[2]], [1, 0.45, 0.14], 0.11);
  for (let i = 0; i < 10; i++) add('smoke', [HEARTH[0], 1.8, HEARTH[2]], [0.3, 0.24, 0.26], 1.1, i / 10);
  add('halo', [HEARTH[0], 0.9, HEARTH[2]], [1, 0.46, 0.17], 5);
  for (let i = 0; i < 44; i++) { const x = -3.5 - random() * 13, z = 7 - random() * 16; add('firefly', [x, plain(x, z) + 0.6 + random() * 2.6, z], i % 3 ? [0.75, 0.9, 0.35] : [0.35, 0.8, 0.85], 0.32); }
  for (let i = 0; i < 26; i++) add('mist', [-5 - random() * 22, 0.2, -6 - random() * 20], [0.42, 0.42, 0.6], 7 + random() * 5);
  add('halo', [-17, 14, -61], [1, 0.36, 0.14], 15);
  for (let i = 0; i < 12; i++) add('smoke', [-17, 14, -62], [0.5, 0.3, 0.3], 7, i / 12);
  for (let i = 0; i < 60; i++) add('dust', [random() * 40 - 20, random() * 12, random() * 40 - 20], [0.9, 0.72, 0.5], 0.08 + random() * 0.07);
  return data;
}

/** The Stone Age night. draw() returns the canvas with the finished picture, or nothing. */
export function cave() {
  const { canvas, gl, program, buffer, model, begin, put, end, shadows } = stage();
  const solid = program(SOLID_V, SOLID_F), sky = program(FULL_V, SKY_F), frame = program(FULL_V, FRAME_F), dots = program(POINT_V, POINT_F);
  const still = buffer(valley().data, 3, 3, 3, 2), sprites = buffer(caveLights(), 3, 3, 3), empty = gl.createVertexArray();
  const shape = Object.fromEntries(Object.entries({
    father, baby, grandmother, sabreCat, catHead, mammoth, mammothLeg, paintedLeg,
    fatherHead: mesh => head(mesh, 0.52, S.skin, S.brown, { beard: S.brown }),
    mother: mesh => sleeper(mesh, 1.02, S.fur), motherHead: mesh => head(mesh, 0.42, S.tan, S.black, { long: 1.5, bone: true }),
    boy: mesh => sleeper(mesh, 0.72, S.cream), boyHead: mesh => head(mesh, 0.36, S.skin, S.blond),
    girl: mesh => sleeper(mesh, 0.78, S.stripe), girlHead: mesh => head(mesh, 0.36, S.tan, S.black, { long: 1.3, flower: true }),
    oldHead: mesh => head(mesh, 0.4, S.pale, S.grey, { long: 1.6, bone: true }),
    paintedMammoth: mesh => painted(mesh, 0), paintedDeer: mesh => painted(mesh, 1),
    moth: mesh => mesh.ball(0.22, 0.06, 0.06, C.cream, { glow: 0.8 }, 4),
    mothWing: mesh => { mesh.face([[-0.1, 0, 0], [0.12, 0, 0], [0.34, 0, 0.46], [0, 0, 0.55]], S.teal, { glow: 0.9 }); mesh.face([[-0.12, 0, 0], [0, 0, 0], [-0.1, 0, 0.42], [-0.32, 0, 0.34]], S.violet, { glow: 0.9 }); },
  }).map(([name, build]) => [name, model(build)]));
  const sun = unit([-0.62, 0.66, -0.3]), shadowView = shadows(still, sun, [2, 0, 0], 24);

  const draw = (w, h, t) => {
    const picture = begin(w, h);
    if (!picture) return null;
    const { aspect, height } = picture, upright = smooth(1.2, 0.6, aspect);
    const around = 0.13 + 0.26 * sin(t * TAU / 251) + 0.09 * sin(t * TAU / 97 + 1);
    const away = (17.8 + 2.6 * sin(t * TAU / 187 + 2)) * mix(1, 1.12, upright);
    const aim = [mix(0.6, 2, upright) + 1.5 * sin(t * TAU / 211 + 0.5), 2.7 + 0.4 * sin(t * TAU / 163) + upright, 0];
    const eye = [aim[0] + sin(around) * away, 4.6 + 1.3 * sin(t * TAU / 199 + 0.6), cos(around) * away];
    const { view, x, y, z } = look(eye, aim);
    const half = min(tan(0.52), max(tan(0.355), tan(0.285) / aspect));
    const camera = times(perspective(1 / half, aspect, 0.5, 400), view);
    // The fire flickers softly, never fast.
    const fire = 5.2 + 0.7 * sin(t * 2.3) * sin(t * 1.1 + 1) + 0.45 * sin(t * 3.7);
    const use = ({ p, at }) => {
      gl.useProgram(p);
      gl.uniform3fv(at.uEye ?? null, eye);
      gl.uniform3fv(at.uFire ?? null, HEARTH);
      gl.uniform1f(at.uTime ?? null, t);
      gl.uniform1i(at.uNoise ?? null, 0);
      gl.uniform1i(at.uDepth ?? null, 1);
      gl.uniform3fv(at.uSun ?? null, sun);
      gl.uniform4fv(at.uLamps ?? null, [
        HEARTH[0] + 0.12 * sin(t * 1.9), 1.25, HEARTH[2] + 0.12 * cos(t * 1.6), fire, 4.4, 3.2, -1.6, fire * 0.62,
        7.2, 2.1, 1.9, fire * 0.3, 14, 1.6, 3, 0.35, -17, 15, -60, 4,
      ]);
      gl.uniformMatrix4fv(at.uView ?? null, false, camera);
      gl.uniformMatrix4fv(at.uShadow ?? null, false, shadowView);
      return at;
    };
    let at = use(solid);
    put(at, still, ONE);
    const breath = (pace, phase) => sin(t * pace + phase);

    // The family. Everybody breathes at their own pace.
    const papa = chain(move(5.4, 0.68, 0.6), turnY(0.35)), belly = 1 + 0.07 * breath(0.95, 0);
    put(at, shape.father, chain(papa, size(1, belly, 1)));
    put(at, shape.fatherHead, chain(papa, move(-1.35, 0.02 + 0.03 * breath(0.95, 0.4), 0.05), turnY(-0.35), turnZ(0.35), turnX(-0.55)));
    put(at, shape.baby, chain(papa, move(0.05, 0.72 * belly + 0.17, 0.05), turnZ(0.05 * breath(0.95, 0.5))));
    const mama = chain(move(8.6, 0.42, -0.6), turnY(-0.25));
    put(at, shape.mother, chain(mama, size(1, 1 + 0.05 * breath(0.8, 1), 1)));
    put(at, shape.motherHead, chain(mama, move(-1.42, -0.02, 0.15), turnY(0.1), turnZ(0.5)));
    const boy = chain(move(7.6, 0.3, 1.7), turnY(0.15));
    put(at, shape.boy, chain(boy, size(1, 1 + 0.06 * breath(1.1, 2), 1)));
    put(at, shape.boyHead, chain(boy, move(-1.05, 0.05, 0.1), turnY(0.15), turnZ(0.6)));
    const old = chain(move(2.9, 0, -5.9), turnY(0.12));
    put(at, shape.grandmother, old);
    put(at, shape.oldHead, chain(old, move(0, 1.55 + 0.03 * breath(0.7, 0), 0.12), turnX(0.32 + 0.09 * breath(0.35, 0))));

    // The sabre-toothed cat, with the girl asleep against its side.
    const cat = chain(move(-0.4, 0, -1.6), turnY(-0.15), size(1.12)), purr = 1 + 0.035 * breath(0.6, 1);
    put(at, shape.sabreCat, chain(cat, size(1 + (purr - 1) * 0.5, purr, 1 + (purr - 1) * 0.5)));
    put(at, shape.catHead, chain(cat, move(-1, 0.66 + 0.02 * breath(0.6, 1.4), 1.5), turnY(-0.2), turnZ(0.1), size(1 + 0.004 * breath(0.6, 0))));
    const girl = chain(move(2.35, 0.4, -0.5), turnY(0.5), turnZ(-0.16));
    put(at, shape.girl, chain(girl, size(1, 1 + 0.05 * breath(0.9, 3), 1)));
    put(at, shape.girlHead, chain(girl, move(-1.1, 0.22, 0.12), turnY(-0.3), turnZ(0.45)));

    // Painted animals walk along the wall while the fire burns.
    for (let i = 0; i < 5; i++) {
      const deer = i % 2, span = 1.75, a = 0.85 - (((t * 0.0085 + i * 0.2) % 1 + 1) % 1) * span, step = t * 1.5 + i * 2;
      const scale = (deer ? 0.72 : 0.85) * smooth(0.86, 0.7, a) * smooth(-0.9, -0.75, a);
      if (scale < 0.02) continue;
      const spot = chain(move(CAVE[0], 2.5 + (i % 3) * 0.75 + 0.03 * sin(step * 2), CAVE[2]), turnY(a), move(0, 0, -(6.75 - (i % 3) * 0.42)), size(scale));
      put(at, deer ? shape.paintedDeer : shape.paintedMammoth, spot);
      for (let leg = 0; leg < 4; leg++) put(at, shape.paintedLeg, chain(spot, move([-0.62, -0.42, 0.22, 0.38][leg], 0.62, 0), turnZ(0.38 * sin(step + leg * 1.7))));
    }

    // Mammoths cross the valley in the mist.
    for (let i = 0; i < 3; i++) {
      const way = (((t * 0.0023 + 0.27 - i * 0.05) % 1) + 1) % 1, px = -62 + way * 124, pz = -27 - i * 2.6 + 3 * sin(px * 0.06), scale = [1.35, 1.2, 0.62][i], step = t * 0.85 + i * 1.3;
      const here = chain(move(px, plain(px, pz) + 0.08 * abs(sin(step)), pz), turnY(-0.18 * cos(px * 0.06)), size(scale));
      put(at, shape.mammoth, chain(here, turnZ(0.012 * sin(step * 2))));
      for (let leg = 0; leg < 4; leg++) put(at, shape.mammothLeg, chain(here, move(leg < 2 ? -1.05 : 1.05, 2.1, leg % 2 ? 0.6 : -0.6), turnZ(0.3 * sin(step + [0, TAU / 2, TAU / 4, TAU * 0.75][leg]))));
    }

    // Big shining moths over the flowers.
    for (let i = 0; i < 6; i++) {
      const k = t * (0.09 + i * 0.011) + i * 2.1, px = -7.5 + 3.8 * sin(k) - (i % 3), pz = 1.5 + 3.4 * cos(k * 0.8 + i), py = 3 + 1.2 * sin(k * 1.3 + i) + (i % 2) * 1.3;
      const here = chain(move(px, py, pz), turnY(-k * 0.9 + i), turnZ(0.2), size(0.85)), flap = 0.55 + 0.5 * sin(t * 3.4 + i * 1.9);
      put(at, shape.moth, here);
      for (const s of [1, -1]) put(at, shape.mothWing, chain(here, size(1, 1, s), turnX(-flap)));
    }

    gl.depthFunc(gl.LEQUAL);
    gl.depthMask(false);
    gl.bindVertexArray(empty);
    at = use(sky);
    gl.uniform3fv(at.uRight, x);
    gl.uniform3fv(at.uUp, y);
    gl.uniform3fv(at.uBack, z);
    gl.uniform2f(at.uLens, half * aspect, half);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    at = use(dots);
    gl.uniform1f(at.uPixels, height / (2 * half));
    gl.bindVertexArray(sprites.array);
    gl.drawArrays(gl.POINTS, 0, sprites.count);
    gl.blendFunc(gl.ZERO, gl.SRC_COLOR);
    use(frame);
    gl.bindVertexArray(empty);
    gl.disable(gl.DEPTH_TEST);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    return canvas;
  };
  return { draw, end };
}

// ── The night reef: a sea turtle and her little one asleep on the sand ──
const R = Object.fromEntries(Object.entries({
  sand: '6f6a5c', silt: '4f5352', rock: '4a4f5c', shell: '7a5c38', plate: 'a07a44', skin: '8a9c74', belly: 'b9ad86',
  kelp: '4c6a3c', kelpy: '657d40', coral: 'c0607a', peach: 'd48a66', lilac: '9a72c8', teal: '3fb2a8', mint: '7ad6b8',
  jelly: 'b48ce0', pale: 'cfe6f0', fish: '9fb4c0', manta: '3c4660', clam: '6c6286', pearl: 'f0e6d2',
}).map(([name, hex]) => [name, rgb(hex)]));
const NEST = [0.4, 0, 0.6], LITTLE = [-1.2, 3.6]; // the mother lies in a hollow, her little one beside her

function seabed(x, z) {
  const far = hypot(x, z);
  return 0.24 * sin(x * 0.55 + z * 0.3) + 0.16 * sin(z * 0.8 - x * 0.45) + 0.05 * sin(x * 2.3 + z * 1.7)
    - 0.22 * exp(-((x - NEST[0]) ** 2 + (z - NEST[2]) ** 2) / 9) + smooth(18, 70, far) * (4 + 3 * sin(x * 0.08 + 1) + 2 * sin(z * 0.11));
}

/** The resting turtle, looking along +x: a high shell with clear plates and a pale rim, a round sleepy head, broad flippers. */
function turtle(mesh, k = 1) {
  const A = 1.55, B = 1.2, H = 0.82, base = 0.34;
  const dome = (x, z) => H * sqrt(max(0, 1 - (x / A) ** 2 - (z / B) ** 2));
  const onShell = (x, z, draw) => { // lies flat on the dome
    const e = 0.04, dx = (dome(x + e, z) - dome(x - e, z)) / (2 * e), dz = (dome(x, z + e) - dome(x, z - e)) / (2 * e);
    mesh.place(chain(move(x, base + dome(x, z), z), turnZ(Math.atan(dx)), turnX(-Math.atan(dz))), draw);
  };
  mesh.place(size(k), () => {
    mesh.place(move(0.05, 0.2, 0), () => mesh.ball(1.55, 0.24, 1.15, R.belly, {}, 6));
    mesh.place(move(0, base, 0), () => mesh.ball(A, H, B, shade(R.shell, 0.55), {}, 8));
    // Plates: a row along the back and four on each side, each with a lighter middle.
    const plates = [[-1, 0, 0.3], [-0.34, 0, 0.32], [0.32, 0, 0.32], [0.95, 0, 0.28]];
    for (const s of [-1, 1]) for (const x of [-0.78, 0, 0.74]) plates.push([x, s * 0.66, 0.3]);
    for (const [i, [x, z, r]] of plates.entries()) onShell(x, z, () => {
      mesh.ball(r, 0.06, r * 0.88, shade(R.plate, 0.85 + (i % 3) * 0.08), {}, 6);
      mesh.place(move(0, 0.035, 0), () => mesh.ball(r * 0.55, 0.04, r * 0.48, shade(R.plate, 1.3), {}, 5));
    });
    for (let i = 0; i < 22; i++) { // the pale rim
      const a = i / 22 * TAU;
      mesh.place(chain(move(cos(a) * A * 0.98, base + 0.02, sin(a) * B * 0.98), turnY(-a - TAU / 4)), () => mesh.ball(0.26, 0.09, 0.17, shade(R.belly, 1.05 + (i % 2) * 0.12), {}, 4));
    }
    // Neck and a round head, a little raised, eyes shut, a soft smile.
    mesh.place(chain(move(1.45, 0.34, 0), turnZ(0.25)), () => mesh.ball(0.55, 0.28, 0.33, R.skin, {}, 6));
    mesh.place(chain(move(2.05, 0.52, 0), turnZ(0.12)), () => {
      mesh.ball(0.52, 0.42, 0.44, R.skin, {}, 7);
      for (const [x, y, z, r] of [[0.1, 0.25, 0.2, 0.09], [-0.2, 0.18, -0.26, 0.07], [0.25, 0.05, -0.33, 0.06], [-0.15, 0.3, 0.05, 0.08]]) {
        mesh.place(move(x, y, z), () => mesh.ball(r, r * 0.35, r, shade(R.skin, 1.35), {}, 4)); // freckles
      }
      for (const s of [-1, 1]) for (let i = 0; i < 6; i++) { // closed eyes: little arcs
        const a = (i + 0.5) / 6 * Math.PI;
        mesh.place(move(0.24 - cos(a) * 0.1, 0.14 - sin(a) * 0.04, s * 0.39), () => mesh.ball(0.034, 0.024, 0.03, S.black, {}, 3));
      }
      for (let i = 0; i < 7; i++) { // the smile
        const a = (i / 6 - 0.5) * 1.6;
        mesh.place(move(0.44 + cos(a) * 0.02, -0.1 + (1 - cos(a)) * 0.08, sin(a) * 0.2), () => mesh.ball(0.025, 0.016, 0.03, shade(S.black, 1.5), {}, 3));
      }
    });
    // Broad front flippers lying on the sand, small back ones, a short tail.
    for (const s of [-1, 1]) {
      mesh.place(chain(move(0.9, 0.12, s * 0.95), turnY(-s * 0.75), turnZ(-0.1)), () => {
        mesh.place(move(0.7, 0, 0), () => mesh.ball(0.95, 0.08, 0.34, R.skin, {}, 6));
        for (let i = 0; i < 3; i++) mesh.place(move(0.3 + i * 0.42, 0.06, 0), () => mesh.ball(0.14, 0.03, 0.12, shade(R.skin, 1.35), {}, 4));
      });
      mesh.place(chain(move(-1.25, 0.14, s * 0.75), turnY(s * 2.3)), () => mesh.place(move(0.35, 0, 0), () => mesh.ball(0.45, 0.07, 0.24, R.skin, {}, 5)));
    }
    mesh.place(move(-1.7, 0.14, 0), () => mesh.ball(0.3, 0.08, 0.1, R.skin, {}, 4));
  });
}

function kelp(mesh, h, lean) {
  tube(mesh, k => [sin(k * 2.4 + lean) * 0.5 * k, k * h, cos(k * 1.7 + lean) * 0.4 * k, 0.07], 12, 4, R.kelp, { sway: ([, y]) => (y / h) ** 1.4 * h * 0.55 });
  for (let i = 1; i < 11; i++) {
    const k = i / 11, [x, y, z] = [sin(k * 2.4 + lean) * 0.5 * k, k * h, cos(k * 1.7 + lean) * 0.4 * k];
    mesh.place(chain(move(x, y, z), turnY(i * 2.3 + lean), turnZ(0.7)), () => leafStrip(mesh, 0.9 + mesh.random() * 0.5, 0.36, 0.1, 0.3, i % 2 ? R.kelp : R.kelpy, { sway: k ** 1.4 * h * 0.55 }));
  }
}
function coral(mesh, depth, r, tone, glow) { // branches that fork and end in shining tips
  if (!depth) { mesh.ball(r * 1.6, r * 1.6, r * 1.6, shade(tone, 1.3), { glow }, 3); return; }
  const l = 0.55 + depth * 0.18;
  mesh.lathe([[r, 0], [r * 0.75, l]], 5, tone, {});
  for (let i = 0; i < 2 + (depth > 2); i++) mesh.place(chain(move(0, l, 0), turnY(i * 2.4 + depth), turnZ(0.45 + mesh.random() * 0.3)), () => coral(mesh, depth - 1, r * 0.75, tone, glow));
}
function anemone(mesh, r, tone) {
  mesh.lathe([[r * 0.8, 0], [r, r * 0.6], [r * 0.9, r * 1.1], [0, r * 1.15]], 8, R.rock, {});
  for (let i = 0; i < 22; i++) {
    const a = i * 2.4, d = sqrt((i + 0.5) / 22) * r * 0.85, l = r * (1.3 + mesh.random() * 0.6);
    tube(mesh, k => [cos(a) * (d + k * l * 0.35), r * 1.1 + sin(k * 2.6) * l * 0.7, sin(a) * (d + k * l * 0.35), r * 0.07 * (1 - k * 0.6)], 4, 4,
      k => shade(tone, 0.7 + k * 0.8), { glow: 0.55, sway: ([, y]) => max(0, y - r) * 0.7 });
  }
}
function clam(mesh) {
  const half = top => mesh.lathe(Array.from({ length: 6 }, (_, i) => { const a = i / 5 * TAU / 4; return [i === 5 ? 0 : cos(a) * 1.1, sin(a) * 0.42 * (top ? 1 : -1)]; }), 14,
    (i) => shade(R.clam, i % 2 ? 0.8 : 1.15), {});
  mesh.place(size(1, 1, 0.75), () => half(false));
  mesh.place(chain(move(-0.95, 0, 0), turnZ(-0.55), move(0.95, 0, 0), size(1, 1, 0.75)), () => half(true));
  mesh.place(move(0.15, 0.02, 0), () => mesh.ball(0.26, 0.26, 0.26, R.pearl, { glow: 1.6 }, 6));
}

function reefWorld() {
  const mesh = new Mesh(), { random } = mesh;
  const rings = 30, sides = 64, at = (i, j) => {
    const n = j % sides, wild = i && i < rings, d = ((i + wild * 0.35 * sin(n * 12.9 + i * 7.3)) / rings) ** 2.1 * 100, a = (n + (i % 2) * 0.5 + wild * 0.3 * sin(n * 5.7 + i * 11.1)) / sides * TAU;
    const [x, z] = [cos(a) * d, sin(a) * d]; return [x, seabed(x, z), z];
  };
  for (let i = 0; i < rings; i++) for (let j = 0; j < sides; j++) {
    const points = i ? [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)] : [at(0, 0), at(1, j + 1), at(1, j)];
    const pick = random();
    mesh.face(points, shade(pick < 0.25 ? R.silt : R.sand, 0.82 + random() * 0.12 + pick * 0.1));
  }
  const rock = (x, z, r, tall = 0.8) => mesh.place(chain(move(x, seabed(x, z) - r * 0.2, z), turnY(random() * 6)), () => mesh.ball(r, r * (tall + random() * 0.3), r * 0.9, shade(R.rock, 0.75 + random() * 0.4), { rough: 0.3 }, 5));
  // A ring of rocks behind the nest, an arch of stone over it.
  for (let i = 0; i < 14; i++) { const a = 0.25 + i * 0.2, d = 7.5 + 1.2 * sin(i * 3.1); rock(cos(a) * d, -sin(a) * d * 0.9 - 1, 1 + random() * 1.1); }
  for (let i = 0; i < 9; i++) { const k = i / 8, a = k * Math.PI; rock(-5.6 + cos(a) * -2.4, -4 + i * 0.05, 0.9 - sin(a) * 0.15); mesh.place(move(-5.6 - cos(a) * 2.4, sin(a) * 3.6 + 0.3, -4), () => mesh.ball(0.85, 0.7, 0.8, shade(R.rock, 0.8 + random() * 0.3), { rough: 0.3 }, 5)); }
  for (let i = 0; i < 22; i++) { const a = random() * TAU, d = 12 + random() * 22; rock(cos(a) * d, sin(a) * d, 0.8 + random() * 2.2); }
  // Corals in groups, kelp behind them, anemones near the nest.
  const tones = [[R.coral, 0.5], [R.peach, 0.35], [R.lilac, 0.6], [R.teal, 0.7]];
  for (let i = 0; i < 26; i++) {
    const a = 0.15 + random() * 2.85, d = 5.2 + random() * 5, x = cos(a) * d * 1.2, z = -sin(a) * d * 0.7 - 1, [tone, glow] = tones[i % 4];
    mesh.place(chain(move(x, seabed(x, z) - 0.1, z), turnY(random() * 6), size(0.35 + random() * 0.4)), () => coral(mesh, 3 + (i % 2), 0.16, tone, glow));
  }
  for (let i = 0; i < 34; i++) {
    const a = (i % 5 ? 0.1 + random() * 2.9 : 3.4 + random() * 2.6), d = 9 + random() * 10, x = cos(a) * d * 1.2, z = -sin(a) * d - 2;
    if (z > 4 && abs(x) < 12) continue; // never right in front of the camera
    mesh.place(move(x, seabed(x, z), z), () => kelp(mesh, 5 + random() * 7, random() * 6));
  }
  for (const [x, z, r, tone] of [[5.6, 1.4, 0.55, R.mint], [6.3, 0.4, 0.4, R.coral], [-3.4, 3.4, 0.5, R.lilac], [-2.6, 4.2, 0.32, R.teal]]) mesh.place(move(x, seabed(x, z) - 0.1, z), () => anemone(mesh, r, tone));
  mesh.place(chain(move(-3.3, seabed(-3.3, 1.4) + 0.15, 1.4), turnY(0.6)), () => clam(mesh));
  for (let i = 0; i < 160; i++) { // sea grass
    const a = random() * TAU, d = 3 + random() * 9, x = cos(a) * d, z = sin(a) * d, h = 0.4 + random() * 0.7;
    if (hypot(x - NEST[0], z - NEST[2]) < 3.2 || hypot(x - LITTLE[0], z - LITTLE[1]) < 1.2) continue;
    mesh.place(chain(move(x, seabed(x, z), z), turnY(random() * 6)), () => mesh.face([[-0.05, 0, 0], [0.05, 0, 0], [0.02 + random() * 0.1, h, 0]], shade(R.kelpy, 0.7 + random() * 0.4), { sway: ([, y]) => y * 0.9 }));
  }
  for (let i = 0; i < 9; i++) { // starfish and shells in the sand
    const a = random() * TAU, d = 2.8 + random() * 4, x = cos(a) * d, z = sin(a) * d;
    mesh.place(chain(move(x, seabed(x, z) + 0.02, z), turnY(random() * 6)), () => {
      if (i % 2) for (let n = 0; n < 5; n++) mesh.place(turnY(n * TAU / 5), () => mesh.face([[0, 0.05, -0.07], [0.34, 0.02, 0], [0, 0.05, 0.07]], R.peach, { glow: 0.15 }));
      else mesh.ball(0.16, 0.08, 0.12, R.belly, {}, 4);
    });
  }
  return mesh;
}

function jellyfish(mesh) {
  mesh.lathe([[0.75, 0], [0.98, 0.18], [0.92, 0.55], [0.62, 0.92], [0, 1.06]], 12, (i, j) => shade(R.jelly, 0.75 + j * 0.12), { glow: 0.85 });
  mesh.place(move(0, 0.35, 0), () => mesh.ball(0.5, 0.4, 0.5, R.pale, { glow: 1.9 }, 5));
  for (let i = 0; i < 9; i++) {
    const a = i / 9 * TAU, r = i % 3 ? 0.62 : 0.2, l = i % 3 ? 2.6 : 1.5;
    tube(mesh, k => [cos(a) * r + sin(k * 7 + i) * 0.12 * k, -k * l, sin(a) * r + cos(k * 6 + i) * 0.12 * k, 0.04 * (1 - k * 0.7)], 8, 3, R.jelly, { glow: 0.7, sway: ([, y]) => -y * 0.5 });
  }
}
function fish(mesh) {
  mesh.ball(0.32, 0.12, 0.06, R.fish, { glow: 0.35 }, 5);
  mesh.face([[-0.24, 0, 0], [-0.5, 0.13, 0], [-0.5, -0.13, 0]], R.teal, { glow: 0.6 });
  mesh.place(move(0.05, 0.02, 0), () => mesh.ball(0.2, 0.025, 0.065, R.mint, { glow: 1.1 }, 3));
}
function mantaBody(mesh) {
  mesh.ball(1, 0.26, 0.85, R.manta, {}, 6);
  mesh.place(move(0.85, -0.02, 0), () => { for (const s of [-1, 1]) mesh.place(move(0, 0, s * 0.35), () => mesh.ball(0.38, 0.07, 0.07, R.manta, {}, 3)); });
  mesh.place(move(-0.9, 0, 0), () => tube(mesh, k => [-k * 2.6, sin(k * 3) * 0.1, 0, 0.06 * (1 - k)], 6, 3, R.manta));
  for (let i = 0; i < 6; i++) mesh.place(move(-0.3 + i * 0.18, 0.2, (i % 2 - 0.5) * 0.5), () => mesh.ball(0.04, 0.02, 0.04, R.mint, { glow: 1.2 }, 3));
}
function mantaWing(mesh) {
  mesh.face([[0.8, 0, 0], [-0.9, 0, 0.1], [-0.3, 0, 2.6], [0.35, 0, 1.4]], R.manta);
  mesh.face([[0.6, 0.01, 0.5], [-0.5, 0.01, 0.6], [-0.2, 0.01, 2], [0.2, 0.01, 1.2]], shade(R.teal, 0.6), { glow: 0.25 });
}

function reefLights() {
  const data = [], random = randomizer(27182);
  const add = (kind, [x, y, z], color, r, phase = random()) => data.push(x, y, z, ...color, r, phase, KIND[kind]);
  for (let i = 0; i < 260; i++) add('dust', [random() * 40 - 20, random() * 14 - 2, random() * 40 - 20], [0.55, 0.72, 0.78], 0.07 + random() * 0.07);
  for (let i = 0; i < 70; i++) { const a = random() * TAU, d = 2 + random() * 12, x = cos(a) * d, z = sin(a) * d; add('firefly', [x, seabed(x, z) + 0.6 + random() * 4, z], i % 3 ? [0.3, 0.85, 0.8] : [0.6, 0.45, 0.95], 0.22); }
  const pearl = [-3.3 + cos(0.6) * 0.15, seabed(-3.3, 1.4) + 0.4, 1.4 - sin(0.6) * 0.15];
  add('halo', pearl, [0.95, 0.85, 0.7], 2.6);
  for (let i = 0; i < 18; i++) add('ember', [-3.1, seabed(-3.1, 1.4) + 0.6, 1.3], [0.5, 0.75, 0.85], 0.12); // bubbles from the clam
  for (let i = 0; i < 14; i++) add('ember', [NEST[0] + 2.4, seabed(NEST[0] + 2.4, NEST[2] + 1.45) + 1.3, NEST[2] + 1.45], [0.45, 0.65, 0.75], 0.09); // the turtle breathes out
  for (const [x, z, color] of [[5.6, 1.4, [0.3, 0.9, 0.7]], [-3.4, 3.4, [0.6, 0.45, 0.95]], [6.3, 0.4, [0.9, 0.4, 0.5]]]) add('halo', [x, seabed(x, z) + 0.9, z], color, 2.2);
  for (let i = 0; i < 12; i++) add('mist', [random() * 30 - 15, 0.2, -8 - random() * 16], [0.12, 0.22, 0.34], 6 + random() * 5);
  return { data, pearl };
}

// Under water the night is blue-green and the light comes down through the waves.
const DEEP_LIGHT = LIGHT
  .replace(/const vec3 HORIZON = [^;]*;/, 'const vec3 HORIZON = vec3(.003, .016, .05);')
  .replace(/const vec3 ZENITH = [^;]*;/, 'const vec3 ZENITH = vec3(.015, .06, .12);')
  .replace(/vec3 haze\(vec3 c, vec3 world\) \{[\s\S]*?\n\}/, `vec3 haze(vec3 c, vec3 world) {
  float far = distance(world, uEye), up = normalize(world - uEye).y;
  vec3 water = mix(vec3(.001, .005, .024), vec3(.008, .036, .085), smoothstep(-.5, .7, up));
  return mix(c, water, 1. - exp(-far * .045));
}
float caustic(vec3 p) {
  vec2 q = p.xz * .16;
  float a = texture(uNoise, q + vec2(uTime * .009, uTime * .006)).r, b = texture(uNoise, q * 1.4 - vec2(uTime * .007, -uTime * .01)).g;
  return pow(max(0., 1. - abs(a - b) * 6.), 4.);
}`);
const swap = (text, pairs) => pairs.reduce((s, [a, b]) => { if (!s.includes(a)) throw Error(`missing: ${a}`); return s.replace(a, b); }, text);
const DEEP_F = swap(SOLID_F, [
  [LIGHT, DEEP_LIGHT],
  ['vec3 c = vec3(.50, .47, .72) * max(0., dot(n, uSun)) * light * 1.05;', 'vec3 c = vec3(.2, .42, .48) * max(0., dot(n, uSun)) * light * (.5 + 1.6 * caustic(vWorld));'],
  ['c += mix(vec3(.085, .05, .07), vec3(.075, .088, .19), n.y * .5 + .5);', 'c += mix(vec3(.02, .04, .06), vec3(.04, .1, .13), n.y * .5 + .5);'],
  ['c += vec3(.20, .13, .11) * max(0., dot(n, normalize(vec3(.35, .25, .9)))) * .55;', 'c += vec3(.03, .07, .08) * max(0., dot(n, normalize(vec3(.35, .25, .9))));'],
  ['c += vec3(1., .5, .19) * uLamps[i].w', 'c += (i == 0 ? vec3(.9, .75, .55) : vec3(.55, .5, .95)) * uLamps[i].w'],
  ['c *= vColor * mix(.42, 1., smoothstep(-7.5, -.5, vWorld.y));', 'c *= vColor;'],
  ['c += vec3(.34, .29, .36) * edge', 'c += vec3(.12, .3, .34) * edge'],
]);
// Looking up: the moving surface with the moon behind it, and the deep below.
const SEA_F = `${HEAD}${DEEP_LIGHT}
in vec2 vAt; uniform vec3 uRight, uUp, uBack; uniform vec2 uLens; out vec4 color;
const vec3 TOP = normalize(vec3(-.3, 1., -.45));
void main() {
  vec3 d = normalize(uRight * vAt.x * uLens.x + uUp * vAt.y * uLens.y - uBack);
  vec3 c = mix(vec3(.001, .005, .024), vec3(.008, .036, .085), smoothstep(-.5, .7, d.y));
  float window = smoothstep(.62, .8, d.y);
  vec2 at = d.xz / max(d.y, .2);
  float wave = texture(uNoise, at * .25 + uTime * .006).r * .6 + texture(uNoise, at * .6 - uTime * .009).g * .4;
  c += vec3(.03, .09, .1) * window * (.6 + wave);
  float m = max(0., dot(d, TOP));
  c += vec3(.26, .32, .3) * pow(m, 160. + wave * 200.) + vec3(.05, .1, .1) * pow(m, 12.);
  color = vec4(finish(c), 1.);
}`;
// Shafts of moonlight, added over everything and fading with the depth.
const RAYS_F = `${HEAD}${DEEP_LIGHT}
in vec2 vAt; uniform vec3 uRight, uUp, uBack; uniform vec2 uLens; out vec4 color;
void main() {
  vec3 d = normalize(uRight * vAt.x * uLens.x + uUp * vAt.y * uLens.y - uBack);
  float a = atan(d.x + .3, -d.z - .45) * 2.2;
  float shaft = texture(uNoise, vec2(a * .25 + uTime * .0018, .5)).r * texture(uNoise, vec2(a * .61 - uTime * .0012, .2)).g;
  float k = smoothstep(.18, .42, shaft) * smoothstep(-.3, .5, d.y) * (1. - smoothstep(.6, .95, d.y));
  color = vec4(vec3(.022, .05, .052) * k, 1.);
}`;

/** The night reef. draw() returns the canvas with the finished picture, or nothing. */
export function reef() {
  const { canvas, gl, program, buffer, model, begin, put, end, shadows } = stage();
  const solid = program(SOLID_V, DEEP_F), sea = program(FULL_V, SEA_F), rays = program(FULL_V, RAYS_F), frame = program(FULL_V, FRAME_F), dots = program(POINT_V, POINT_F);
  const lights = reefLights();
  const still = buffer(reefWorld().data, 3, 3, 3, 2), sprites = buffer(lights.data, 3, 3, 3), empty = gl.createVertexArray();
  const shape = Object.fromEntries(Object.entries({
    mother: mesh => turtle(mesh, 1.35), little: mesh => turtle(mesh, 0.46), jellyfish, fish, mantaBody, mantaWing,
  }).map(([name, build]) => [name, model(build)]));
  const sun = unit([-0.3, 1, -0.45]), shadowView = shadows(still, sun, [0, 0, 0], 22);
  const school = Array.from({ length: 22 }, (_, i) => [sin(i * 12.9) * 0.9, sin(i * 7.7) * 0.6, sin(i * 4.1) * 0.9, (i * 0.37) % 1]);

  const draw = (w, h, t) => {
    const picture = begin(w, h);
    if (!picture) return null;
    const { aspect, height } = picture, upright = smooth(1.2, 0.6, aspect);
    const around = -0.15 + 0.3 * sin(t * TAU / 263) + 0.1 * sin(t * TAU / 101 + 1);
    const away = (14.5 + 2 * sin(t * TAU / 193 + 2)) * mix(1, 1.2, upright);
    const aim = [0.6 * sin(t * TAU / 217), 2.2 + 0.4 * sin(t * TAU / 171) + upright * 1.2, -0.5];
    const eye = [aim[0] + sin(around) * away, 3.4 + 1 * sin(t * TAU / 207 + 0.6), cos(around) * away];
    const { view, x, y, z } = look(eye, aim);
    const half = min(tan(0.52), max(tan(0.36), tan(0.29) / aspect));
    const camera = times(perspective(1 / half, aspect, 0.4, 300), view);
    const jellies = Array.from({ length: 6 }, (_, i) => {
      if (!i) return [NEST[0] + 0.6 * sin(t * 0.04), 4.3 + 0.5 * sin(t * 0.12), NEST[2] + 1.2 + 0.6 * cos(t * 0.05)];
      const k = t * 0.035 + i * 1.7, r = 4.5 + (i % 3) * 2.2;
      return [cos(k + i) * r - 1, 4.2 + (i % 3) * 1.3 + 1.2 * sin(t * 0.12 + i * 2) + 0.25 * sin(t * 0.7 + i), sin(k + i) * r * 0.7 - 2.5 - (i % 2) * 3];
    });
    const use = ({ p, at }) => {
      gl.useProgram(p);
      gl.uniform3fv(at.uEye ?? null, eye);
      gl.uniform3fv(at.uFire ?? null, [0, -50, 0]);
      gl.uniform1f(at.uTime ?? null, t);
      gl.uniform1i(at.uNoise ?? null, 0);
      gl.uniform1i(at.uDepth ?? null, 1);
      gl.uniform3fv(at.uSun ?? null, sun);
      gl.uniform4fv(at.uLamps ?? null, [
        ...lights.pearl, 1.4 + 0.15 * sin(t * 0.5),
        ...jellies.slice(0, 4).flatMap((p, i) => [...p, (i ? 1.3 : 1.7) * (0.85 + 0.15 * sin(t * (0.9 + i * 0.07) + i * 2))]),
      ]);
      gl.uniformMatrix4fv(at.uView ?? null, false, camera);
      gl.uniformMatrix4fv(at.uShadow ?? null, false, shadowView);
      return at;
    };
    let at = use(solid);
    put(at, still, ONE);
    // Mother and child breathe slowly. Now and then the little one lifts its head.
    const nest = chain(move(NEST[0], seabed(NEST[0], NEST[2]) + 0.05, NEST[2]), turnY(-0.55)), breath = 1 + 0.035 * sin(t * 0.5);
    put(at, shape.mother, chain(nest, size(1, breath, 1)));
    const [lx, lz] = LITTLE;
    put(at, shape.little, chain(move(lx, seabed(lx, lz) + 0.04, lz), turnY(-0.25 + 0.04 * sin(t * 0.21)), turnZ(0.03 * sin(t * 0.8)), size(1, 1 + 0.04 * sin(t * 0.8), 1)));
    for (const [i, p] of jellies.entries()) {
      const pulse = sin(t * (0.9 + i * 0.07) + i * 2), k = 0.75 + (i % 3) * 0.2;
      put(at, shape.jellyfish, chain(move(...p), turnY(i + t * 0.05), turnX(0.12 * sin(t * 0.2 + i)), size(k * (1 + 0.08 * pulse), k * (1 - 0.1 * pulse), k * (1 + 0.08 * pulse))));
    }
    // A school of small shining fish circles the reef.
    for (const [dx, dy, dz, phase] of school) {
      const a = t * 0.11 + phase * 0.6, r = 9 + dx;
      const here = [cos(a) * r, 3 + dy + 0.6 * sin(a * 2), sin(a) * r * 0.75 - 2 + dz];
      put(at, shape.fish, chain(move(...here), turnY(-a - TAU / 4 + 0.15 * sin(t * 1.4 + phase * 9)), turnZ(0.1 * sin(a * 2 + 1))));
    }
    // A manta ray glides slowly high above.
    const glide = t * TAU / 140, manta = chain(move(cos(glide) * 13, 8.5 + sin(glide * 2), sin(glide) * 9 - 5), turnY(-glide - TAU / 4), turnX(0.15 * sin(glide)));
    const flap = 0.35 * sin(t * 0.9);
    put(at, shape.mantaBody, manta);
    for (const s of [1, -1]) put(at, shape.mantaWing, chain(manta, move(0, 0, s * 0.5), size(1, 1, s), turnX(flap)));

    gl.depthFunc(gl.LEQUAL);
    gl.depthMask(false);
    gl.bindVertexArray(empty);
    const lens = ({ at }) => { gl.uniform3fv(at.uRight, x); gl.uniform3fv(at.uUp, y); gl.uniform3fv(at.uBack, z); gl.uniform2f(at.uLens, half * aspect, half); };
    use(sea);
    lens(sea);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    at = use(dots);
    gl.uniform1f(at.uPixels, height / (2 * half));
    gl.bindVertexArray(sprites.array);
    gl.drawArrays(gl.POINTS, 0, sprites.count);
    gl.disable(gl.DEPTH_TEST);
    use(rays);
    lens(rays);
    gl.bindVertexArray(empty);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.blendFunc(gl.ZERO, gl.SRC_COLOR);
    use(frame);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    return canvas;
  };
  return { draw, end };
}

// ── The music box with the snow globe ────────────────────────────────
const G = Object.fromEntries(Object.entries({
  snow: 'dfe3ec', snowy: 'b9c1d2', wood: '4b3129', woody: '6e4636', brass: 'c8a060', pine: '56766e', table: '3a2923',
  wall: '2a2733', frame: '4a3a3a', pane: '1a2650', red: 'a3474a', carrot: 'd07a3a', coal: '252228', bulb: 'ffd08a',
}).map(([name, hex]) => [name, rgb(hex)]));
const BALL = [0, 3.5, 0], GLOBE = 3.2, FLOOR = 1.62;
const HOUSES = [-0.35, -1.15, -2, -2.8].map(a => [cos(a) * 1.75, sin(a) * 1.75]);
const LAMP = [3.4, 0.95, 2.6]; // the mushroom night light on the table

function snowGround(x, z) {
  return FLOOR + 0.3 * exp(-(x * x + z * z) / 2.2) + 0.03 * sin(x * 5 + z * 3) + 0.02 * sin(z * 7 - x * 2);
}
function snowyCottage(mesh) {
  cottage(mesh);
  for (const s of [-1, 1]) { // a blanket of snow on both sides of the roof
    const p = [[-1.78, 3.12, 0], [1.78, 3.12, 0], [1.78, 1.62, 1.22 * s], [-1.78, 1.62, 1.22 * s]];
    mesh.face(s > 0 ? p.reverse() : p, G.snow);
  }
}
function clockTower(mesh) {
  mesh.box(0.5, 1.5, 0.5, C.stone);
  mesh.place(move(0, 1.5, 0), () => mesh.lathe([[0.42, 0], [0.42, 0.06], [0, 0.62]], 4, C.roofy));
  mesh.place(move(0, 1.62, 0), () => mesh.lathe([[0.36, 0], [0, 0.5]], 4, G.snow));
  mesh.place(chain(move(0, 1.15, 0.26), turnX(TAU / 4)), () => mesh.lathe([[0.17, 0], [0, 0.01]], 12, G.bulb, { glow: 1.1 }));
  mesh.place(chain(move(0, 1.15, 0.28), turnZ(0.5)), () => mesh.box(0.02, 0.12, 0.01, C.dark));
  mesh.place(chain(move(0, 1.15, 0.28), turnZ(-2)), () => mesh.box(0.02, 0.08, 0.01, C.dark));
  mesh.place(move(0, 0, 0.26), () => mesh.box(0.2, 0.36, 0.03, C.roofy));
}
function snowman(mesh) {
  for (const [y, r] of [[0.16, 0.2], [0.44, 0.15], [0.66, 0.11]]) mesh.place(move(0, y, 0), () => mesh.ball(r, r * 0.95, r, G.snow, { rough: 0.06 }, 6));
  mesh.place(move(0, 0.54, 0), () => mesh.lathe([[0.12, 0], [0.13, 0.05], [0.1, 0.07]], 10, G.red));
  mesh.place(chain(move(0.05, 0.5, 0.1), turnX(0.3)), () => mesh.box(0.05, 0.16, 0.03, G.red));
  mesh.place(chain(move(0, 0.66, 0.1), turnX(TAU / 4)), () => mesh.lathe([[0.022, 0], [0, 0.11]], 5, G.carrot));
  for (const s of [-1, 1]) mesh.place(move(s * 0.04, 0.7, 0.1), () => mesh.ball(0.014, 0.008, 0.01, G.coal, {}, 3)); // asleep
  for (const y of [0.4, 0.48]) mesh.place(move(0, y, 0.15), () => mesh.ball(0.016, 0.016, 0.01, G.coal, {}, 3));
}
function nightLight(mesh) { // a mushroom lamp, warm and soft
  mesh.lathe([[0.32, 0], [0.26, 0.06], [0.14, 0.1], [0.12, 0.55]], 10, G.wood);
  mesh.place(move(0, 0.12, 0), () => mesh.lathe([[0.1, 0], [0.09, 0.5]], 8, C.cream, { glow: 0.6 }));
  mesh.place(move(0, 0.55, 0), () => mesh.lathe([[0.1, 0], [0.48, 0.04], [0.42, 0.24], [0.22, 0.4], [0, 0.44]], 12, C.petal, { glow: 1.05 }));
}

/** Everything that stays still: the room, the music box, the little town under the glass. */
function globeWorld() {
  const mesh = new Mesh(), { random } = mesh;
  // Table, wall and a window with the moon.
  for (let x = -20; x < 20; x += 1.6) mesh.place(move(x + 0.8, -0.4, 2), () => mesh.box(1.58, 0.4, 24, shade(G.table, 0.8 + random() * 0.35)));
  mesh.place(move(0, -2, -9.2), () => mesh.box(44, 26, 0.3, G.wall));
  const [wx, wy, wz] = [-6.2, 4.4, -9];
  for (const [x, y, w, h] of [[0, -0.15, 3.6, 0.22], [0, 5.05, 3.6, 0.22], [-1.75, 0, 0.18, 5.1], [1.75, 0, 0.18, 5.1], [0, 0, 0.12, 5.1], [0, 2.5, 3.5, 0.1]]) {
    mesh.place(move(wx + x, wy + y, wz + 0.12), () => mesh.box(w, h, 0.2, G.frame));
  }
  mesh.place(move(wx, wy - 0.3, wz + 0.3), () => mesh.box(4, 0.15, 0.6, G.frame)); // the sill
  mesh.place(move(wx, wy, wz + 0.02), () => mesh.box(3.4, 5, 0.04, G.pane, { glow: 0.75 }));
  mesh.place(chain(move(wx - 0.8, wy + 3.8, wz + 0.06), turnX(TAU / 4)), () => mesh.lathe([[0.45, 0], [0, 0.001]], 18, C.cream, { glow: 1.25 }));
  for (let i = 0; i < 22; i++) mesh.place(move(wx - 1.6 + random() * 3.2, wy + 0.2 + random() * 4.6, wz + 0.05), () => mesh.box(0.035, 0.035, 0.01, C.cream, { glow: 0.9 + random() }));
  // The music box: wood and brass, little stars around it.
  mesh.lathe([[2.75, 0], [2.85, 0.12], [2.85, 0.22]], 40, G.brass);
  mesh.lathe([[2.85, 0.22], [2.8, 0.85]], 40, G.wood);
  mesh.lathe([[2.8, 0.85], [2.92, 0.95], [2.75, 1.05]], 40, G.brass);
  mesh.lathe([[2.75, 1.05], [2.6, 1.45], [2.55, 1.6], [2.3, 1.64], [0, 1.64]], 40, G.woody);
  for (let i = 0; i < 14; i++) mesh.place(chain(turnY(i * TAU / 14 + 0.2), move(0, 0.55, 2.84)), () => mesh.ball(0.1, 0.1, 0.03, G.brass, { glow: 0.35 }, 4));
  // The town on a snowy hill.
  const rings = 9, sides = 40, at = (i, j) => { const a = j / sides * TAU, d = i / rings * 2.52, x = cos(a) * d, z = sin(a) * d; return [x, snowGround(x, z), z]; };
  for (let i = 0; i < rings; i++) for (let j = 0; j < sides; j++) {
    mesh.face(i ? [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)] : [at(0, 0), at(1, j + 1), at(1, j)], shade(random() < 0.3 ? G.snowy : G.snow, 0.88 + random() * 0.12));
  }
  HOUSES.forEach(([x, z], i) => mesh.place(chain(move(x, snowGround(x, z) - 0.04, z), turnY(-0.5 * x), size(0.27 + (i % 2) * 0.03)), () => snowyCottage(mesh)));
  mesh.place(move(0, snowGround(0, -2.1) - 0.05, -2.1), () => clockTower(mesh));
  for (const [x, z, h] of [[-1.9, 0.9, 0.9], [2.05, 0.3, 1], [-1.25, -0.6, 0.7], [1.3, -0.4, 0.65], [-0.55, 2.05, 0.55], [1.75, 1.35, 0.6], [-2.15, -0.5, 0.75]]) {
    mesh.place(move(x, snowGround(x, z) - 0.03, z), () => pine(mesh, h, G.pine));
  }
  for (const [x, z] of [[-1.15, 1.5], [1.45, 0.75]]) mesh.place(move(x, snowGround(x, z), z), () => mesh.place(size(0.5), () => lampPost(mesh, 1.2)));
  mesh.place(chain(move(0.75, snowGround(0.75, 1.75), 1.75), turnY(-0.3), size(0.9)), () => snowman(mesh));
  // Beside it: a sleeping bear, books and the night light.
  mesh.place(chain(move(4.5, 0, 1.2), turnY(-0.65), size(1.3)), () => teddy(mesh));
  for (const [i, color] of ['46547c', '7d3f3c', '4f7350'].entries()) mesh.place(chain(move(-4.7, i * 0.32, 1), turnY(0.3 + i * 0.25)), () => mesh.box(1.9 - i * 0.2, 0.3, 1.3, rgb(color)));
  mesh.place(move(LAMP[0], 0, LAMP[2]), () => nightLight(mesh));
  return mesh;
}
function carousel(mesh) {
  mesh.lathe([[0.8, 0], [0.82, 0.1], [0, 0.13]], 18, (i) => i % 2 ? G.woody : G.brass);
  mesh.lathe([[0.1, 0.1], [0.08, 1.08]], 8, G.brass, { glow: 0.2 });
  mesh.lathe([[0.9, 1.04], [0.92, 1.12], [0.5, 1.36], [0, 1.56]], 12, (i) => i % 2 ? C.cream : G.red);
  mesh.place(move(0, 1.6, 0), () => mesh.ball(0.08, 0.08, 0.08, G.bulb, { glow: 1.4 }, 5));
  for (let i = 0; i < 12; i++) mesh.place(move(cos(i * TAU / 12) * 0.88, 1.04, sin(i * TAU / 12) * 0.88), () => mesh.ball(0.04, 0.04, 0.04, G.bulb, { glow: 1.3 }, 3));
  for (let i = 0; i < 6; i++) mesh.place(move(cos(i * TAU / 6) * 0.58, 0.1, -sin(i * TAU / 6) * 0.58), () => mesh.lathe([[0.018, 0], [0.018, 0.96]], 5, G.brass, { glow: 0.3 }));
}
function windingKey(mesh) { // looks along +x
  mesh.place(turnZ(-TAU / 4), () => mesh.lathe([[0.06, 0], [0.05, 0.4]], 6, G.brass));
  for (const s of [-1, 1]) mesh.place(move(0.45, s * 0.2, 0), () => mesh.ball(0.05, 0.24, 0.17, G.brass, {}, 5));
}

const GLOBE_F = `${HEAD}${LIGHT}
in vec3 vWorld, vNormal, vColor; in float vGlow; in vec4 vShadow; out vec4 color;
uniform float uStir;
void main() {
  vec3 n = normalize(vNormal), v = normalize(vWorld - uEye), r = reflect(v, n);
  float edge = 1. - abs(dot(n, v));
  vec3 c = vec3(.07, .08, .13) * pow(edge, 2.4) + vec3(.16, .11, .07) * pow(edge, 5.) * (.6 + .4 * uStir);
  float window = 1. - smoothstep(.0, .05, abs(abs(dot(r, normalize(vec3(-.62, .38, .68))) - 1.) - .02) - .02);
  c += vec3(.20, .22, .33) * window * .2 + vec3(.6, .4, .22) * pow(max(0., dot(r, normalize(vec3(.55, .1, .55)))), 140.) * .5;
  float cover = .05 + .24 * pow(edge, 4.);
  color = vec4(pow(max(c, 0.) / (1. + c * .7), vec3(.7)), cover);
}`;
// Snow inside the glass: it falls slowly, and when the music plays it whirls up a little.
const SNOW_V = `${HEAD}
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aFx;
uniform mat4 uView; uniform vec3 uBall; uniform float uTime, uPixels, uStir, uRadius, uFloor; out vec3 vColor;
void main() {
  float k = fract(aFx.y - uTime * .016);
  float y = mix(uFloor, .9, k) + uStir * .55 * (.5 + .5 * sin(aFx.y * 37. + uTime * .25)) * (1. - k);
  y = min(y, .9);
  float a = atan(aPos.z, aPos.x) + uTime * .03 + uStir * (1.2 + y), d = length(aPos.xz) * sqrt(max(0., 1. - y * y)) * .92;
  vec3 p = uBall + vec3(cos(a) * d + sin(uTime * .4 + aFx.y * 30.) * .02, y, sin(a) * d) * uRadius;
  gl_Position = uView * vec4(p, 1.);
  float light = smoothstep(0., .06, k) * mix(.35, 1., smoothstep(uFloor, uFloor + .12, y));
  vColor = vec3(.5, .55, .68) * .55 * light;
  gl_PointSize = clamp(aFx.x * uPixels / max(.1, gl_Position.w), 1.2, 16.);
}`;

/** The snow globe on the music box. draw() returns the canvas with the finished picture, or nothing. */
export function globe() {
  const { canvas, gl, program, buffer, model, begin, put, end, shadows } = stage();
  const solid = program(SOLID_V, SOLID_F), glass = program(SOLID_V, GLOBE_F), snow = program(SNOW_V, SPARK_F);
  const frame = program(FULL_V, FRAME_F), dots = program(POINT_V, POINT_F);
  const still = buffer(globeWorld().data, 3, 3, 3, 2), empty = gl.createVertexArray();
  const shape = Object.fromEntries(Object.entries({
    carousel, windingKey, rider: mesh => sheep(mesh, 1.05),
    ball: mesh => smoothLathe(mesh, Array.from({ length: 25 }, (_, i) => { const a = (i / 24 - 0.5) * Math.PI; return [i % 24 ? cos(a) * GLOBE : 0, sin(a) * GLOBE]; }), 40, [1, 1, 1]),
  }).map(([name, build]) => [name, model(build)]));
  const random = randomizer(3001), flakes = [], glows = [];
  for (let i = 0; i < 420; i++) { const a = random() * TAU, d = sqrt(random()); flakes.push(cos(a) * d, 0, sin(a) * d, 0.035 + random() * 0.04, random(), 0); }
  const flurry = buffer(flakes, 3, 3);
  const add = (kind, [x, y, z], color, r, phase = random()) => glows.push(x, y, z, ...color, r, phase, KIND[kind]);
  add('halo', [LAMP[0], LAMP[1] + 0.2, LAMP[2]], [1, 0.6, 0.35], 4.2);
  add('halo', [-0.4, 2.5, 0], [1, 0.7, 0.4], 2.2);
  HOUSES.forEach(([x, z]) => add('halo', [x * 1.05, snowGround(x, z) + 0.2, z * 1.05 + 0.25], [1, 0.62, 0.3], 0.8));
  add('halo', [0, snowGround(0, -2.1) + 1.1, -1.8], [1, 0.8, 0.5], 0.7);
  for (let i = 0; i < 50; i++) add('dust', [random() * 40 - 20, random() * 12, random() * 30 - 20], [0.45, 0.42, 0.5], 0.06 + random() * 0.05);
  const sprites = buffer(glows, 3, 3, 3);
  const sun = unit([-0.45, 0.6, -0.65]), shadowView = shadows(still, sun, [0, 2, -2], 24);

  const draw = (w, h, t) => {
    const picture = begin(w, h);
    if (!picture) return null;
    const { aspect, height } = picture, upright = smooth(1.2, 0.6, aspect);
    // Every few minutes the music box plays for a while: the carousel turns faster, the snow whirls.
    const n = floor(t / 170), p = t - n * 170, stir = smooth(4, 14, p) - smooth(34, 60, p);
    const turn = t * 0.08 + (n + smooth(4, 60, p)) * 6;
    const around = 0.32 * sin(t * TAU / 241) + 0.12 * sin(t * TAU / 97 + 1);
    const away = (12 + 1.3 * sin(t * TAU / 181 + 2)) * mix(1, 1.55, upright);
    const aim = [0.3 * sin(t * TAU / 211), 3.1 + 0.25 * sin(t * TAU / 167), 0];
    const eye = [sin(around) * away, 4.8 + 0.9 * sin(t * TAU / 149 + 0.6), cos(around) * away];
    const { view } = look(eye, aim);
    const half = min(tan(0.52), max(tan(0.36), tan(0.29) / aspect));
    const camera = times(perspective(1 / half, aspect, 0.5, 120), view);
    const use = ({ p: shader, at }) => {
      gl.useProgram(shader);
      gl.uniform3fv(at.uEye ?? null, eye);
      gl.uniform3fv(at.uFire ?? null, [0, -50, 0]);
      gl.uniform1f(at.uTime ?? null, t);
      gl.uniform1f(at.uStir ?? null, stir);
      gl.uniform1i(at.uNoise ?? null, 0);
      gl.uniform1i(at.uDepth ?? null, 1);
      gl.uniform3fv(at.uSun ?? null, sun);
      gl.uniform4fv(at.uLamps ?? null, [
        ...LAMP, 1.15, 0, 2.6, 0, 0.45 + 0.35 * stir,
        HOUSES[0][0], 2.1, HOUSES[0][1] + 0.3, 0.3, HOUSES[3][0], 2.1, HOUSES[3][1] + 0.3, 0.3, 0, 2.8, -1.8, 0.2,
      ]);
      gl.uniformMatrix4fv(at.uView ?? null, false, camera);
      gl.uniformMatrix4fv(at.uShadow ?? null, false, shadowView);
      return at;
    };
    let at = use(solid);
    put(at, still, ONE);
    const ride = chain(move(0, snowGround(0, 0) - 0.04, 0), size(0.78), turnY(turn));
    put(at, shape.carousel, ride);
    for (let i = 0; i < 6; i++) { // the sheep ride up and down, each a little later
      const lift = 0.42 + 0.12 * sin(turn * 2.2 + i * 2.1);
      put(at, shape.rider, chain(ride, turnY(i * TAU / 6), move(0.58, lift, 0), turnY(TAU / 4), size(0.34)));
    }
    put(at, shape.windingKey, chain(move(2.86, 0.55, 0), turnX(-turn * 0.7)));

    gl.enable(gl.BLEND);
    gl.depthMask(false);
    gl.depthFunc(gl.LEQUAL);
    gl.blendFunc(gl.ONE, gl.ONE);
    at = use(snow);
    gl.uniform3fv(at.uBall, BALL);
    gl.uniform1f(at.uRadius, GLOBE);
    gl.uniform1f(at.uFloor, (FLOOR - BALL[1]) / GLOBE + 0.02);
    gl.uniform1f(at.uPixels, height / (2 * half));
    gl.bindVertexArray(flurry.array);
    gl.drawArrays(gl.POINTS, 0, flurry.count);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.CULL_FACE);
    gl.cullFace(gl.BACK);
    put(use(glass), shape.ball, move(...BALL));
    gl.disable(gl.CULL_FACE);
    gl.blendFunc(gl.ONE, gl.ONE);
    at = use(dots);
    gl.uniform1f(at.uPixels, height / (2 * half));
    gl.bindVertexArray(sprites.array);
    gl.drawArrays(gl.POINTS, 0, sprites.count);
    gl.blendFunc(gl.ZERO, gl.SRC_COLOR);
    use(frame);
    gl.bindVertexArray(empty);
    gl.disable(gl.DEPTH_TEST);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    return canvas;
  };
  return { draw, end };
}
