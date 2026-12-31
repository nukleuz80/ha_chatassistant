// Night scenes for the baby monitor screensaver, drawn on a canvas without image files.
// Loaded only when such a scene is selected. All colors are dim and warm, all motion is slow.
// back() paints the still background once per size, draw() everything that moves.
// u is 1 % of the shorter side, t the time in seconds.

const TAU = Math.PI * 2;
const { sin, cos, abs, floor, min, max } = Math;
const mod = (a, b) => ((a % b) + b) % b;

// Fixed seeds keep every element in place across resizes and restarts.
function scatter(count, seed) {
  const random = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  return Array.from({ length: count }, () => [random(), random(), random(), random()]);
}
const STARS = scatter(90, 7717);
const FLIES = scatter(24, 11939);
const GRASS = scatter(120, 21011);
const SPORES = scatter(26, 3301);
const TRUNKS = scatter(16, 33391);

function fill(c, color, shape) {
  c.beginPath();
  shape();
  c.fillStyle = color;
  c.fill();
}
function line(c, color, width, shape) {
  c.beginPath();
  shape();
  c.strokeStyle = color;
  c.lineWidth = width;
  c.lineCap = 'round';
  c.stroke();
}
function oval(c, x, y, rx, ry, color, angle = 0) {
  fill(c, color, () => c.ellipse(x, y, rx, ry, angle, 0, TAU));
}
function at(c, x, y, scale, angle, draw) {
  c.save();
  c.translate(x, y);
  c.rotate(angle);
  c.scale(scale, scale);
  draw();
  c.restore();
}
function fade(c, alpha, draw) {
  const before = c.globalAlpha;
  c.globalAlpha = before * max(0, min(1, alpha));
  draw();
  c.globalAlpha = before;
}
function gradient(c, x0, y0, x1, y1, ...colors) {
  const g = c.createLinearGradient(x0, y0, x1, y1);
  colors.forEach((color, i) => g.addColorStop(i / (colors.length - 1), color));
  return g;
}
function sky(c, w, h, ...colors) {
  c.fillStyle = gradient(c, 0, 0, 0, h, ...colors);
  c.fillRect(0, 0, w, h);
}
// Prerendered light: much cheaper than shadows or blur filters.
const lights = new Map();
function glow(c, x, y, r, rgb, alpha) {
  let light = lights.get(rgb);
  if (!light) {
    light = document.createElement('canvas');
    light.width = light.height = 96;
    const g = light.getContext('2d');
    const ramp = g.createRadialGradient(48, 48, 0, 48, 48, 48);
    ramp.addColorStop(0, `rgba(${rgb},1)`);
    ramp.addColorStop(0.25, `rgba(${rgb},.45)`);
    ramp.addColorStop(1, `rgba(${rgb},0)`);
    g.fillStyle = ramp;
    g.fillRect(0, 0, 96, 96);
    lights.set(rgb, light);
  }
  fade(c, alpha, () => c.drawImage(light, x - r, y - r, r * 2, r * 2));
}
// Large soft light is drawn small and enlarged once, which saves most of the work.
let dim;
function soft(c, w, h, draw) {
  dim ??= document.createElement('canvas');
  dim.width = dim.height = 100;
  draw(dim.getContext('2d'));
  c.drawImage(dim, 0, 0, w, h);
}
// Older tablets have no CanvasRenderingContext2D.roundRect.
function box(c, x, y, w, h, r) {
  c.moveTo(x + r, y);
  c.arcTo(x + w, y, x + w, y + h, r);
  c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r);
  c.arcTo(x, y, x + w, y, r);
  c.closePath();
}
function sleepingEye(c, x, y, r, color, width = 0.8) {
  line(c, color, width, () => c.arc(x, y, r, 0.15 * Math.PI, 0.85 * Math.PI));
}
function star(c, x, y, r, color) {
  fill(c, color, () => {
    for (let i = 0; i < 10; i++) {
      const angle = i * TAU / 10 - TAU / 4;
      const radius = i % 2 ? r * 0.45 : r;
      c.lineTo(x + cos(angle) * radius, y + sin(angle) * radius);
    }
  });
}
function starrySky(c, w, h, u, t, count, height) {
  for (const [x, y, size, phase] of STARS.slice(0, count)) {
    const r = u * (0.18 + size * 0.32);
    fade(c, 0.25 + 0.35 * size + 0.15 * sin(t * 0.35 + phase * TAU), () => oval(c, x * w, y * h * height, r, r, '#ead2a8'));
  }
}
function moon(c, x, y, r) {
  oval(c, x, y, r, r, '#bd9a6d');
  oval(c, x - r * 0.25, y - r * 0.22, r * 0.2, r * 0.16, '#a98760');
  oval(c, x + r * 0.28, y + r * 0.25, r * 0.14, r * 0.11, '#a98760');
}
const PUFFS = [[-20, 0, 9], [-9, -6, 12], [6, -8, 13], [18, -1, 10], [0, 2, 12]];
function cloud(c, x, y, scale, color) {
  fill(c, color, () => {
    for (const [dx, dy, r] of PUFFS) {
      c.moveTo(x + (dx + r) * scale, y + dy * scale);
      c.arc(x + dx * scale, y + dy * scale, r * scale, 0, TAU);
    }
  });
}
function hills(c, w, h, y, height, waves, phase, color) {
  fill(c, color, () => {
    c.moveTo(0, h);
    for (let i = 0; i <= 48; i++) {
      const x = i / 48;
      c.lineTo(x * w, y + height * (sin(x * waves + phase) + 0.4 * sin(x * waves * 2.3 + phase * 2)));
    }
    c.lineTo(w, h);
  });
}

function hedgehog(c, t) {
  fill(c, '#54423d', () => {
    c.moveTo(-20, 10);
    for (let i = 0; i <= 16; i++) {
      const angle = Math.PI + i * Math.PI / 16;
      const r = (i % 2 ? 17 : 22) * (1 + sin(t * 0.7) * 0.015);
      c.lineTo(cos(angle) * r * 1.05, 8 + sin(angle) * r);
    }
    c.lineTo(20, 10);
  });
  fill(c, '#8f7157', () => {
    c.moveTo(11, 10);
    c.bezierCurveTo(9, -3, 20, -4, 31, 7);
    c.quadraticCurveTo(26, 11, 11, 10);
  });
  oval(c, 31, 6.6, 1.9, 1.7, '#241a1c');
  sleepingEye(c, 20, 3, 2, '#241a1c', 1.1);
  oval(c, 13, -1, 2.8, 3, '#7a5e4a');
}

function sheep(c, step) {
  for (const [x, phase] of [[-7, 0], [-3, 2], [4, 1], [8, 3]]) {
    line(c, '#40323a', 1.8, () => {
      c.moveTo(x, 5);
      c.lineTo(x + sin(step + phase * 1.6) * 2.4, 13);
    });
  }
  for (const [x, y, r] of [[-15, -1, 3], [-9, 0, 6], [-4, -5, 6.5], [4, -5, 6.5], [9, 0, 6], [3, 4, 6], [-5, 4, 6], [0, 0, 8]]) {
    oval(c, x, y, r, r, '#a99583');
  }
  oval(c, -5, -6, 4, 4, '#bda994');
  oval(c, 3, -7, 4, 4, '#bda994');
  oval(c, 15, -3, 5, 6, '#4b3b42', -0.35);
  oval(c, 10.5, -5.5, 3.4, 1.7, '#5d4a50', 0.7);
  oval(c, 13, -8.5, 3.5, 2.6, '#bda994');
  sleepingEye(c, 16.4, -4, 1.5, '#d8c0a4', 0.7);
}

const DUSK = '205,120,100', AMBER = '212,160,95', LILAC = '150,120,165';
const MUSHROOMS = [ // x, y, size, light, cap, phase
  [0.12, 0.87, 1.15, DUSK, '#8c4b46', 0], [0.29, 0.85, 0.7, AMBER, '#94683d', 2],
  [0.47, 0.88, 1.6, DUSK, '#934f48', 1], [0.63, 0.85, 0.62, LILAC, '#66507a', 4],
  [0.76, 0.88, 1.25, AMBER, '#9a6d40', 3], [0.92, 0.86, 0.8, LILAC, '#6d5580', 5],
];
const mushroomScale = (w, h, u) => u * (w > h ? 1 : 0.8);
function mushroom(c, light, cap) {
  glow(c, 0, -14, 34, light, 0.22);
  fill(c, gradient(c, -4, 0, 4, 0, '#8b7468', '#5c4a4c'), () => {
    c.moveTo(-3, -14);
    c.quadraticCurveTo(-2.4, -5, -4.4, 1);
    c.lineTo(4.4, 1);
    c.quadraticCurveTo(2.4, -5, 3, -14);
  });
  oval(c, 0, -13.4, 11, 2.8, '#4a3440');
  fill(c, cap, () => {
    c.moveTo(-14, -13);
    c.bezierCurveTo(-13, -30, 13, -30, 14, -13);
    c.quadraticCurveTo(0, -9.5, -14, -13);
  });
}
const SPOTS = [[-6, -18, 2], [2, -21.5, 2.4], [7.5, -16.5, 1.7], [-1, -15, 1.3]];

function snail(c, t) {
  const stretch = sin(t * 0.6) * 0.8;
  glow(c, 22, -14, 20, '236,180,100', 0.5);
  fill(c, '#80695c', () => {
    c.moveTo(-20, 3);
    c.quadraticCurveTo(-8, -4, 8, -3);
    c.quadraticCurveTo(12, -12, 16 + stretch, -12);
    c.bezierCurveTo(23 + stretch, -12, 22, 3, 14, 3);
  });
  for (const x of [0, 4]) {
    line(c, '#80695c', 1, () => {
      c.moveTo(16 + x + stretch, -10);
      c.lineTo(17 + x * 1.6 + stretch, -18);
    });
    oval(c, 17 + x * 1.6 + stretch, -18, 1.2, 1.2, '#a98d78');
  }
  oval(c, -3, -9, 11, 10.5, '#94603f');
  line(c, '#5c3b30', 1.5, () => {
    for (let i = 0; i < 40; i++) c.lineTo(-3 + cos(i * 0.32) * (9.5 - i * 0.23), -9 + sin(i * 0.32) * (9.5 - i * 0.23));
  });
  sleepingEye(c, 18 + stretch, -7, 1.3, '#2b1f22');
  line(c, '#5c4434', 0.9, () => {
    c.moveTo(20 + stretch, -4);
    c.lineTo(27, -9);
  });
  oval(c, 27, -5.5, 2.4, 3.1, '#dda75f');
}

function dragon(c, t) {
  fill(c, '#3f5d52', () => { // tail
    c.moveTo(-20, 4);
    c.bezierCurveTo(-44, 8, -40, 24, -18, 21);
    c.bezierCurveTo(-6, 19, 4, 19, 16, 19);
    c.bezierCurveTo(2, 14, -14, 15, -22, 14);
    c.bezierCurveTo(-27, 13, -22, 11, -14, 12);
  });
  c.save(); // breathing body
  c.translate(0, 16);
  c.scale(1, 1 + sin(t * 0.8) * 0.018);
  c.translate(0, -16);
  for (let i = 0; i < 6; i++) {
    const angle = -2.75 + i * 0.33;
    at(c, cos(angle) * 25, 2 + sin(angle) * 17, 1, angle + TAU / 4, () => fill(c, '#a3764c', () => {
      c.moveTo(-3.4, 2);
      c.quadraticCurveTo(-1, -2, 0, -6);
      c.quadraticCurveTo(1, -2, 3.4, 2);
    }));
  }
  oval(c, 0, 2, 26, 17, gradient(c, 0, -16, 0, 19, '#6b8a72', '#3f5d52'));
  at(c, -5, -4, 1, sin(t * 0.8) * 0.03, () => { // wing
    fill(c, '#87654f', () => {
      c.moveTo(6, 4);
      c.bezierCurveTo(2, -10, -8, -22, -24, -25);
      c.quadraticCurveTo(-20, -16, -23, -9);
      c.quadraticCurveTo(-15, -10, -14, -1);
      c.quadraticCurveTo(-7, -4, -4, 5);
    });
    for (const [x, y] of [[-24, -25], [-23, -9], [-14, -1]]) {
      line(c, '#5f4a42', 0.9, () => {
        c.moveTo(5, 3);
        c.quadraticCurveTo(-4, -8, x, y);
      });
    }
  });
  c.restore();
  at(c, 0, sin(t * 0.8) * -0.5, 1, 0, () => { // head
    for (const x of [17, 25]) {
      fill(c, '#c09a68', () => {
        c.moveTo(x - 2, 0);
        c.quadraticCurveTo(x - 6, -6, x - 8, -9);
        c.quadraticCurveTo(x, -7, x + 2.5, -1);
      });
    }
    oval(c, 24, 8, 13, 10.5, '#6f8f76');
    oval(c, 34, 12, 8.5, 6.4, '#7b9a80');
    oval(c, 30, 16, 10, 3.2, '#a69468');
    sleepingEye(c, 27, 6.5, 2.6, '#1c2a26', 1.2);
    oval(c, 23, 12, 2.8, 1.7, 'rgba(200,120,95,.4)');
    oval(c, 39, 9.6, 0.9, 0.7, '#2b3f38');
  });
  oval(c, 12, 18.5, 6.5, 3, '#6f8f76');
}

function bear(c) {
  for (const x of [-6, 6]) {
    oval(c, x, -6.5, 3.4, 3.4, '#8a6248');
    oval(c, x, -6.5, 1.8, 1.8, '#6d4b38');
  }
  oval(c, 0, 0, 8.5, 8, '#8a6248');
  oval(c, 0, 3, 3.8, 2.9, '#b08d6c');
  oval(c, 0, 1.8, 1.3, 0.9, '#2c1d1a');
  for (const x of [-3.7, 3.7]) sleepingEye(c, x, -1.4, 1.5, '#2c1d1a');
}
function bunny(c) {
  for (const side of [-1, 1]) {
    oval(c, side * 3.6, -13, 2.4, 7.5, '#9b8791', side * 0.16);
    oval(c, side * 3.6, -12.5, 1.1, 5, '#a8706c', side * 0.16);
  }
  oval(c, 0, 0, 7.6, 7.4, '#9b8791');
  oval(c, 0, 2, 1.1, 0.8, '#6d3f42');
  for (const x of [-3.4, 3.4]) sleepingEye(c, x, -0.8, 1.5, '#33262f');
}
function elephant(c) {
  for (const side of [-1, 1]) {
    oval(c, side * 9, -1, 5.6, 7, '#6c6f8c');
    oval(c, side * 9, -0.5, 3.4, 4.8, '#8d7486');
  }
  oval(c, 0, 0, 7.8, 8, '#7b7f9d');
  line(c, '#7b7f9d', 3.6, () => {
    c.moveTo(0, 3);
    c.bezierCurveTo(0, 9, 1, 12, 5.5, 10.5);
  });
  for (const x of [-3.6, 3.6]) sleepingEye(c, x, -0.6, 1.4, '#25243a');
}
function wheel(c, x, y, r, t) {
  oval(c, x, y, r, r, '#2b2029');
  line(c, '#c08f5c', 0.8, () => c.arc(x, y, r * 0.72, 0, TAU));
  line(c, '#8d6847', 0.6, () => {
    for (let i = 0; i < 3; i++) {
      const dx = cos(t * 0.7 + i * TAU / 6) * r * 0.7, dy = sin(t * 0.7 + i * TAU / 6) * r * 0.7;
      c.moveTo(x - dx, y - dy);
      c.lineTo(x + dx, y + dy);
    }
  });
}
function wagon(c, x, color, shade, phase, t, passenger) {
  at(c, x, sin(t * 0.8 + phase) * 0.5, 1, 0, () => {
    at(c, 0, -10.5, 1, sin(t * 0.4 + phase) * 0.06, () => passenger(c));
    fill(c, gradient(c, 0, -6, 0, 8, color, shade), () => box(c, -13, -6, 26, 14, 3));
    line(c, 'rgba(230,190,130,.45)', 1, () => {
      c.moveTo(-10, -2.6);
      c.lineTo(10, -2.6);
    });
    star(c, 0, 3, 2.6, '#d9b57a');
    line(c, '#2b2029', 1.6, () => {
      c.moveTo(13, 6);
      c.lineTo(18, 6);
    });
    wheel(c, -7.5, 9, 4.4, t);
    wheel(c, 7.5, 9, 4.4, t);
  });
}
function engine(c, t) {
  glow(c, 25, -2, 24, '236,185,110', 0.4);
  fill(c, gradient(c, 0, -10, 0, 8, '#93504b', '#5a3236'), () => box(c, -6, -9, 29, 17, 6));
  fill(c, '#4f5f6b', () => box(c, -18, -20, 17, 28, 3));
  fill(c, '#7c4545', () => box(c, -20.5, -23.5, 22, 5, 2.5));
  glow(c, -9.5, -10, 12, '236,185,110', 0.4);
  fill(c, '#d6a765', () => box(c, -14, -15, 9, 9, 2));
  fill(c, '#453642', () => { // funnel and cowcatcher
    c.moveTo(11, -8);
    for (const [x, y] of [[10, -19], [8, -23], [20, -23], [18, -19], [17, -8]]) c.lineTo(x, y);
    c.closePath();
    c.moveTo(20, 5);
    c.lineTo(31, 13);
    c.lineTo(18, 13);
  });
  oval(c, 23.5, -2, 2.6, 3.4, '#e2b472');
  line(c, '#c08f5c', 1, () => {
    c.moveTo(3, -9);
    c.lineTo(3, 8);
  });
  wheel(c, -10, 8, 5.6, t);
  wheel(c, 5, 9, 4.4, t);
  wheel(c, 16, 9, 4.4, t);
  for (let i = 0; i < 9; i++) {
    const age = mod(t * 0.05 + i / 9, 1);
    const x = 14 - age * 62, y = -26 - age * 24 + sin(age * 7 + i) * 2;
    fade(c, sin(age * Math.PI) * 0.3, () => oval(c, x, y, 3 + age * 7, 3 + age * 6, '#8c7387'));
    fade(c, sin(age * Math.PI) * 0.85, () => star(c, x, y, 1.6 + age * 1.2, '#e3b878'));
  }
}

export const scenes = {
  fireflies: {
    back(c, w, h, u) {
      sky(c, w, h, '#10141f', '#1d2230', '#33302f');
      glow(c, w * 0.78, h * 0.34, u * 34, '205,160,105', 0.3);
      moon(c, w * 0.78, h * 0.34, u * 8);
      hills(c, w, h, h * 0.68, u * 4, 5, 1, '#1d2826');
      hills(c, w, h, h * 0.78, u * 3, 7, 3, '#16201d');
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 40, 0.5);
      const grass = (blades, color, base, length) => fill(c, color, () => {
        for (const [x, size, lean, phase] of blades) {
          const left = x * w, tall = length * (0.5 + size * 0.7);
          const sway = sin(t * 0.4 + x * 5 + phase) * tall * 0.13 + (lean - 0.5) * tall * 0.5;
          c.moveTo(left - u * 0.8, base);
          c.quadraticCurveTo(left, base - tall * 0.6, left + sway, base - tall);
          c.quadraticCurveTo(left + u * 0.6, base - tall * 0.5, left + u * 0.8, base);
        }
      });
      grass(GRASS.slice(0, 55), '#22332b', h, u * 34);
      at(c, w * 0.3, h - u * 11, u * 0.62, 0, () => hedgehog(c, t));
      grass(GRASS.slice(55), '#121b18', h + u, u * 21);
      for (const [x, y, speed, phase] of FLIES) {
        const px = x * w + sin(t * 0.13 * (1 + speed) + phase * 9) * u * 11;
        const py = h * (0.36 + y * 0.55) + cos(t * 0.17 + x * 9) * u * 6;
        const light = (0.5 + 0.5 * sin(t * (0.3 + speed * 0.25) + phase * TAU)) ** 2;
        glow(c, px, py, u * 6, '226,184,92', light * 0.75);
        oval(c, px, py, u * 0.55, u * 0.55, `rgba(240,212,140,${0.2 + light * 0.7})`);
      }
    },
  },

  sheep: {
    back(c, w, h, u) {
      sky(c, w, h, '#12122a', '#221c38', '#3a2a3e');
      hills(c, w, h, h * 0.8, u * 2.5, 4, 2, '#292539');
    },
    draw(c, w, h, u, t) {
      const middle = w / 2, ground = h * 0.8;
      const every = 9, crossing = w > h ? 17 : 12;
      starrySky(c, w, h, u, t, 70, 0.75);
      glow(c, middle, ground - u * 20, u * 44, '215,170,105', 0.3);
      at(c, middle, ground - u * 19, u, 0.12, () => {
        fill(c, gradient(c, 0, -10, 0, 18, '#d3ab70', '#ad8251'), () => {
          c.arc(0, -4, 20, 0.02, Math.PI - 0.02);
          c.bezierCurveTo(-14, 11, 14, 11, 20, -4);
        });
        sleepingEye(c, -4.5, 9.5, 1.6, '#6d4c34', 0.9);
        sleepingEye(c, 4.5, 9.5, 1.6, '#6d4c34', 0.9);
      });
      const latest = floor(t / every);
      for (let i = latest; i >= max(0, latest - 1); i--) {
        const progress = (t - i * every) / crossing;
        if (progress > 1) continue;
        const x = -u * 18 + progress * (w + u * 36);
        const offset = (x - middle) / (u * 36);
        const jump = max(0, 1 - offset * offset);
        const y = ground - u * 10 - jump * u * 36 - (jump ? 0 : abs(sin(progress * 40)) * u * 0.8);
        at(c, x, y, u * 0.82, jump ? offset * 0.35 : 0, () => sheep(c, jump ? 1.2 : progress * 40));
      }
      // Count each sheep as it passes over the moon.
      const passed = t - crossing / 2;
      if (passed >= 0) {
        const since = mod(passed, every);
        fade(c, min(1, since / 1.5, (every - since) / 1.5) * 0.8, () => {
          c.fillStyle = '#e3c08a';
          c.font = `800 ${u * 9}px system-ui,sans-serif`;
          c.textAlign = 'center';
          c.fillText(String(floor(passed / every) % 100 + 1), middle, ground - u * 17);
        });
      }
      cloud(c, middle - u * 17, ground + u * 9, u * 0.95, '#43344b');
      cloud(c, middle + u * 17, ground + u * 10, u * 0.95, '#43344b');
      hills(c, w, h, h * 0.91, u * 2, 6, 4, '#1c192a');
    },
  },

  mushrooms: {
    // Trees and mushrooms stand still. Only their light, the spores and the snail move.
    back(c, w, h, u) {
      sky(c, w, h, '#11151c', '#1c2226', '#27262b');
      glow(c, w / 2, h / 2, max(w, h) * 0.45, '120,100,80', 0.25);
      TRUNKS.forEach(([x, , size], i) => {
        const near = i > 9;
        const middle = near ? (i - 10) / 5 * w : (i + x * 0.6) / 10 * w;
        const width = u * (near ? 5 + size * 4 : 2 + size * 2);
        fill(c, near ? '#0f1216' : '#1a2023', () => {
          c.moveTo(middle - width * 0.6, 0);
          c.bezierCurveTo(middle - width * 0.4, h * 0.5, middle - width * 0.6, h * 0.75, middle - width * 1.6, h * 0.9);
          c.lineTo(middle + width * 1.6, h * 0.9);
          c.bezierCurveTo(middle + width * 0.6, h * 0.75, middle + width * 0.3, h * 0.5, middle + width * 0.6, 0);
        });
      });
      hills(c, w, h, h * 0.84, u * 2, 7, 2, '#171b1b');
      const scale = mushroomScale(w, h, u);
      for (const [x, y, size, light, cap] of MUSHROOMS) at(c, x * w, y * h, size * scale, 0, () => mushroom(c, light, cap));
      hills(c, w, h, h * 0.9, u * 1.6, 8, 5, '#0f1212');
    },
    draw(c, w, h, u, t) {
      const scale = mushroomScale(w, h, u);
      for (const [x, y, size, light, , phase] of MUSHROOMS) {
        const breath = 0.5 + 0.5 * sin(t * 0.4 + phase);
        at(c, x * w, y * h, size * scale, 0, () => {
          glow(c, 0, -17, 21, light, breath * 0.3);
          fade(c, 0.4 + breath * 0.35, () => {
            for (const [dx, dy, r] of SPOTS) oval(c, dx, dy, r, r * 0.8, '#e6c391');
          });
        });
      }
      at(c, mod(t * u * 0.5 + w * 0.1, w * 1.3) - w * 0.1, h * 0.905, u * 0.62, 0, () => snail(c, t));
      for (const [x, y, size] of SPORES) {
        const height = mod(y - t * 0.012 * (0.5 + size), 1);
        glow(c, x * w + sin(t * 0.25 + size * 9) * u * 3, h * (0.15 + height * 0.72), u * 1.6,
          '226,180,110', sin(height * Math.PI) * (0.25 + size * 0.4));
      }
    },
  },

  dragon: {
    back: (c, w, h) => sky(c, w, h, '#121326', '#231d38', '#432d40'),
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 90, 0.9);
      const flight = mod(t + 4, 17) / 5.5; // a shooting star glides for several seconds
      if (flight < 1) {
        const x = w * (0.95 - flight * 0.75), y = h * (0.08 + flight * 0.2);
        fade(c, sin(flight * Math.PI) * 0.7, () => {
          line(c, gradient(c, x, y, x + u * 22, y - u * 7, '#e3b878', 'rgba(227,184,120,0)'), u * 0.7, () => {
            c.moveTo(x, y);
            c.lineTo(x + u * 22, y - u * 7);
          });
          star(c, x, y, u * 1.8, '#ecd09c');
        });
      }
      for (let i = 0; i < 4; i++) {
        cloud(c, mod(i * 0.4 * w - t * u * 0.4, w * 1.6) - w * 0.3, h * (0.3 + i % 2 * 0.42), u * 0.55, 'rgba(90,68,96,.35)');
      }
      const scale = min(w, h) / 105, y = h / 2 + sin(t * 0.28) * u * 1.6;
      glow(c, w / 2, y, scale * 62, '180,120,90', 0.28);
      at(c, w * 0.48, y, scale, 0, () => {
        cloud(c, -2, 27, 1.75, '#4b3a55');
        dragon(c, t);
        cloud(c, -20, 32, 0.95, '#6a5268');
        cloud(c, 21, 33, 1, '#6a5268');
        cloud(c, 1, 35, 0.9, '#745b6d');
        for (let i = 0; i < 7; i++) {
          const age = mod(t * 0.075 + i / 7, 1);
          fade(c, sin(age * Math.PI) * 0.85, () =>
            star(c, 41 + age * 12 + sin(age * 6 + i) * 3, 9 - age * 40, 1 + age * 1.7, '#e3b878'));
        }
      });
    },
  },

  train: {
    back(c, w, h, u) {
      sky(c, w, h, '#131528', '#272140', '#4b3344');
      glow(c, w * 0.2, h * 0.22, u * 28, '215,170,105', 0.26);
      moon(c, w * 0.2, h * 0.22, u * 7);
    },
    draw(c, w, h, u, t) {
      const row = (count, speed, y, scale, color, width) => {
        for (let i = 0; i < count; i++) {
          cloud(c, mod(i / count * w * width - t * u * speed, w * width) - w * (width - 1) / 2,
            y + sin(i * 2.4) * u * 1.5, scale * (1 + sin(i * 5) * 0.15), color);
        }
      };
      // Upright, the train is wider than the screen and slowly passes back and forth.
      const upright = h > w;
      const scale = upright ? w / 92 : min(w / 148, h / 100);
      const pan = upright ? sin(t * 0.09 + 1) * (166 * scale - w) / 2 : 0;
      const y = h * 0.62;
      starrySky(c, w, h, u, t, 60, 0.6);
      row(6, 0.5, h * 0.55, u * 0.7, '#38294a', 1.8);
      row(9, 1.3, y + scale * 21, min(scale, u) * 0.95, '#4a3850', 1.5);
      at(c, w / 2 - pan, y, scale, 0, () => {
        line(c, '#8a6a4c', 1.2, () => {
          c.moveTo(-400, 13.6);
          c.lineTo(400, 13.6);
        });
        wagon(c, -54, '#5b6d72', '#38474f', 1, t, elephant);
        wagon(c, -23, '#855a62', '#543844', 2, t, bunny);
        wagon(c, 8, '#8a6d48', '#594433', 3, t, bear);
        at(c, 45, sin(t * 0.8) * 0.4, 1, 0, () => engine(c, t));
      });
      const front = max(y + scale * 33, h * 0.93);
      row(8, 1.9, front, u * 1.25, '#2c2237', 1.5);
      c.fillStyle = '#2c2237';
      c.fillRect(0, front, w, h);
    },
  },
};

function snowfall(c, w, h, u, t, flakes, speed, size) {
  for (const [x, y, pace, phase] of flakes) {
    const py = mod(y + t * speed * (0.6 + pace * 0.6), 1.05) * h;
    const r = u * size * (0.6 + pace * 0.7);
    fade(c, 0.35 + phase * 0.3, () => oval(c, mod(x * w + sin(t * 0.25 + phase * TAU) * u * 5, w), py, r, r, '#c9bfc2'));
  }
}
function pine(c, x, y, scale, color, snow) {
  at(c, x, y, scale, 0, () => {
    fill(c, '#2c2328', () => c.rect(-1.4, -4, 2.8, 5));
    for (const [top, bottom, half] of [[-19, -3, 11], [-28, -13, 8.6], [-36, -22, 6]]) {
      fill(c, color, () => {
        c.moveTo(0, top - 3);
        c.quadraticCurveTo(half * 0.35, (top + bottom) / 2, half, bottom);
        c.quadraticCurveTo(0, bottom + 3, -half, bottom);
        c.quadraticCurveTo(-half * 0.35, (top + bottom) / 2, 0, top - 3);
      });
      if (snow) fill(c, snow, () => {
        c.moveTo(0, top - 3);
        c.quadraticCurveTo(half * 0.35, (top + bottom) / 2, half, bottom);
        c.quadraticCurveTo(half * 0.45, bottom - 3.4, half * 0.2, bottom - 5);
        c.quadraticCurveTo(-half * 0.1, bottom - 8, 0, top - 3);
      });
    }
  });
}
// Water surface with rounded waves that drift sideways.
function waves(c, w, h, y, height, length, shift, color) {
  fill(c, color, () => {
    c.moveTo(0, h);
    for (let x = 0; x <= w + length / 8; x += length / 8) {
      c.lineTo(x, y + height * sin((x + shift) / length * TAU) + height * 0.4 * sin((x - shift * 0.6) / length * 2.6 * TAU));
    }
    c.lineTo(w + length, h);
  });
}

function whale(c, t, body, shade, belly) {
  at(c, -30, 1, 1, sin(t * 0.5) * 0.12, () => fill(c, shade, () => { // flukes
    c.moveTo(6, -3);
    c.quadraticCurveTo(-6, -3, -11, -8);
    c.bezierCurveTo(-15, -16, -23, -19, -28, -17);
    c.bezierCurveTo(-27, -9, -21, -4, -15, -2);
    c.bezierCurveTo(-21, 0, -25, 4, -25, 10);
    c.bezierCurveTo(-18, 11, -11, 6, -8, 2);
    c.quadraticCurveTo(-2, 4, 6, 4);
  }));
  fill(c, gradient(c, 0, -20, 0, 18, body, shade), () => {
    c.moveTo(-36, -1);
    c.bezierCurveTo(-20, -5, -12, -20, 12, -20);
    c.bezierCurveTo(34, -20, 43, -7, 42, 4);
    c.bezierCurveTo(40, 17, 18, 20, 0, 17);
    c.bezierCurveTo(-16, 14, -24, 6, -36, 3);
  });
  fill(c, belly, () => {
    c.moveTo(42, 4);
    c.bezierCurveTo(28, 9, 12, 6, -12, 13);
    c.bezierCurveTo(4, 20, 38, 20, 42, 4);
  });
  for (let i = 0; i < 4; i++) line(c, 'rgba(50,55,80,.35)', 0.6, () => {
    c.moveTo(36 - i * 2, 9 + i * 1.9);
    c.quadraticCurveTo(20 - i, 9.4 + i * 2.1, 4 + i * 2, 12 + i * 1.6);
  });
  sleepingEye(c, 28, 0, 2.3, '#1b2136', 1.1);
  oval(c, 32, 4.6, 2.4, 1.3, 'rgba(190,115,105,.35)');
  at(c, 10, 11, 1, 0.5 + sin(t * 0.45) * 0.16, () => fill(c, shade, () => {
    c.moveTo(4, -2);
    c.bezierCurveTo(4, 9, -4, 16, -13, 17);
    c.bezierCurveTo(-11, 9, -9, 1, -4, -2);
  }));
  for (const [x, y, r] of [[-4, -12, 1.2], [3, -14.5, 0.9], [-10, -8, 0.9], [9, -12, 0.7]]) oval(c, x, y, r, r * 0.8, 'rgba(205,200,220,.18)');
}
const JELLIES = [ // x, y, size, light, color, phase
  [0.16, 0.24, 0.62, '190,120,150', '#a4708a', 0], [0.83, 0.17, 0.8, '150,130,190', '#7d74a4', 2],
  [0.9, 0.74, 0.5, '205,150,110', '#a98263', 4], [0.12, 0.76, 0.72, '150,130,190', '#7d74a4', 5],
];
function jellyfish(c, t, light, color) {
  const pulse = sin(t * 0.7) * 0.06;
  glow(c, 0, 0, 30, light, 0.38);
  for (let i = -3; i <= 3; i++) fade(c, 0.5, () => line(c, color, i % 2 ? 0.8 : 1.5, () => {
    c.moveTo(i * 2.7, 0);
    for (let k = 1; k <= 8; k++) c.lineTo(i * 2.7 + sin(t * 0.7 - k * 0.6 + i) * k * 0.4, k * (i % 2 ? 3.6 : 2.6));
  }));
  c.save();
  c.scale(1 + pulse, 1 - pulse);
  fill(c, color, () => {
    c.moveTo(-11, 1);
    c.bezierCurveTo(-12, -17, 12, -17, 11, 1);
    for (let i = 0; i < 5; i++) c.quadraticCurveTo(8.8 - i * 4.4, 4, 6.6 - i * 4.4, 1);
  });
  oval(c, -3.4, -6.4, 3.4, 2, 'rgba(240,215,205,.25)', -0.5);
  c.restore();
}

function fox(c, t) {
  const breath = 1 + sin(t * 0.75) * 0.02;
  oval(c, 0, 13, 31, 4, 'rgba(20,18,30,.35)');
  c.save();
  c.translate(0, 13);
  c.scale(1, breath);
  c.translate(0, -13);
  fill(c, gradient(c, 0, -17, 0, 14, '#a8663f', '#7a452f'), () => {
    c.moveTo(-24, 10);
    c.bezierCurveTo(-27, -8, -8, -18, 8, -17);
    c.bezierCurveTo(26, -15, 32, 2, 25, 12);
    c.quadraticCurveTo(0, 16, -24, 10);
  });
  c.restore();
  fill(c, gradient(c, -20, 0, 26, 0, '#b0704a', '#8c5136'), () => { // tail around the body
    c.moveTo(27, 0);
    c.bezierCurveTo(37, 15, 12, 20, -4, 15);
    c.bezierCurveTo(-10, 12, -7, 5, 1, 6);
    c.bezierCurveTo(12, 8, 20, 5, 27, 0);
  });
  fill(c, '#c9b096', () => {
    c.moveTo(4, 6.3);
    c.bezierCurveTo(-4, 5, -11, 8, -14, 13.5);
    c.bezierCurveTo(-8, 17, 0, 17, 5, 16.6);
    c.quadraticCurveTo(1, 14, 5, 12.4);
    c.quadraticCurveTo(0, 9.5, 4, 6.3);
  });
  at(c, -17, 3 + sin(t * 0.75) * 0.3, 1.05, -0.08, () => {
    for (const side of [-1, 1]) {
      fill(c, '#8c5136', () => {
        c.moveTo(side * 2.5, -7);
        c.quadraticCurveTo(side * 6, -15, side * 9.5, -17);
        c.quadraticCurveTo(side * 12, -9, side * 10.4, -2);
      });
      fill(c, '#3b2529', () => {
        c.moveTo(side * 5.4, -8);
        c.quadraticCurveTo(side * 7.4, -12.4, side * 9, -13.6);
        c.quadraticCurveTo(side * 10, -8.6, side * 9, -4.6);
      });
    }
    fill(c, '#b0704a', () => {
      c.moveTo(-11.5, -2);
      c.bezierCurveTo(-9, -11, 9, -11, 11.5, -2);
      c.bezierCurveTo(9, 5, 4, 8, 0, 10.6);
      c.bezierCurveTo(-4, 8, -9, 5, -11.5, -2);
    });
    for (const side of [-1, 1]) fill(c, '#d0b89e', () => {
      c.moveTo(side * 11.5, -2);
      c.bezierCurveTo(side * 8, 1, side * 3, 1.5, 0, 10.6);
      c.bezierCurveTo(side * 4, 8, side * 9, 5, side * 11.5, -2);
    });
    oval(c, 0, 9.4, 1.8, 1.4, '#241a1c');
    for (const side of [-1, 1]) sleepingEye(c, side * 5, -1.6, 2, '#33211f', 1);
  });
}

function lighthouse(c) {
  fill(c, gradient(c, -10, 0, 10, 0, '#a08d84', '#5b4d55'), () => {
    c.moveTo(-7, -58);
    c.lineTo(7, -58);
    c.lineTo(11, 2);
    c.lineTo(-11, 2);
  });
  for (const y of [-48, -26, -4]) {
    const half = a => 7 + (a + 58) / 60 * 4;
    fill(c, gradient(c, -10, 0, 10, 0, '#8d4c48', '#54303a'), () => {
      c.moveTo(-half(y - 5), y - 5);
      c.lineTo(half(y - 5), y - 5);
      c.lineTo(half(y + 6), y + 6);
      c.lineTo(-half(y + 6), y + 6);
    });
  }
  for (const y of [-36, -15]) fill(c, '#d6a765', () => box(c, -1.7, y, 3.4, 5, 1.6));
  fill(c, '#3b2f3d', () => box(c, -10, -61, 20, 3.4, 1.2));
  fill(c, '#c99c5e', () => c.rect(-5, -70, 10, 9));
  for (const x of [-5, 0, 5]) line(c, '#3b2f3d', 0.9, () => {
    c.moveTo(x, -70);
    c.lineTo(x, -61);
  });
  fill(c, '#7c4545', () => {
    c.moveTo(-7, -70);
    c.quadraticCurveTo(-1, -73, 0, -79);
    c.quadraticCurveTo(1, -73, 7, -70);
  });
}
function boat(c) {
  line(c, '#6d5140', 1.1, () => {
    c.moveTo(0, -1);
    c.lineTo(0, -25);
  });
  fill(c, '#a58c78', () => {
    c.moveTo(1.4, -24);
    c.quadraticCurveTo(13, -13, 13.5, -4.5);
    c.quadraticCurveTo(7, -3, 1.4, -4.5);
  });
  fill(c, '#8a5f58', () => {
    c.moveTo(-1.4, -21);
    c.quadraticCurveTo(-9, -12, -10, -4.5);
    c.quadraticCurveTo(-5, -3.4, -1.4, -4.5);
  });
  fill(c, gradient(c, 0, -2, 0, 7, '#7d5a48', '#4a3538'), () => {
    c.moveTo(-16, -2);
    c.quadraticCurveTo(0, 0.5, 17, -3);
    c.quadraticCurveTo(13, 7, 8, 7);
    c.lineTo(-9, 7);
    c.quadraticCurveTo(-14, 6, -16, -2);
  });
  glow(c, -12, -6, 11, '236,185,110', 0.6);
  oval(c, -12, -5.4, 1.5, 1.9, '#e2b472');
}

function planet(c, r, light, mid, dark, bands) {
  c.save();
  c.beginPath();
  c.arc(0, 0, r, 0, TAU);
  c.clip();
  c.fillStyle = gradient(c, -r, -r * 0.6, r, r * 0.6, light, mid, dark);
  c.fillRect(-r, -r, r * 2, r * 2);
  for (const [y, height] of bands) oval(c, 0, y * r, r * 1.1, height * r, 'rgba(60,35,60,.22)', 0);
  c.restore();
}
function rocket(c, t) {
  for (let i = 0; i < 7; i++) { // soft puffs instead of a flame
    const age = mod(t * 0.07 + i / 7, 1);
    fade(c, sin(age * Math.PI) * 0.35, () => oval(c, sin(age * 5 + i) * 3, 27 + age * 34, 3 + age * 6, 3 + age * 6, '#a07f86'));
  }
  glow(c, 0, 27, 17, '236,170,100', 0.42 + sin(t * 0.8) * 0.1);
  for (const side of [-1, 1]) fill(c, '#8d4c48', () => {
    c.moveTo(side * 9, 5);
    c.quadraticCurveTo(side * 21, 13, side * 19, 27);
    c.quadraticCurveTo(side * 13, 20, side * 7, 20);
  });
  fill(c, '#4a3a48', () => box(c, -6, 19, 12, 6, 2));
  fill(c, gradient(c, -13, 0, 13, 0, '#b3a094', '#6a5b68'), () => {
    c.moveTo(0, -36);
    c.bezierCurveTo(15, -22, 16, 4, 9, 21);
    c.lineTo(-9, 21);
    c.bezierCurveTo(-16, 4, -15, -22, 0, -36);
  });
  fill(c, '#93504b', () => {
    c.moveTo(0, -36);
    c.quadraticCurveTo(7.6, -29, 10.4, -20);
    c.quadraticCurveTo(0, -16.6, -10.4, -20);
    c.quadraticCurveTo(-7.6, -29, 0, -36);
  });
  oval(c, 0, -4, 10.4, 10.4, '#c08f5c');
  oval(c, 0, -4, 8.8, 8.8, '#3a2f45');
  glow(c, 0, -4, 10, '226,175,110', 0.35);
  c.save();
  c.beginPath();
  c.arc(0, -4, 8.7, 0, TAU);
  c.clip();
  at(c, 0, -1 + sin(t * 0.7) * 0.3, 0.86, 0.12, () => bear(c));
  c.restore();
  star(c, 0, 13, 3.4, '#d9b57a');
}

function reindeer(c, step, color, shade) {
  const leg = (x, phase, tone) => {
    const swing = sin(step + phase) * 0.4;
    at(c, x, 5, 1, swing, () => {
      line(c, tone, 2.1, () => {
        c.moveTo(0, 0);
        c.lineTo(0, 7);
      });
      at(c, 0, 7, 1, max(0, -swing) * 1.4, () => line(c, tone, 1.6, () => {
        c.moveTo(0, 0);
        c.lineTo(0, 6);
      }));
    });
  };
  leg(-8, 2.2, shade);
  leg(7, 4, shade);
  oval(c, 0, 0, 13, 7.6, color);
  oval(c, -12.6, -3, 2.6, 2, '#b09a86', 0.6);
  fill(c, color, () => { // neck
    c.moveTo(4, -4);
    c.quadraticCurveTo(11, -8, 13, -16);
    c.lineTo(19, -14);
    c.quadraticCurveTo(18, -2, 11, 4);
  });
  leg(-6, 5.3, color);
  leg(9, 1, color);
  for (const back of [1, 0]) line(c, back ? '#6d5444' : '#94765a', 1.2, () => {
    const x = 14.5 + back * 2.5;
    c.moveTo(x, -18);
    c.bezierCurveTo(x - 5, -23, x - 4, -28, x - 1, -32);
    c.moveTo(x - 3.6, -24);
    c.quadraticCurveTo(x + 1, -25, x + 2.4, -29);
    c.moveTo(x - 3.4, -26);
    c.quadraticCurveTo(x - 7, -27, x - 8, -30);
  });
  oval(c, 12, -17.6, 3.2, 1.4, shade, 0.4);
  oval(c, 18.6, -15, 6.2, 4.2, color, 0.32);
  oval(c, 23.6, -12.8, 1.4, 1.2, '#33211f');
  sleepingEye(c, 18.4, -16, 1.3, '#2b1f22', 0.8);
  line(c, '#93504b', 1.8, () => {
    c.moveTo(9.6, -6.4);
    c.quadraticCurveTo(14, -4.4, 17.4, -6);
  });
  oval(c, 13.8, -4, 1.3, 1.3, '#d9b57a');
}
function sleigh(c, t) {
  at(c, -7, -16, 1, sin(t * 0.4) * 0.05, () => bear(c));
  at(c, 6, -14, 0.9, sin(t * 0.4 + 1) * 0.05, () => bunny(c));
  fill(c, gradient(c, 0, -14, 0, 9, '#93504b', '#5a3236'), () => {
    c.moveTo(-23, -19);
    c.bezierCurveTo(-17, -19, -17, -9, -8, -9);
    c.lineTo(9, -9);
    c.bezierCurveTo(15, -9, 14, -14, 20, -15);
    c.bezierCurveTo(21, 2, 14, 8, 6, 8);
    c.lineTo(-10, 8);
    c.bezierCurveTo(-20, 8, -20, -6, -23, -19);
  });
  line(c, '#d0a066', 1.1, () => {
    c.moveTo(-15.4, -4);
    c.quadraticCurveTo(-14, 4, -7, 4.4);
    c.lineTo(6, 4.4);
    c.quadraticCurveTo(13, 4, 15.6, -4);
  });
  star(c, 0, -2.4, 3, '#d9b57a');
  line(c, '#a98560', 1.6, () => {
    c.moveTo(-22, 14);
    c.lineTo(17, 14);
    c.bezierCurveTo(26, 14, 27, 5, 21, 5);
    for (const x of [-10, 8]) {
      c.moveTo(x, 8);
      c.lineTo(x, 14);
    }
  });
  glow(c, 23, -16, 19, '236,185,110', 0.55);
  fill(c, '#e2b472', () => box(c, 21.2, -18.6, 3.8, 5, 1.4));
}

function owl(c, t, body, shade, phase, awake) {
  const breath = sin(t * 0.7 + phase);
  at(c, 0, 0, 1, sin(t * 0.3 + phase) * 0.025, () => {
    for (const side of [-1, 1]) fill(c, body, () => { // ear tufts
      c.moveTo(side * 3, -30);
      c.quadraticCurveTo(side * 8, -34, side * 11.6, -37);
      c.quadraticCurveTo(side * 12.6, -30, side * 11.6, -24);
    });
    fill(c, gradient(c, 0, -34, 0, 2, body, shade), () => {
      c.moveTo(0, -33 - breath * 0.3);
      c.bezierCurveTo(17, -33, 16 + breath * 0.4, -14, 14 + breath * 0.4, -8);
      c.bezierCurveTo(12, 3, 5, 3, 0, 3);
      c.bezierCurveTo(-5, 3, -12, 3, -14 - breath * 0.4, -8);
      c.bezierCurveTo(-16 - breath * 0.4, -14, -17, -33, 0, -33 - breath * 0.3);
    });
    oval(c, 0, -7, 8.4, 8.6, '#a48c74');
    for (let row = 0; row < 3; row++) for (let i = -1; i <= 1; i++) line(c, shade, 0.8, () =>
      c.arc(i * 4.4 + (row % 2) * 2.2 - (row % 2 ? 1.1 : 0), -11.5 + row * 4, 1.7, 0.1 * Math.PI, 0.9 * Math.PI));
    for (const side of [-1, 1]) {
      oval(c, side * 12.4, -9, 4, 10, shade, side * 0.16);
      oval(c, side * 5.6, -22, 6.8, 7, '#b39c82');
      if (awake > 0.02) {
        oval(c, side * 5.6, -22, 4, 4 * awake, '#d9a95c');
        oval(c, side * 5.6, -22, 2.3, min(2.3, 4 * awake), '#241a1c');
      }
      if (awake < 0.6) fade(c, 1 - awake / 0.6, () => sleepingEye(c, side * 5.6, -22.6, 2.9, '#33262a', 1.1));
      for (const toe of [-1.4, 1.4]) oval(c, side * 4.4 + toe, 3, 1.2, 2, '#b98a55');
    }
    fill(c, '#c0924f', () => {
      c.moveTo(-1.9, -20);
      c.quadraticCurveTo(0, -21.4, 1.9, -20);
      c.quadraticCurveTo(1, -16.4, 0, -15.4);
      c.quadraticCurveTo(-1, -16.4, -1.9, -20);
    });
  });
}

function balloon(c, t, one, two, phase, passenger) {
  const flame = 0.5 + 0.5 * sin(t * 0.35 + phase);
  glow(c, 0, -34, 40, '226,165,105', 0.16 + flame * 0.16);
  const skin = half => {
    c.moveTo(0, -62);
    c.bezierCurveTo(half * 1.32, -62, half * 1.3, -30, half * 0.26, -14);
    c.lineTo(-half * 0.26, -14);
    c.bezierCurveTo(-half * 1.3, -30, -half * 1.32, -62, 0, -62);
  };
  [[25, one], [17.5, two], [9, one], [2.6, two]].forEach(([half, color]) => fill(c, color, () => skin(half)));
  fill(c, gradient(c, -24, 0, 24, 0, 'rgba(240,205,160,.12)', 'rgba(20,15,35,.05)', 'rgba(20,15,35,.42)'), () => skin(25));
  glow(c, 0, -20, 17, '240,185,110', 0.2 + flame * 0.35);
  for (const x of [-1, 1]) line(c, '#7d6350', 0.6, () => {
    c.moveTo(x * 6, -14);
    c.lineTo(x * 5.6, 1);
  });
  at(c, 0, -2.6, 0.62, sin(t * 0.4 + phase) * 0.07, () => passenger(c));
  fill(c, gradient(c, 0, 0, 0, 9, '#8f6a48', '#5b4336'), () => box(c, -7, 0.6, 14, 9, 2.4));
  line(c, '#b58c60', 1, () => {
    c.moveTo(-6.4, 1.2);
    c.lineTo(6.4, 1.2);
  });
  line(c, 'rgba(50,34,34,.5)', 0.6, () => {
    for (const y of [4, 6.6]) {
      c.moveTo(-6, y);
      c.lineTo(6, y);
    }
  });
}

function duck(c, body, shade, small) {
  fill(c, gradient(c, 0, -8, 0, 7, body, shade), () => {
    c.moveTo(-17, -6);
    c.bezierCurveTo(-13, -5, -8, -7, 0, -6);
    c.bezierCurveTo(8, -6, 13, -5, 13, 1);
    c.bezierCurveTo(12, 7, -11, 7, -14, 1);
    c.quadraticCurveTo(-15, -2, -17, -6);
  });
  fill(c, shade, () => {
    c.moveTo(-10, -4);
    c.bezierCurveTo(-3, -7, 5, -5, 5, -1);
    c.bezierCurveTo(1, 4, -7, 3, -10, -4);
  });
  const size = small ? 1.2 : 1;
  fill(c, body, () => {
    c.moveTo(4, -3);
    c.quadraticCurveTo(6, -8, 6, -12);
    c.lineTo(13, -12);
    c.quadraticCurveTo(14, -5, 12, 0);
  });
  oval(c, 9.6, -13, 5.4 * size, 5 * size, body);
  fill(c, '#b98a4a', () => {
    c.moveTo(13.4 * (small ? 1.05 : 1), -14.6);
    c.quadraticCurveTo(18, -13.6, 20, -11.8);
    c.quadraticCurveTo(17, -10, 13.4, -10.8);
  });
  sleepingEye(c, 11, -14, 1.5, '#2b1f22', 0.9);
}
function lilyPad(c, r, color, flower) {
  fill(c, color, () => {
    c.save();
    c.scale(1, 0.34);
    c.moveTo(0, 0);
    c.arc(0, 0, r, -0.5, TAU - 1);
    c.closePath();
    c.restore();
  });
  if (!flower) return;
  glow(c, 0, -4, 15, '215,140,140', 0.3);
  for (const [angle, length, tone] of [[-1.15, 7.4, '#8d5a68'], [1.15, 7.4, '#8d5a68'], [-0.62, 8.4, '#a86f78'], [0.62, 8.4, '#a86f78'], [0, 8.8, '#bd8786']]) {
    at(c, 0, 0, 1, angle, () => oval(c, 0, -length / 2, 2.4, length / 2, tone));
  }
  oval(c, 0, -1.4, 2.2, 1.4, '#d9ab66');
}
function frog(c, t) {
  oval(c, 0, -4, 9.5, 6 + sin(t * 0.8) * 0.25, '#6c8258');
  for (const side of [-1, 1]) {
    oval(c, side * 8, -1, 4, 2.4, '#56694a');
    oval(c, side * 4.4, -9.4, 2.9, 2.9, '#6c8258');
    sleepingEye(c, side * 4.4, -9.6, 1.6, '#24301f', 0.9);
    oval(c, side * 6, -4.4, 1.5, 0.9, 'rgba(200,125,100,.4)');
  }
  oval(c, 0, -1.8, 5.4, 2.8, '#93996a');
  line(c, '#24301f', 0.8, () => c.arc(0, -7, 3.6, 0.2 * Math.PI, 0.8 * Math.PI));
}
function lantern(c, t, phase) {
  const light = 0.5 + 0.5 * sin(t * 0.5 + phase);
  glow(c, 0, -5, 22, '232,170,95', 0.36 + light * 0.2);
  fill(c, gradient(c, 0, -13, 0, 0, '#a8693f', '#dba35d'), () => box(c, -5, -13, 10, 13, 2));
  oval(c, 0, -3.6, 1.6, 2.8, '#f0cf92');
  oval(c, 0, 0.4, 8, 1.8, '#4b3a44');
  for (let i = 0; i < 5; i++) fade(c, 0.34 - i * 0.055, () =>
    line(c, '#d6a05c', 1.2, () => {
      const y = 4 + i * 3, half = (4.6 - i * 0.5) * (0.8 + 0.2 * sin(t * 0.8 + i * 1.7 + phase));
      c.moveTo(-half, y);
      c.lineTo(half, y);
    }));
}

Object.assign(scenes, {
  whale: {
    back(c, w, h, u) {
      sky(c, w, h, '#1d3142', '#16263a', '#101a2c', '#0b1120');
      for (const [x, y, size] of [[0.08, 0.95, 26], [0.34, 1, 30], [0.7, 0.99, 34], [0.97, 0.96, 24]]) oval(c, x * w, y * h + u * 6, u * size, u * 15, '#0d1522');
    },
    draw(c, w, h, u, t) {
      soft(c, w, h * 0.75, g => { // light from the surface
        const across = w / u / 100;
        for (let i = 0; i < 5; i++) {
          const x = 8 + i * 21 + sin(t * 0.09 + i * 2) * 6 / across;
          fade(g, 0.1 + 0.05 * sin(t * 0.2 + i * 1.9), () => fill(g, gradient(g, 0, 0, 0, 100, 'rgba(150,180,180,.8)', 'rgba(150,180,180,0)'), () => {
            g.moveTo(x, 0);
            g.lineTo(x + 9 / across, 0);
            g.lineTo(x + 2 / across, 100);
            g.lineTo(x - 26 / across, 100);
          }));
        }
      });
      for (const [x, y, size, light, color, phase] of JELLIES) {
        at(c, x * w + sin(t * 0.11 + phase) * u * 4, y * h + sin(t * 0.17 + phase) * u * 5, u * size, sin(t * 0.15 + phase) * 0.12,
          () => jellyfish(c, t + phase, light, color));
      }
      const scale = min(w / 112, h / 100) * (h > w ? 1 : 0.95), y = h * 0.47 + sin(t * 0.22) * u * 3;
      glow(c, w / 2, y, scale * 66, '95,120,165', 0.3);
      at(c, w * 0.53, y, scale, -0.05 + sin(t * 0.22 + 1) * 0.03, () => whale(c, t, '#62749a', '#3b4868', '#9c95a3'));
      at(c, w * 0.4 + sin(t * 0.13) * u * 3, y + scale * 33 + sin(t * 0.27 + 2) * u * 2, scale * 0.42, -0.1, () => whale(c, t * 1.2, '#7d83a4', '#525a7a', '#aca3ab'));
      for (const [x, y0, size, phase] of SPORES) {
        const height = mod(y0 - t * 0.014 * (0.5 + size), 1), r = u * (0.5 + size * 1.1);
        fade(c, sin(height * Math.PI) * 0.4, () => line(c, '#a9c0c8', u * 0.22, () =>
          c.arc(x * w + sin(t * 0.3 + phase * 9) * u * 2, height * h, r, 0, TAU)));
      }
      for (let i = 0; i < 13; i++) { // seaweed
        const [x, size, , phase] = GRASS[i * 3], left = x * w, tall = u * (14 + size * 20);
        line(c, i % 2 ? '#1b3436' : '#172a33', u * 1.7, () => {
          c.moveTo(left, h + u);
          c.bezierCurveTo(left + sin(t * 0.3 + phase * 6) * u * 4, h - tall * 0.4, left - sin(t * 0.3 + phase * 6) * u * 4, h - tall * 0.7,
            left + sin(t * 0.3 + phase * 6 + 1) * u * 6, h - tall);
        });
      }
    },
  },

  fox: {
    back(c, w, h, u) {
      sky(c, w, h, '#141a2c', '#272a42', '#453a4c');
      glow(c, w * 0.24, h * 0.2, u * 32, '205,165,115', 0.28);
      hills(c, w, h, h * 0.6, u * 3, 5, 1, '#343650');
      for (let i = 0; i < 9; i++) pine(c, (i + TRUNKS[i][0] * 0.7) / 8.6 * w, h * 0.645, u * (0.55 + TRUNKS[i][2] * 0.3), '#2a3146');
      hills(c, w, h, h * 0.67, u * 2.5, 6, 3, '#403f59');
      for (const [x, y, size] of [[0.06, 0.75, 1.35], [0.9, 0.74, 1.6], [0.72, 0.71, 0.95], [0.26, 0.71, 0.85]]) pine(c, x * w, y * h, u * size, '#22303a', '#5f5d75');
      hills(c, w, h, h * 0.75, u * 2, 4, 5, '#544f69');
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 45, 0.45);
      moon(c, w * 0.24, h * 0.2, u * 7);
      snowfall(c, w, h, u, t, SPORES, 0.018, 0.4);
      const scale = u * (h > w ? 1.12 : 0.85), y = h * (h > w ? 0.79 : 0.81);
      glow(c, w / 2, y, scale * 48, '215,150,100', 0.26);
      at(c, w * 0.51, y, scale, 0, () => fox(c, t));
      hills(c, w, h, y + scale * 17, u * 1.4, 7, 2, '#5f5a73');
      snowfall(c, w, h, u, t, FLIES, 0.026, 0.75);
    },
  },

  lighthouse: {
    back(c, w, h, u) {
      sky(c, w, h * 0.7, '#121728', '#242541', '#4a3a4c');
      hills(c, w, h * 0.7, h * 0.645, u, 5, 2, '#2f2c43');
    },
    draw(c, w, h, u, t) {
      const upright = h > w, x = w * (upright ? 0.7 : 0.74), base = h * 0.68, scale = upright ? w / 118 : h / 125;
      starrySky(c, w, h, u, t, 80, 0.55);
      for (let i = 0; i < 3; i++) cloud(c, mod(i * 0.5 * w - t * u * 0.35, w * 1.5) - w * 0.25, h * (0.16 + i * 0.09), u * 0.5, 'rgba(90,75,105,.4)');
      const lampY = base - 65.5 * scale;
      for (const turn of [0, Math.PI]) { // the beam turns once in 40 seconds
        const side = cos(t * 0.157 + turn), reach = side * max(w, h) * 0.95;
        if (abs(side) > 0.03) fade(c, abs(side) ** 1.5 * 0.34, () => fill(c, gradient(c, x, 0, x + reach, 0, 'rgba(232,195,130,.85)', 'rgba(232,195,130,.25)', 'rgba(232,195,130,0)'), () => {
          c.moveTo(x, lampY - scale);
          c.lineTo(x + reach, lampY - abs(reach) * 0.15);
          c.lineTo(x + reach, lampY + abs(reach) * 0.09);
          c.lineTo(x, lampY + scale);
        }));
      }
      waves(c, w, h, h * 0.655, u * 0.4, u * 26, t * u * 0.7, '#272d47');
      fill(c, '#241f2f', () => { // rock
        c.moveTo(x - scale * 34, base + scale * 14);
        c.quadraticCurveTo(x - scale * 27, base + scale, x - scale * 14, base);
        c.quadraticCurveTo(x, base - scale * 3, x + scale * 15, base - scale);
        c.quadraticCurveTo(x + scale * 34, base + scale * 3, x + scale * 46, base + scale * 16);
      });
      at(c, x, base, scale, 0, () => lighthouse(c));
      glow(c, x, lampY, scale * 24, '240,195,120', 0.55);
      waves(c, w, h, h * 0.715, u * 0.7, u * 34, -t * u * 0.9, '#222740');
      for (let i = 0; i < 9; i++) { // lamp light on the water
        const half = u * (7 - i * 0.45) * (0.7 + 0.3 * sin(t * 0.5 + i * 2.1));
        fade(c, 0.22 - i * 0.018, () => line(c, '#d9ab6b', u * 0.7, () => {
          c.moveTo(x - half + sin(t * 0.3 + i) * u, h * 0.735 + i * u * 2.6);
          c.lineTo(x + half + sin(t * 0.3 + i) * u, h * 0.735 + i * u * 2.6);
        }));
      }
      at(c, w * 0.27 + sin(t * 0.06) * u * 9, h * 0.772 + sin(t * 0.5) * u * 0.7, u * (upright ? 1.05 : 0.75), sin(t * 0.5 + 1) * 0.045, () => boat(c));
      waves(c, w, h, h * 0.8, u, u * 46, t * u * 1.3, '#1c2036');
      waves(c, w, h, h * 0.89, u * 1.2, u * 58, -t * u * 1.6, '#161a2c');
    },
  },

  space: {
    back(c, w, h, u) {
      sky(c, w, h, '#0e1022', '#1a1733', '#251a36');
      glow(c, w * 0.2, h * 0.7, u * 60, '110,70,120', 0.32);
      glow(c, w * 0.85, h * 0.4, u * 55, '70,80,140', 0.3);
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 90, 1);
      at(c, w * 0.15, h * 0.2, u, 0, () => planet(c, 8, '#8f9a8c', '#5b6c74', '#2c3348', [[-0.3, 0.12], [0.35, 0.16]]));
      at(c, w * 0.88, h * 0.63, u, 0, () => planet(c, 5, '#a87a72', '#74505f', '#3a2b42', [[0.1, 0.18]]));
      at(c, w * 0.1, h * 1.02, u, 0, () => planet(c, 30, '#6c6187', '#463f66', '#231f3a', []));
      for (const [x, y, r] of [[0.02, 0.9, 5], [0.2, 0.94, 3.4], [0.13, 0.985, 6]]) oval(c, x * w, y * h, r * u, r * u * 0.6, 'rgba(30,25,55,.4)', 0.3);
      at(c, w * (h > w ? 0.7 : 0.78), h * (h > w ? 0.21 : 0.27) + sin(t * 0.12) * u, u * 0.95, -0.36, () => {
        const ring = (from, to) => [[29, '#94785f', 2.6], [24.6, '#6d5660', 2.2]].forEach(([r, color, width]) =>
          line(c, color, width, () => c.ellipse(0, 0, r, r * 0.26, 0, from, to)));
        glow(c, 0, 0, 36, '215,155,105', 0.28);
        ring(Math.PI, TAU);
        planet(c, 16, '#c39465', '#94635a', '#4b3350', [[-0.45, 0.1], [0, 0.14], [0.5, 0.12]]);
        ring(0, Math.PI);
      });
      const scale = u * (h > w ? 1.02 : 0.8);
      const x = w * (h > w ? 0.48 : 0.42) + sin(t * 0.1) * u * 9, y = h * (h > w ? 0.55 : 0.46) + sin(t * 0.2) * u * 3;
      glow(c, x, y, scale * 52, '160,115,110', 0.25);
      at(c, x, y, scale, 0.42 + sin(t * 0.1 + 1.5) * 0.12, () => rocket(c, t));
    },
  },

  sleigh: {
    back: (c, w, h) => sky(c, w, h, '#101a2b', '#1c2a40', '#3a3852'),
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 80, 0.55);
      soft(c, w, h * 0.7, g => { // northern lights
        for (const [y, color, phase] of [[39, '90,150,130', 0], [49, '120,105,160', 2.4]]) {
          for (let i = 0; i < 18; i++) {
            const x = i / 17;
            at(g, x * 100, y + 7 * sin(x * 5 + t * 0.07 + phase) + 3 * sin(x * 11 - t * 0.05), 1, 0, () => {
              g.scale(1, 1.65 + 0.45 * sin(x * 7 + t * 0.1 + phase));
              glow(g, 0, 0, 13, color, 0.2 + 0.1 * sin(x * 9 + t * 0.16 + phase));
            });
          }
        }
      });
      const upright = h > w, scale = upright ? w / 138 : min(w / 165, h / 95), ground = h * (upright ? 0.7 : 0.74);
      const row = (count, speed, y, size, color, snow) => {
        for (let i = 0; i < count; i++) {
          const span = w + u * 50;
          pine(c, mod((i + TRUNKS[i][0] * 0.6) / count * span - t * u * speed, span) - u * 25, y + sin(i * 3) * u * 1.2, u * size * (0.8 + TRUNKS[i][2] * 0.5), color, snow);
        }
      };
      hills(c, w, h, ground - u * 13, u * 3.4, 5, 1 + t * 0.006, '#2c3450');
      row(10, 0.8, ground - u * 9, 0.62, '#24304a');
      hills(c, w, h, ground - u * 7, u * 1.6, 6, 3 + t * 0.012, '#434663');
      row(6, 1.8, ground - u * 1.5, 1.05, '#20303c', '#555870');
      fill(c, gradient(c, 0, ground, 0, h, '#54536f', '#2f304a'), () => c.rect(0, ground - u * 3, w, h));
      glow(c, w * 0.42, ground, scale * 58, '220,160,100', 0.24);
      at(c, w / 2 - scale * 3, ground + scale * 5, scale, 0, () => {
        line(c, '#94765a', 0.8, () => {
          c.moveTo(-19, -5);
          c.quadraticCurveTo(4, 1, 13, -8);
          c.moveTo(13, -8);
          c.quadraticCurveTo(28, -2, 41, -10);
        });
        at(c, 9, -11 + sin(t * 1.3) * 0.4, 0.92, 0, () => reindeer(c, t * 1.3, '#7d5c48', '#57403a'));
        at(c, 42, -11 + sin(t * 1.3 + 2) * 0.4, 0.92, 0, () => reindeer(c, t * 1.3 + 2, '#8a6850', '#5f473e'));
        at(c, -37, -13 + sin(t * 0.7) * 0.3, 1, sin(t * 0.5) * 0.012, () => sleigh(c, t));
      });
      line(c, 'rgba(48,46,72,.5)', u * 0.6, () => {
        c.moveTo(0, ground + scale * 6.4);
        c.lineTo(w / 2 - scale * 59, ground + scale * 6.4);
      });
      snowfall(c, w, h, u, t, FLIES, 0.022, 0.6);
    },
  },

  owls: {
    back(c, w, h, u) {
      sky(c, w, h, '#131426', '#252038', '#3d2c3e');
      const r = u * (h > w ? 33 : 34);
      glow(c, w / 2, h * 0.43, r * 2.1, '215,165,105', 0.3);
      hills(c, w, h, h * 0.87, u * 4, 7, 1, '#1d1a2a');
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 60, 0.6);
      const r = u * (h > w ? 33 : 34);
      oval(c, w / 2, h * 0.43, r, r, '#a88560');
      for (const [x, y, size] of [[-0.45, -0.35, 0.2], [0.4, -0.5, 0.14], [0.55, 0.1, 0.17], [-0.15, -0.65, 0.1]]) oval(c, w / 2 + x * r, h * 0.43 + y * r, size * r, size * r * 0.85, '#977552');
      const scale = u * (h > w ? 0.86 : 0.82), y = h * (h > w ? 0.6 : 0.68);
      for (let i = 0; i < 2; i++) cloud(c, mod(i * 0.7 * w - t * u * 0.4, w * 1.6) - w * 0.3, h * (0.34 + i * 0.13), u * 0.7, 'rgba(70,52,78,.45)');
      at(c, w / 2, y, scale, sin(t * 0.25) * 0.006, () => {
        fill(c, '#2f2530', () => { // branch
          c.moveTo(-w / scale, 1);
          c.bezierCurveTo(-40, 6, -10, 1, 20, 2);
          c.bezierCurveTo(40, 3, 60, -4, w / scale, -14);
          c.lineTo(w / scale, -4);
          c.bezierCurveTo(60, 7, 40, 11, 20, 9);
          c.bezierCurveTo(-10, 8, -40, 15, -w / scale, 14);
        });
        for (const [x, y0, angle] of [[-50, 9, 0.5], [-29, 9, 0.1], [47, 7, -0.2], [54, -3, -2.6], [-55, 2, 2.8], [18, 8, 0.2]]) {
          at(c, x, y0, 1, angle + sin(t * 0.35 + x) * 0.09, () => {
            for (const [dy, side] of [[4, 1], [8, -1], [12, 1], [15, 0]]) oval(c, side * 3, dy, 2, 4.2, dy % 8 ? '#4c4a48' : '#5d5247', side * -0.7);
          });
        }
        // One owl at a time slowly opens its eyes, looks and falls asleep again.
        const awake = turn => max(0, min(1, sin(t * 0.14 + turn) * 3 - 1.9));
        at(c, 34, 1.5, 0.98, 0, () => owl(c, t, '#7f6250', '#54403c', 1, awake(4.2)));
        at(c, -31, 4, 0.88, 0, () => owl(c, t, '#8a7480', '#594a5a', 3, awake(2.1)));
        at(c, 2, 1.5, 0.64, 0, () => owl(c, t, '#a07c58', '#6f5342', 5, awake(0)));
      });
      for (const [x, y0, speed, phase] of SPORES.slice(0, 9)) { // drifting leaves
        const fall = mod(y0 + t * 0.011 * (0.6 + speed), 1.1);
        at(c, x * w + sin(t * 0.3 + phase * 8) * u * 7, fall * h, u, t * 0.3 + phase * 9, () => fade(c, 0.6, () => oval(c, 0, 0, 1.7, 0.8, '#94603f')));
      }
    },
  },

  balloons: {
    back(c, w, h, u) {
      sky(c, w, h, '#15172c', '#322743', '#5d4048');
      hills(c, w, h, h * 0.74, u * 7, 9, 1, '#443349');
      hills(c, w, h, h * 0.82, u * 6, 7, 4, '#352a3f');
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 60, 0.55);
      const drift = (x, y, scale, phase, one, two, passenger) => at(c, x * w + sin(t * 0.07 + phase) * u * 7, y * h + sin(t * 0.13 + phase * 2) * u * 4,
        u * scale, sin(t * 0.2 + phase) * 0.03, () => balloon(c, t, one, two, phase, passenger));
      const upright = h > w;
      drift(upright ? 0.78 : 0.84, upright ? 0.3 : 0.47, upright ? 0.5 : 0.52, 4, '#5b6d72', '#8a7a6a', elephant);
      for (let i = 0; i < 4; i++) cloud(c, mod(i * 0.45 * w - t * u * 0.5, w * 1.8) - w * 0.4, h * (0.42 + i % 2 * 0.2), u * 0.7, 'rgba(110,80,100,.35)');
      drift(upright ? 0.2 : 0.17, upright ? 0.38 : 0.65, 0.6, 2, '#6a5678', '#a07c62', bunny);
      drift(upright ? 0.6 : 0.5, upright ? 0.76 : 0.74, upright ? 1.08 : 0.8, 0, '#8c4b46', '#b98a55', bear);
      for (let i = 0; i < 7; i++) cloud(c, mod(i / 7 * w * 1.5 - t * u * 1.1, w * 1.5) - w * 0.25, h * 0.93 + sin(i * 2.3) * u * 3, u * (0.95 + sin(i * 5) * 0.2), '#4d3a50');
      for (let i = 0; i < 7; i++) cloud(c, mod(i / 7 * w * 1.5 + w * 0.1 - t * u * 1.7, w * 1.5) - w * 0.25, h + sin(i * 1.7) * u * 2, u * 1.25, '#3a2c42');
    },
  },

  pond: {
    back(c, w, h, u) {
      const shore = h * 0.42;
      sky(c, w, shore + u, '#131a2a', '#25293c', '#41373f');
      glow(c, w * 0.66, h * 0.22, u * 32, '215,170,110', 0.32);
      hills(c, w, shore + u, h * 0.37, u * 2, 9, 2, '#242c33');
      for (let i = 0; i < 12; i++) oval(c, (i + TRUNKS[i][0]) / 11.5 * w, shore - u, u * (6 + TRUNKS[i][1] * 6), u * (4 + TRUNKS[i][2] * 6), '#1b2429');
      c.fillStyle = gradient(c, 0, shore, 0, h, '#37353f', '#1d2836', '#101824');
      c.fillRect(0, shore, w, h);
    },
    draw(c, w, h, u, t) {
      const shore = h * 0.42, upright = h > w, size = u * (upright ? 1 : 0.8);
      starrySky(c, w, h, u, t, 45, 0.28);
      moon(c, w * 0.66, h * 0.22, u * 8);
      for (let i = 0; i < 15; i++) { // moonlight on the water
        const half = u * (3 + i * 0.55) * (0.65 + 0.35 * sin(t * 0.45 + i * 1.9)), x = w * 0.66 + sin(t * 0.25 + i * 1.3) * u * 1.4;
        fade(c, 0.4 - i * 0.02, () => line(c, '#c69a66', u * (0.4 + i * 0.03), () => {
          c.moveTo(x - half, shore + u * 2.5 + i * i * u * 0.22 + i * u * 1.4);
          c.lineTo(x + half, shore + u * 2.5 + i * i * u * 0.22 + i * u * 1.4);
        }));
      }
      for (const [x, y, scale, phase] of [[0.2, 0.5, 0.55, 0], [0.87, 0.58, 0.72, 2], [0.42, 0.47, 0.42, 4]]) {
        at(c, x * w + sin(t * 0.08 + phase) * u * 3, y * h + sin(t * 0.4 + phase) * u * 0.4, size * scale, 0, () => lantern(c, t, phase));
      }
      const pad = (x, y, r, flower, color, extra) => at(c, x * w + sin(t * 0.1 + x * 9) * u, y * h + sin(t * 0.35 + x * 7) * u * 0.3, size, 0, () => {
        oval(c, 0, 1.4, r * 1.05, r * 0.36, 'rgba(10,15,25,.4)');
        lilyPad(c, r, color, flower);
        extra?.();
      });
      pad(0.13, 0.62, 9, true, '#3b5446');
      const span = w + u * 110, lead = mod(t * u * 0.9 + w * 0.62 + u * 55, span) - u * 55;
      const swim = (behind, scale, phase, body, shade, small) => {
        const x = lead - behind * size, y = h * 0.7 + sin(t * 0.6 + phase) * u * 0.4;
        for (let i = 1; i <= 3; i++) fade(c, 0.2 - i * 0.045, () => line(c, '#a9a5a4', u * 0.35, () =>
          c.ellipse(x - size * scale * i * 3, y + size * scale * 5, size * scale * (13 + i * 7), size * scale * (2 + i * 1.3), 0, 0.15, Math.PI - 0.15)));
        at(c, x, y, size * scale, sin(t * 0.6 + phase) * 0.025, () => duck(c, body, shade, small));
      };
      swim(82, 0.44, 3, '#b0935e', '#84683f', true);
      swim(59, 0.44, 1.6, '#a88a58', '#7c613c', true);
      swim(36, 0.44, 0.7, '#b0935e', '#84683f', true);
      swim(0, 1.15, 0, '#8f7a6a', '#5f4e4a', false);
      pad(0.8, 0.8, 13, false, '#40594a', () => at(c, -1, 0, 1, 0, () => frog(c, t)));
      pad(0.3, 0.83, 12, true, '#34503f');
      pad(0.55, 0.9, 9, false, '#3b5446');
      for (let i = 0; i < 16; i++) { // reeds on both sides
        const [x, tall, lean, phase] = GRASS[i + 40], left = (i % 2 ? 1 - x * 0.16 : x * 0.16) * w, top = u * (24 + tall * 26);
        const sway = sin(t * 0.35 + phase * 6) * u * 2 + (lean - 0.5) * u * 7;
        line(c, i % 3 ? '#17231f' : '#1e2d26', u * 0.9, () => {
          c.moveTo(left, h + u);
          c.quadraticCurveTo(left, h - top * 0.6, left + sway, h - top);
        });
        if (i % 3 === 0) at(c, left + sway, h - top, u, sway / u * 0.03, () => oval(c, 0, 1, 1.5, 5, '#5b4034'));
      }
    },
  },
});

function carriage(c, t, color, shade, phase, passenger) {
  at(c, 0, sin(t * 0.9 + phase) * 0.18, 1, 0, () => {
    fill(c, gradient(c, 0, -13, 0, -1, color, shade), () => box(c, -14, -13, 28, 12, 2));
    fill(c, '#3a2c3a', () => box(c, -15, -15.4, 30, 3.2, 1.6));
    line(c, 'rgba(226,180,120,.45)', 0.5, () => {
      c.moveTo(-13.4, -4);
      c.lineTo(13.4, -4);
    });
    for (const x of [-9, 0, 9]) {
      glow(c, x, -8.4, 7.5, '236,180,100', 0.34 + 0.06 * sin(t * 0.4 + x + phase));
      fill(c, '#dfae68', () => box(c, x - 3, -11.4, 6, 5.8, 1.2));
    }
    c.save(); // somebody sleeps behind the middle window
    c.beginPath();
    box(c, -3, -11.4, 6, 5.8, 1.2);
    c.clip();
    at(c, 0, -6.6 + sin(t * 0.7 + phase) * 0.12, 0.33, 0.12, () => passenger(c));
    c.restore();
    for (const x of [-9, 9]) wheel(c, x, 0, 2.5, t * 2);
  });
}
function locomotive(c, t) {
  glow(c, 21, -8, 30, '240,195,120', 0.4);
  fill(c, gradient(c, 18, 0, 78, 0, 'rgba(236,195,125,.26)', 'rgba(236,195,125,0)'), () => {
    c.moveTo(19, -9);
    c.lineTo(78, -16);
    c.lineTo(78, 3);
    c.lineTo(19, -7);
  });
  fill(c, gradient(c, 0, -13, 0, -2, '#6d5264', '#40313f'), () => box(c, -6, -12, 24, 10, 4));
  fill(c, '#553f50', () => box(c, -15, -18, 12, 16, 1.6));
  fill(c, '#3a2c3a', () => box(c, -16.6, -20, 15, 3, 1.5));
  glow(c, -9, -12.6, 9, '236,180,100', 0.4);
  fill(c, '#dfae68', () => box(c, -12, -15.4, 6, 5.6, 1.2));
  fill(c, '#40313f', () => {
    c.moveTo(9, -11);
    c.lineTo(8, -18);
    c.lineTo(15, -18);
    c.lineTo(14, -11);
  });
  oval(c, 2, -12, 3, 2.4, '#8a6a52');
  for (const x of [-1, 6]) line(c, '#94704f', 0.7, () => {
    c.moveTo(x, -11.6);
    c.lineTo(x, -2.4);
  });
  oval(c, 18.6, -8, 1.8, 2.2, '#f0cf92');
  fill(c, '#2f2430', () => {
    c.moveTo(16, -3);
    c.lineTo(23, 2);
    c.lineTo(14, 2);
  });
  wheel(c, -9.6, -0.8, 3.4, t * 1.6);
  for (const x of [2, 10]) wheel(c, x, 0, 2.6, t * 2);
}

function polarBear(c, t, cub) {
  const breath = sin(t * 0.7) * 0.5;
  oval(c, 2, 17, 44, 4, 'rgba(20,28,48,.35)');
  fill(c, gradient(c, 0, -17, 0, 17, '#aaa09f', '#716c7b'), () => { // back and haunch
    c.moveTo(-36, 16);
    c.bezierCurveTo(-45, 2, -33, -15 - breath, -14, -15 - breath);
    c.bezierCurveTo(4, -17 - breath, 18, -11, 24, 2);
    c.quadraticCurveTo(29, 12, 22, 16);
  });
  line(c, 'rgba(70,66,84,.5)', 0.9, () => {
    c.moveTo(-15, 15);
    c.bezierCurveTo(-13, 4, -22, -2, -31, 2);
  });
  oval(c, -37, 9, 3.2, 2.6, '#8f8791');
  oval(c, 16, 14, 17, 4, '#8b838d'); // front leg
  oval(c, 32, 14.4, 5.4, 3.4, '#a0969a');
  if (cub) at(c, -3, 8.5 + breath * 0.2, 0.5, 0, () => {
    fill(c, gradient(c, 0, -14, 0, 14, '#c0b4ac', '#8c838c'), () => {
      c.moveTo(-24, 14);
      c.bezierCurveTo(-30, -4, -12, -15, 2, -12);
      c.bezierCurveTo(16, -10, 18, 6, 15, 14);
    });
    polarHead(c, 17, 5);
  });
  polarHead(c, 27, 4 - breath * 0.3);
}
function polarHead(c, x, y) {
  at(c, x, y, 1, 0.1, () => {
    for (const dx of [-6.5, 3]) {
      oval(c, dx, -8.4, 3, 3, '#a79c9d');
      oval(c, dx, -8, 1.6, 1.7, '#77697a');
    }
    oval(c, 0, 0, 11.5, 9.6, '#b3a8a5');
    oval(c, 9, 3, 6.6, 4.9, '#c0b4ac');
    oval(c, 14.6, 1.2, 1.9, 1.5, '#262230');
    sleepingEye(c, 4.4, -2, 1.9, '#262230', 1);
    line(c, '#6b606b', 0.7, () => {
      c.moveTo(14, 4.6);
      c.quadraticCurveTo(11.6, 6.8, 8.6, 5.8);
    });
  });
}

function longneck(c, t) { // sleeps with its neck around the body
  const breath = 1 + sin(t * 0.6) * 0.014;
  oval(c, 0, 18, 50, 4, 'rgba(12,14,24,.4)');
  fill(c, '#4c5f62', () => { // tail
    c.moveTo(-24, 0);
    c.bezierCurveTo(-48, 6, -56, 18, -74, 14);
    c.bezierCurveTo(-58, 23, -36, 20, -16, 18);
  });
  c.save();
  c.translate(0, 18);
  c.scale(1, breath);
  c.translate(0, -18);
  fill(c, gradient(c, 0, -20, 0, 18, '#78908a', '#4c5f62'), () => {
    c.moveTo(-33, 18);
    c.bezierCurveTo(-40, -8, -18, -21, 2, -20);
    c.bezierCurveTo(24, -19, 37, -4, 32, 18);
  });
  for (const [x, y, r] of [[-18, -8, 3], [-7, -13, 2.4], [4, -12, 3.2], [-12, -1, 2], [14, -9, 2.2]]) oval(c, x, y, r, r * 0.75, 'rgba(160,185,160,.28)');
  c.restore();
  line(c, '#6d857f', 9, () => { // neck
    c.moveTo(26, 4);
    c.bezierCurveTo(48, -8, 56, 14, 36, 13);
  });
  at(c, 27, 12.6 + sin(t * 0.6) * 0.3, 1, 0, () => {
    oval(c, 0, 0, 10.4, 6.6, '#7f978f');
    oval(c, -6, 1.4, 6.6, 4.8, '#8ba298');
    sleepingEye(c, -1, -1.6, 2.1, '#1f2b2c', 1.1);
    oval(c, -10.6, 0, 0.8, 0.6, '#3b4d4c');
    oval(c, -2.6, 3, 2.4, 1.2, 'rgba(205,130,105,.35)');
  });
}
function triceratops(c, t) {
  oval(c, 0, 13, 32, 3.4, 'rgba(12,14,24,.4)');
  fill(c, '#6b5266', () => {
    c.moveTo(-18, 2);
    c.quadraticCurveTo(-32, 6, -40, 12);
    c.quadraticCurveTo(-26, 15, -12, 13);
  });
  fill(c, gradient(c, 0, -14, 0, 13, '#94748a', '#644c60'), () => {
    const top = -13 - sin(t * 0.7 + 2) * 0.5;
    c.moveTo(-24, 13);
    c.bezierCurveTo(-29, -4, -14, top, 0, top);
    c.bezierCurveTo(14, top, 20, 0, 18, 13);
  });
  at(c, 17, 3, 1, 0.22, () => {
    oval(c, -3, -3, 11, 13.4, '#a27f8c', -0.25); // frill
    oval(c, -2, -2, 8, 10, '#866479', -0.25);
    for (let i = 0; i < 7; i++) {
      const angle = 1.9 + i * 0.52;
      oval(c, -3 + cos(angle) * 11, -3 + sin(angle) * 13, 1.9, 1.9, '#b58d72');
    }
    oval(c, 6, 3, 10.4, 7.4, '#94748a');
    fill(c, '#b99c78', () => {
      c.moveTo(12, 1);
      c.quadraticCurveTo(21, 3, 16, 9);
      c.quadraticCurveTo(12, 9, 11, 6);
    });
    for (const [x, y, size] of [[3, -3, 1], [8, -3, 0.9], [13, 0, 0.5]]) at(c, x, y, size, 0.55, () => fill(c, '#c9ad86', () => {
      c.moveTo(-1.9, 0);
      c.quadraticCurveTo(-0.8, -7, 1.4, -11);
      c.quadraticCurveTo(2.4, -5, 1.9, 0);
    }));
    sleepingEye(c, 5, 2, 1.8, '#2b1f2c', 1);
  });
}
function hatchling(c, t) { // asleep in half an eggshell
  oval(c, 0, 9, 13, 2.4, 'rgba(12,14,24,.4)');
  at(c, 0, sin(t * 0.8) * 0.3, 1, 0, () => {
    oval(c, 0, -2, 7, 7, '#9a9a68');
    oval(c, 5, 0, 4.8, 3.8, '#a9a873');
    sleepingEye(c, 2.4, -2.4, 1.6, '#2b2c1f', 0.9);
    for (const [x, y] of [[-5, -7], [-1.6, -9.4], [2, -8.8]]) oval(c, x, y, 1.5, 1.9, '#b98a5e');
  });
  fill(c, gradient(c, -9, 0, 9, 0, '#b3a28e', '#7a6a68'), () => {
    c.moveTo(-9.6, 0);
    for (const [x, y] of [[-6.4, 2.6], [-3.4, -0.4], [0, 2.8], [3.4, -0.2], [6.4, 2.6], [9.6, 0]]) c.lineTo(x, y);
    c.bezierCurveTo(10, 12, -10, 12, -9.6, 0);
  });
}
function flyer(c, t) {
  const beat = sin(t * 0.9) * 5;
  fill(c, '#4d4559', () => {
    c.moveTo(0, -1);
    c.quadraticCurveTo(-7, -6 - beat, -22, -4 - beat);
    c.quadraticCurveTo(-11, -1 - beat * 0.3, -4, 3);
    c.lineTo(3, 3);
    c.quadraticCurveTo(12, -1 - beat * 0.3, 20, -5 - beat);
    c.quadraticCurveTo(7, -6 - beat, 3, -1);
    c.lineTo(10, -2.4);
    c.lineTo(17, 0.4);
    c.lineTo(9, 1.4);
  });
  line(c, '#4d4559', 1.4, () => {
    c.moveTo(9, -1.6);
    c.lineTo(4, -5);
  });
}
function fern(c, size, t, phase, color) {
  for (let i = -3; i <= 3; i++) {
    const lean = i * 0.36 + sin(t * 0.3 + phase + i) * 0.03, x = sin(lean) * size, y = -cos(lean) * size * (1 - abs(i) * 0.08);
    fill(c, color, () => {
      c.moveTo(-1.4, 0);
      c.quadraticCurveTo(x * 0.3 - 2.4, y * 0.9, x * 1.25, y * 0.82);
      c.quadraticCurveTo(x * 0.45 + 2, y * 0.6, 1.4, 0);
    });
  }
}

function treehouse(c, t) {
  const light = 0.5 + 0.3 * sin(t * 0.6) + 0.12 * sin(t * 2.3) + 0.08 * sin(t * 3.7);
  glow(c, 0, -14, 62, '226,160,90', 0.2 + light * 0.1);
  for (const x of [-22, 22]) line(c, '#3a2b2c', 2.6, () => { // supports
    c.moveTo(x, 6);
    c.lineTo(x * 0.3, 25);
  });
  fill(c, gradient(c, 0, -28, 0, 5, '#7b5a42', '#553d35'), () => c.rect(-23, -28, 46, 33));
  line(c, 'rgba(48,32,32,.55)', 0.6, () => {
    for (const y of [-22, -16, -10, -4, 1]) {
      c.moveTo(-23, y);
      c.lineTo(23, y);
    }
  });
  fill(c, gradient(c, 0, -50, 0, -26, '#5d4650', '#443340'), () => { // roof
    c.moveTo(-30, -25);
    c.quadraticCurveTo(-12, -33, 1, -50);
    c.quadraticCurveTo(13, -33, 30, -25);
    c.quadraticCurveTo(0, -29.5, -30, -25);
  });
  fill(c, '#3a2b2c', () => box(c, -32, 4.4, 64, 3.4, 1.4)); // deck
  fill(c, '#d39a55', () => box(c, -14, -23, 22, 19, 2)); // window
  c.save();
  c.beginPath();
  box(c, -14, -23, 22, 19, 2);
  c.clip();
  glow(c, 2, -12, 20, '255,220,150', 0.3 + light * 0.4);
  line(c, '#6b4a35', 0.6, () => {
    c.moveTo(2, -23);
    c.lineTo(2, -17);
  });
  fill(c, '#7d5438', () => box(c, -0.8, -17.4, 5.6, 7.6, 1.2)); // lantern
  oval(c, 2, -13 - light * 0.4, 1.3, 2 + light * 0.5, '#fbe2ab');
  at(c, -7, -7.4 + sin(t * 0.7) * 0.15, 0.62, 0.14, () => bear(c));
  fill(c, '#7a5468', () => c.ellipse(-6, -2, 10, 4.4, 0, 0, TAU)); // blanket
  c.restore();
  line(c, '#4a342f', 1.4, () => {
    box(c, -14, -23, 22, 19, 2);
    c.moveTo(-3, -23);
    c.lineTo(-3, -4);
  });
  line(c, '#8a6548', 1.6, () => {
    c.moveTo(-15.6, -3.6);
    c.lineTo(9.6, -3.6);
  });
  fill(c, '#4a342f', () => { // door
    c.moveTo(12, 4.6);
    c.lineTo(12, -13);
    c.quadraticCurveTo(16.4, -19, 20.6, -13);
    c.lineTo(20.6, 4.6);
  });
  oval(c, 18.8, -4, 0.8, 0.8, '#c49a62');
  line(c, '#7d6350', 0.8, () => { // rope ladder
    const sway = i => sin(t * 0.4 + i * 0.25) * i * 0.13;
    for (const x of [13.4, 19.4]) {
      c.moveTo(x, 7);
      for (let i = 1; i <= 9; i++) c.lineTo(x + sway(i), 7 + i * 5);
    }
    for (let i = 1; i < 9; i++) {
      c.moveTo(13.4 + sway(i), 7 + i * 5);
      c.lineTo(19.4 + sway(i), 7 + i * 5);
    }
  });
}

const SCUTES = [[0, -10, 6.4, 4.6], [-10.6, -7.4, 5, 3.9], [10.4, -7.2, 5, 3.9], [-17.6, -2.6, 3.4, 2.7], [17.2, -2.4, 3.4, 2.7], [-5.6, -2.6, 4.8, 2.7], [5.8, -2.6, 4.8, 2.7]];
function turtle(c, t, skin, dark, shell, rim) {
  const stroke = sin(t * 0.55);
  at(c, -17, 3, 1, 0.5 + stroke * 0.14, () => oval(c, -6, 1, 8.4, 3.2, dark)); // far and near hind flippers
  at(c, 13, 3, 1, 0.9 - stroke * 0.36, () => fill(c, dark, () => {
    c.moveTo(-4, 0);
    c.bezierCurveTo(-6, 11, -13, 18, -21, 20);
    c.bezierCurveTo(-11, 22, 3, 14, 4, 0);
  }));
  fill(c, skin, () => { // neck and head
    c.moveTo(17, -4);
    c.bezierCurveTo(24, -8, 27, -12, 34, -11.6);
    c.bezierCurveTo(43, -11, 44, -2, 36, -0.6);
    c.bezierCurveTo(29, 0.4, 25, 4, 17, 4);
  });
  for (const [x, y, r] of [[31, -8.6, 1.5], [34.6, -9, 1.2], [27, -4, 1.4], [30, -2.8, 1.1], [23, -1, 1.3]]) oval(c, x, y, r, r * 0.8, 'rgba(40,58,62,.3)');
  sleepingEye(c, 36.2, -6.4, 1.6, '#16211f', 0.9);
  line(c, dark, 0.7, () => {
    c.moveTo(41, -3.4);
    c.quadraticCurveTo(38.4, -1.8, 36, -2.8);
  });
  oval(c, 0, 3.6, 23, 5, '#9b8a68');
  fill(c, gradient(c, 0, -17, 0, 6, shell, rim), () => {
    c.moveTo(-26, 3);
    c.bezierCurveTo(-23, -12, -10, -17.4, 1, -17);
    c.bezierCurveTo(13, -16.6, 23, -10, 25, 2);
    c.quadraticCurveTo(0, 9, -26, 3);
  });
  for (const [x, y, rx, ry] of SCUTES) {
    oval(c, x, y, rx, ry, 'rgba(214,170,110,.22)');
    line(c, 'rgba(35,38,42,.45)', 0.6, () => c.ellipse(x, y, rx, ry, 0, 0, TAU));
  }
  at(c, 12, 4, 1, 0.25 + stroke * 0.42, () => { // near front flipper
    fill(c, skin, () => {
      c.moveTo(-5, 0);
      c.bezierCurveTo(-7, 12, -15, 22, -25, 26);
      c.bezierCurveTo(-13, 28, 5, 17, 6, 0);
    });
    for (const [x, y, r] of [[-3, 8, 1.7], [-7.6, 14.6, 1.6], [-13.4, 20, 1.4], [0.6, 5, 1.3]]) oval(c, x, y, r, r * 0.8, 'rgba(40,58,62,.3)');
  });
  at(c, -18, 4, 1, 0.2 - stroke * 0.18, () => oval(c, -6, 2, 8.6, 3.2, skin, -0.2));
}
const CORALS = [ // x, y, size, kind, color, light, phase
  [0.06, 0.95, 1.2, 0, '#7c4a5c', '190,105,125', 0], [0.2, 0.985, 0.8, 1, '#8a6245', '215,150,90', 2],
  [0.34, 0.97, 0.62, 2, '#5c5480', '140,125,190', 4], [0.62, 0.985, 0.75, 1, '#7c4a5c', '190,105,125', 1],
  [0.78, 0.96, 1.1, 2, '#8a6245', '215,150,90', 3], [0.94, 0.95, 1.3, 0, '#5c5480', '140,125,190', 5],
];
function coral(c, kind, color, light, t, phase) {
  glow(c, 0, -14, 30, light, 0.22 + 0.1 * sin(t * 0.35 + phase));
  if (kind === 0) { // branches
    const branch = (x, y, angle, length, width) => {
      const ex = x + sin(angle) * length, ey = y - cos(angle) * length;
      line(c, color, width, () => {
        c.moveTo(x, y);
        c.lineTo(ex, ey);
      });
      if (width < 1.8) oval(c, ex, ey, 1.5, 1.5, `rgba(${light},.75)`);
      else for (const turn of [-0.48, 0.42]) branch(ex, ey, angle + turn, length * 0.76, width * 0.68);
    };
    branch(0, 4, 0, 11, 4.4);
  } else if (kind === 1) { // tubes
    for (const [x, tall, r] of [[-8, 13, 3.4], [7, 16, 3.8], [0, 22, 4.2]]) {
      fill(c, color, () => {
        c.moveTo(x - r * 0.7, 6);
        c.lineTo(x - r, -tall);
        c.lineTo(x + r, -tall);
        c.lineTo(x + r * 0.7, 6);
      });
      oval(c, x, -tall, r, r * 0.42, `rgba(${light},.55)`);
      oval(c, x, -tall, r * 0.62, r * 0.24, '#241c2c');
    }
  } else { // fan
    for (let i = -4; i <= 4; i++) {
      const lean = i * 0.24 + sin(t * 0.3 + phase) * 0.04;
      line(c, color, 1.6, () => {
        c.moveTo(0, 5);
        c.quadraticCurveTo(sin(lean) * 9, -12, sin(lean) * 25, 3 - cos(lean) * 27);
      });
      oval(c, sin(lean) * 25, 3 - cos(lean) * 27, 1.4, 1.4, `rgba(${light},.6)`);
    }
  }
}

function paperLantern(c, t, phase, color, shade) {
  const light = 0.5 + 0.25 * sin(t * 0.5 + phase) + 0.1 * sin(t * 1.9 + phase * 3);
  glow(c, 0, -9, 30, '236,165,90', 0.3 + light * 0.22);
  fill(c, gradient(c, 0, -21, 0, 1, shade, color, '#e8b56c'), () => {
    c.moveTo(-6.4, 0);
    c.bezierCurveTo(-8, -7, -11, -11, -9.4, -17);
    c.bezierCurveTo(-8, -22.4, 8, -22.4, 9.4, -17);
    c.bezierCurveTo(11, -11, 8, -7, 6.4, 0);
  });
  line(c, 'rgba(90,45,35,.35)', 0.5, () => {
    for (const x of [-1, 1]) {
      c.moveTo(x * 2.4, 0);
      c.bezierCurveTo(x * 3.4, -8, x * 4.2, -14, x * 2.6, -20.6);
    }
  });
  oval(c, 0, 0, 6.4, 1.5, '#7a4a35');
  oval(c, 0, -1.4, 1.8, 2 + light * 0.6, '#f8dfa6');
}
const LANTERNS = Array.from({ length: 13 }, (_, i) => { // far ones first
  const [x, y, , phase] = GRASS[i + 60], near = i / 12;
  return [(i * 0.618 + x * 0.12) % 1, y, 0.24 + near * near * 0.72, phase * TAU, ...[['#c9824a', '#8a4a40'], ['#bd6f4c', '#7a4048'], ['#cf9650', '#94593f']][i % 3]];
});

Object.assign(scenes, {
  nighttrain: {
    back(c, w, h, u) {
      sky(c, w, h, '#12172a', '#262641', '#46384b', '#2a2639');
      glow(c, w * 0.76, h * 0.17, u * 30, '205,165,115', 0.28);
      hills(c, w, h, h * 0.46, u * 7, 6, 2, '#2f3049');
      hills(c, w, h, h * 0.55, u * 4, 8, 5, '#282a40');
      const rail = h * 0.6, span = u * 25, first = (w - Math.ceil(w / span) * span) / 2;
      const village = (x, y, size) => at(c, x * w, y * h, u * size, 0, () => {
        fill(c, '#1f2033', () => {
          c.rect(-5, -6, 10, 8);
          c.moveTo(-6.4, -5.6);
          c.lineTo(0, -12);
          c.lineTo(6.4, -5.6);
        });
        glow(c, 0, -2.6, 9, '226,165,95', 0.3);
        fill(c, '#cf9c5c', () => c.rect(-1.7, -4.4, 3.4, 3.4));
      });
      for (const [x, y, size] of [[0.1, 0.545, 0.7], [0.19, 0.56, 0.9], [0.3, 0.57, 0.6], [0.6, 0.55, 0.7], [0.7, 0.545, 0.55]]) village(x, y, size);
      fill(c, gradient(c, 0, rail, 0, h * 0.95, '#574654', '#2b2536'), () => { // viaduct
        c.rect(0, rail, w, h);
        for (let x = first; x < w; x += span) { // the arches stay open
          c.moveTo(x + span - u * 3, h);
          c.lineTo(x + span - u * 3, rail + u * 15);
          c.arc(x + span / 2, rail + u * 15, span / 2 - u * 3, 0, Math.PI, true);
          c.lineTo(x + u * 3, h);
          c.closePath();
        }
      });
      line(c, '#6d5964', u * 1.2, () => {
        c.moveTo(0, rail);
        c.lineTo(w, rail);
      });
      line(c, 'rgba(30,24,38,.45)', u * 0.35, () => {
        c.moveTo(0, rail + u * 2.6);
        c.lineTo(w, rail + u * 2.6);
      });
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 70, 0.4);
      moon(c, w * 0.76, h * 0.17, u * 6.5);
      for (let i = 0; i < 3; i++) cloud(c, mod(i * 0.55 * w - t * u * 0.3, w * 1.6) - w * 0.3, h * (0.2 + i * 0.08), u * 0.5, 'rgba(92,76,108,.35)');
      const upright = h > w, size = u * (upright ? 0.8 : 0.74), rail = h * 0.6 - u * 0.6 - size * 2.6;
      const cars = [['#8c5550', '#5c3a42', bunny], ['#64708a', '#434a63', bear], ['#8a7250', '#5c4b40', elephant], ['#6d5c80', '#483d5a', bunny]];
      const length = 28 + cars.length * 30.5, front = mod(t * u * 2.6 + w * 0.14, w + size * length * 1.1) + size * 10;
      for (let i = 0; i < 11; i++) { // steam stays behind
        const age = mod(t * 0.22 + i / 11, 1), x = front + size * 11.5 - age * u * 34, puff = 2 + age * 7;
        fade(c, (1 - age) * min(1, age * 8) * 0.4, () => oval(c, x, rail - size * 19 - age * u * 11 - sin(age * 6 + i) * u, size * puff * 1.25, size * puff, '#8d8291'));
      }
      cars.forEach(([color, shade, passenger], i) => at(c, front - size * (31.5 + i * 30.5), rail, size, 0, () => {
        line(c, '#2f2430', 1.4, () => {
          c.moveTo(13, -2.4);
          c.lineTo(18, -2.4);
        });
        carriage(c, t, color, shade, i * 2, passenger);
      }));
      at(c, front, rail, size, 0, () => locomotive(c, t));
      line(c, '#7a6570', u * 0.5, () => { // parapet hides the wheels a little
        c.moveTo(0, h * 0.6 - u * 0.5);
        c.lineTo(w, h * 0.6 - u * 0.5);
      });
      for (let i = 0; i < 6; i++) cloud(c, mod(i / 6 * w * 1.5 + t * u * 0.35, w * 1.5) - w * 0.25, h * 0.9 + sin(i * 2.7) * u * 4, u * 1.05, 'rgba(84,72,102,.3)');
      hills(c, w, h, h * 0.93, u * 2.6, 6, 1, '#191a29');
      for (let i = 0; i < 7; i++) pine(c, (i + TRUNKS[i][0] * 0.8) / 6.8 * w, h * 0.955 + sin(i * 2) * u, u * (upright ? 0.62 : 0.42) * (1 + TRUNKS[i][2] * 0.6), '#141824');
    },
  },

  polarbears: {
    back(c, w, h, u) {
      sky(c, w, h, '#0c1424', '#14243a', '#2b3650');
      hills(c, w, h, h * 0.64, u * 5, 7, 3, '#28344d');
      for (const [x, y, size] of [[0.12, 0.665, 15], [0.86, 0.66, 20], [0.66, 0.655, 9]]) { // icebergs
        fill(c, gradient(c, 0, y * h - u * size, 0, y * h, '#5a6b85', '#33415c'), () => {
          c.moveTo(x * w - u * size, y * h);
          c.lineTo(x * w - u * size * 0.55, y * h - u * size * 0.62);
          c.lineTo(x * w - u * size * 0.1, y * h - u * size * 0.82);
          c.lineTo(x * w + u * size * 0.3, y * h - u * size * 0.5);
          c.lineTo(x * w + u * size, y * h);
        });
        fill(c, 'rgba(24,34,54,.28)', () => {
          c.moveTo(x * w - u * size * 0.1, y * h - u * size * 0.82);
          c.lineTo(x * w + u * size * 0.3, y * h - u * size * 0.5);
          c.lineTo(x * w + u * size, y * h);
          c.lineTo(x * w + u * size * 0.05, y * h);
        });
      }
      c.fillStyle = gradient(c, 0, h * 0.66, 0, h * 0.8, '#22334b', '#16233a');
      c.fillRect(0, h * 0.66, w, h);
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 90, 0.6);
      soft(c, w, h * 0.68, g => { // curtains of light
        g.globalCompositeOperation = 'lighter';
        for (const [y, height, color, phase, speed] of [[62, 50, '70,150,120', 0, 0.05], [50, 40, '95,95,165', 2.2, -0.04], [70, 30, '130,85,130', 4.1, 0.03]]) {
          for (let i = 0; i < 34; i++) {
            const x = i / 33, foot = y + 9 * sin(x * 5.2 + t * speed + phase) + 4 * sin(x * 12 - t * speed * 1.7 + phase);
            const tall = height * (0.7 + 0.3 * sin(x * 8 + t * 0.09 + phase));
            const bright = 0.2 + 0.13 * sin(x * 7 - t * 0.12 + phase) + 0.05 * sin(x * 31 + t * 0.2);
            fade(g, bright, () => {
              g.fillStyle = gradient(g, 0, foot - tall, 0, foot + 5, `rgba(${color},0)`, `rgba(${color},.45)`, `rgba(${color},.95)`, `rgba(${color},0)`);
              g.fillRect(x * 100 - 2.6, foot - tall, 5.2, tall + 5);
            });
          }
        }
        g.globalCompositeOperation = 'source-over';
      });
      for (let i = 0; i < 14; i++) { // the light on the water
        const [x, y, size, phase] = GRASS[i + 20], half = u * (3 + size * 8) * (0.7 + 0.3 * sin(t * 0.4 + phase * 9));
        fade(c, 0.12 + 0.1 * sin(t * 0.3 + phase * 7), () => line(c, i % 3 ? '#5f9c8c' : '#7a78aa', u * 0.5, () => {
          c.moveTo(x * w - half, h * (0.675 + y * 0.09));
          c.lineTo(x * w + half, h * (0.675 + y * 0.09));
        }));
      }
      const scale = u * (h > w ? 0.96 : 0.76), y = h * (h > w ? 0.8 : 0.81);
      hills(c, w, h, y - u * 3, u * 1.6, 5, 2, '#4c5a78');
      glow(c, w / 2, y, scale * 60, '120,150,160', 0.2);
      at(c, w * 0.48, y + scale * 2, scale, 0, () => polarBear(c, t, true));
      hills(c, w, h, y + scale * 19, u * 1.6, 7, 4, '#5a6583');
      hills(c, w, h, h * 0.94, u * 1.8, 5, 0, '#49536f');
      snowfall(c, w, h, u, t, FLIES, 0.012, 0.42);
    },
  },

  dinos: {
    back(c, w, h, u) {
      sky(c, w, h, '#141a28', '#2b2b3f', '#503d46');
      const upright = h > w;
      glow(c, w * 0.27, h * 0.2, u * 34, '215,170,110', 0.3);
      const vx = w * 0.74, base = h * 0.62, size = u * (upright ? 34 : 44); // sleeping volcano
      fill(c, gradient(c, 0, base - size * 0.8, 0, base, '#483a4e', '#322d42'), () => {
        c.moveTo(vx - size * 1.25, base);
        c.quadraticCurveTo(vx - size * 0.4, base - size * 0.3, vx - size * 0.17, base - size * 0.82);
        c.quadraticCurveTo(vx, base - size * 0.76, vx + size * 0.17, base - size * 0.82);
        c.quadraticCurveTo(vx + size * 0.45, base - size * 0.3, vx + size * 1.25, base);
      });
      hills(c, w, h, h * 0.6, u * 4, 7, 2, '#2d2f40');
      for (const [x, y, tall] of [[0.05, 0.64, 30], [0.17, 0.62, 21], [0.93, 0.635, 27], [0.55, 0.61, 15]]) at(c, x * w, y * h, u * tall / 30, 0, () => { // palm ferns
        line(c, '#23252f', 2.4, () => {
          c.moveTo(0, 2);
          c.quadraticCurveTo(3, -14, 1, -28);
        });
        for (let i = 0; i < 7; i++) line(c, '#262d33', 2.2, () => {
          const lean = (i - 3) * 0.52;
          c.moveTo(1, -28);
          c.quadraticCurveTo(1 + sin(lean) * 9, -38, 1 + sin(lean) * 17, -28 - cos(lean) * 7 + abs(i - 3) * 2);
        });
      });
      hills(c, w, h, h * 0.67, u * 2.4, 6, 4, '#2a3338');
      hills(c, w, h, h * 0.78, u * 2, 5, 1, '#232c30');
    },
    draw(c, w, h, u, t) {
      const upright = h > w, size = u * (upright ? 0.86 : 0.74);
      starrySky(c, w, h, u, t, 65, 0.42);
      moon(c, w * 0.27, h * 0.2, u * 8.5);
      const vx = w * 0.74, top = h * 0.62 - u * (upright ? 34 : 44) * 0.8;
      glow(c, vx, top, u * 11, '205,105,75', 0.3 + 0.1 * sin(t * 0.3));
      for (let i = 0; i < 6; i++) {
        const age = mod(t * 0.03 + i / 6, 1), r = u * (2 + age * 6);
        fade(c, sin(age * Math.PI) * 0.22, () => oval(c, vx + sin(age * 4 + i) * u * 2.4 + age * u * 9, top - age * u * 24, r * 1.2, r, '#7c6877'));
      }
      at(c, mod(t * u * 1.5 + w * 0.25, w * 1.7) - w * 0.2, h * 0.31 + sin(t * 0.16) * u * 4, u * 0.6, sin(t * 0.2) * 0.06, () => flyer(c, t));
      at(c, mod(t * u * 1.1 + w * 1.3, w * 2.1) - w * 0.2, h * 0.38 + sin(t * 0.13 + 2) * u * 3, u * 0.36, 0, () => flyer(c, t + 2));
      const place = (x, y, scale, draw) => at(c, x * w, y * h, size * scale, 0, draw);
      glow(c, w * 0.5, h * 0.76, size * 70, '205,160,110', 0.13);
      place(upright ? 0.5 : 0.34, upright ? 0.685 : 0.67, upright ? 0.92 : 1.05, () => longneck(c, t));
      place(upright ? 0.36 : 0.75, upright ? 0.835 : 0.77, 1, () => triceratops(c, t));
      place(upright ? 0.8 : 0.55, upright ? 0.86 : 0.885, 0.95, () => hatchling(c, t));
      hills(c, w, h, h * 0.94, u * 1.6, 7, 3, '#151b1f');
      for (let i = 0; i < 6; i++) at(c, (i < 3 ? i * 0.08 : 0.84 + (i - 3) * 0.08) * w, h * 0.965 + sin(i * 2) * u, u, 0, () => fern(c, 12 + TRUNKS[i][2] * 9, t, i * 2, i % 2 ? '#1c2a29' : '#192322'));
      for (const [x, y, pace, phase] of FLIES.slice(0, 9)) glow(c, (x + sin(t * 0.09 + phase * 9) * 0.05) * w, h * (0.62 + y * 0.3) + sin(t * 0.2 + phase * 7) * u * 3, u * 2.2, '214,190,110', 0.4 * max(0, sin(t * (0.25 + pace * 0.15) + phase * TAU)));
    },
  },

  treehouse: {
    back(c, w, h, u) {
      sky(c, w, h, '#121a22', '#1c272d', '#26302f');
      TRUNKS.forEach(([x, , size], i) => { // trees in the mist
        const left = (i + x * 0.7) / 15.5 * w, width = u * (1.4 + size * 2);
        fade(c, 0.6, () => {
          fill(c, i % 2 ? '#1b2629' : '#202c2f', () => c.rect(left - width / 2, h * 0.1, width, h));
          for (let k = 0; k < 4; k++) oval(c, left + sin(i * 3 + k * 2) * u * 5, h * (0.05 + k * 0.075), u * (9 + size * 6), u * 7, i % 2 ? '#1a2527' : '#1f2b2d');
        });
      });
      hills(c, w, h, h * 0.87, u * 2, 6, 1, '#161e1e');
      const x = w / 2, y = h * 0.56;
      fill(c, gradient(c, x - u * 13, 0, x + u * 13, 0, '#2a2324', '#43352f', '#241e21'), () => { // the big tree
        c.moveTo(x - u * 24, h * 0.93);
        c.bezierCurveTo(x - u * 9, h * 0.86, x - u * 9, y + u * 24, x - u * 9, y);
        c.lineTo(x - u * 13, y - u * 44);
        c.lineTo(x + u * 13, y - u * 44);
        c.lineTo(x + u * 9, y);
        c.bezierCurveTo(x + u * 9, y + u * 24, x + u * 10, h * 0.86, x + u * 25, h * 0.93);
      });
      line(c, 'rgba(20,15,17,.4)', u * 0.6, () => {
        for (const dx of [-4, 0, 4.4]) {
          c.moveTo(x + dx * u, y + u * 14);
          c.bezierCurveTo(x + dx * u * 1.4, y + u * 24, x + dx * u, h * 0.8, x + dx * u * 1.9, h * 0.9);
        }
      });
      for (const side of [-1, 1]) line(c, '#33292a', u * 5, () => {
        c.moveTo(x + side * u * 5, y + u * 20);
        c.quadraticCurveTo(x + side * u * 22, y + u * 14, x + side * u * 47, y - u * (side > 0 ? 9 : 2));
      });
    },
    draw(c, w, h, u, t) {
      const x = w / 2, y = h * 0.56;
      const rain = (from, to, speed, length, width, color) => line(c, color, width, () => {
        for (let i = from; i < to; i++) {
          const [px, py, pace, phase] = GRASS[i], fall = mod(py + phase + t * speed * (0.8 + pace * 0.4), 1.1) * h, left = mod(px * w * 1.1 - fall * 0.06, w * 1.1);
          c.moveTo(left, fall - length);
          c.lineTo(left - length * 0.06, fall);
        }
      });
      rain(0, 46, 0.2, u * 4, u * 0.18, 'rgba(140,165,175,.2)');
      at(c, x, y, u * 1.02, 0, () => treehouse(c, t));
      const leaves = (cx, cy, r, color, phase) => {
        const sway = sin(t * 0.3 + phase) * u * 0.8;
        fill(c, color, () => {
          for (let i = 0; i < 7; i++) {
            const angle = i * TAU / 7 + phase, px = cx + sway + cos(angle) * r * u * 0.8, py = cy + sin(angle) * r * u * 0.42;
            c.moveTo(px + r * u * 0.52, py);
            c.ellipse(px, py, r * u * 0.52, r * u * 0.42, 0, 0, TAU);
          }
          c.moveTo(cx + sway + r * u * 0.8, cy);
          c.ellipse(cx + sway, cy, r * u * 0.8, r * u * 0.5, 0, 0, TAU);
        });
      };
      leaves(x, y - u * 62, 34, '#1c2b28', 1);
      leaves(x - u * 34, y - u * 47, 22, '#213230', 2);
      leaves(x + u * 35, y - u * 49, 23, '#203130', 4);
      leaves(x + u * 5, y - u * 58, 20, '#273a34', 5);
      leaves(x - u * 47, y + u * 1, 13, '#223330', 3);
      leaves(x + u * 48, y - u * 7, 14, '#223330', 0);
      for (let i = 0; i < 7; i++) { // drops from the roof edge
        const age = mod(t * 0.16 + TRUNKS[i][0] * 5, 1), left = x + (i - 3) * u * 9.4, top = y - u * (27.6 - abs(i - 3) * 0.7);
        const fall = max(0, age - 0.62) / 0.38;
        fade(c, age < 0.62 ? age * 0.9 : 0.55 * (1 - fall), () => oval(c, left, top + fall * fall * u * 36, u * 0.42, u * (0.5 + fall * 0.5), '#b7c0b6'));
      }
      rain(46, 88, 0.3, u * 7, u * 0.26, 'rgba(160,182,188,.26)');
      hills(c, w, h, h * 0.92, u * 1.4, 7, 3, '#111818');
      for (let i = 0; i < 8; i++) { // rings in the puddles
        const age = mod(t * 0.3 + TRUNKS[i][1] * 6, 1);
        fade(c, (1 - age) * 0.3, () => line(c, '#9fb0b0', u * 0.24, () => c.ellipse((i + TRUNKS[i][0]) / 8 * w, h * (0.945 + TRUNKS[i][3] * 0.04), u * (0.6 + age * 4), u * (0.2 + age * 1.1), 0, 0, TAU)));
      }
    },
  },

  turtle: {
    back(c, w, h, u) {
      sky(c, w, h, '#1f4248', '#173340', '#122433', '#0c1622');
      for (const [x, y, size] of [[0.02, 0.98, 24], [0.27, 1.02, 30], [0.52, 1.04, 28], [0.8, 1, 32], [1, 0.97, 22]]) oval(c, x * w, y * h + u * 5, u * size, u * 14, '#101c26');
    },
    draw(c, w, h, u, t) {
      const upright = h > w;
      soft(c, w, h * 0.6, g => {
        for (let i = 0; i < 6; i++) {
          const x = 4 + i * 18 + sin(t * 0.08 + i * 2.4) * 5;
          fade(g, 0.1 + 0.05 * sin(t * 0.19 + i * 1.7), () => fill(g, gradient(g, 0, 0, 0, 100, 'rgba(165,195,170,.8)', 'rgba(165,195,170,0)'), () => {
            g.moveTo(x, 0);
            g.lineTo(x + 6, 0);
            g.lineTo(x + 16, 100);
            g.lineTo(x - 2, 100);
          }));
        }
      });
      const school = (count, x, y, spread, size, color, pace, phase) => { // small fish far away
        for (let i = 0; i < count; i++) {
          const [dx, dy, s, p] = FLIES[i], span = w + u * 60;
          const px = mod(x * w + (dx - 0.5) * u * spread - t * u * pace, span) - u * 30, py = y * h + (dy - 0.5) * u * spread * 0.42 + sin(t * 0.3 + p * 7 + phase) * u * 1.2;
          at(c, px, py, u * size * (0.7 + s * 0.5), sin(t * 0.3 + p * 6) * 0.08, () => fill(c, color, () => {
            c.moveTo(-5, 0);
            c.quadraticCurveTo(0, -3, 4, 0);
            c.lineTo(7, -2.2 + sin(t * 1.6 + p * 9) * 0.5);
            c.lineTo(7, 2.2 + sin(t * 1.6 + p * 9) * 0.5);
            c.lineTo(4, 0);
            c.quadraticCurveTo(0, 3, -5, 0);
          }));
        }
      };
      school(13, 0.75, upright ? 0.2 : 0.22, 42, 0.42, 'rgba(190,160,110,.5)', 0.9, 0);
      school(9, 0.2, upright ? 0.7 : 0.66, 34, 0.36, 'rgba(160,125,150,.45)', 0.6, 2);
      for (const [x, y, size, kind, color, light, phase] of CORALS) at(c, x * w, y * h, u * size * (upright ? 0.95 : 0.85), 0, () => coral(c, kind, color, light, t, phase));
      const scale = u * (upright ? 1.06 : 1.02), x = w * (upright ? 0.41 : 0.47) + sin(t * 0.07) * u * (upright ? 6 : 9), y = h * (upright ? 0.41 : 0.42) + sin(t * 0.2) * u * 3;
      glow(c, x, y, scale * 54, '130,175,160', 0.24);
      at(c, x, y, scale, -0.12 + sin(t * 0.2 + 1) * 0.05, () => turtle(c, t, '#7f9a80', '#4f6a60', '#8c6a48', '#54443c'));
      at(c, x + scale * (upright ? -13 : -40) + sin(t * 0.11 + 1) * u * 2, y + scale * (upright ? 38 : 26) + sin(t * 0.24 + 2) * u * 2, scale * 0.44, -0.16 + sin(t * 0.24) * 0.05,
        () => turtle(c, t * 1.3 + 1, '#93a886', '#5f7a68', '#a07c54', '#665044'));
      for (const [px, y0, size, phase] of SPORES.slice(0, 18)) {
        const height = mod(y0 - t * 0.013 * (0.5 + size), 1), r = u * (0.4 + size * 0.9);
        fade(c, sin(height * Math.PI) * 0.4, () => line(c, '#a9c8c0', u * 0.2, () => c.arc(px * w + sin(t * 0.3 + phase * 9) * u * 2, height * h, r, 0, TAU)));
      }
    },
  },

  lanterns: {
    back(c, w, h, u) {
      const shore = h * 0.66;
      sky(c, w, shore + u, '#101526', '#23223a', '#4a3543');
      hills(c, w, shore + u, h * 0.57, u * 7, 7, 1, '#2b2840');
      hills(c, w, shore + u, h * 0.62, u * 3.4, 9, 4, '#211f33');
      for (let i = 0; i < 11; i++) pine(c, (i + TRUNKS[i][0] * 0.7) / 10.6 * w, shore, u * (0.3 + TRUNKS[i][2] * 0.22), '#191a2a');
      c.fillStyle = gradient(c, 0, shore, 0, h, '#3d3040', '#1d2036', '#101424');
      c.fillRect(0, shore, w, h);
    },
    draw(c, w, h, u, t) {
      const shore = h * 0.66, upright = h > w;
      starrySky(c, w, h, u, t, 80, 0.5);
      const flying = LANTERNS.map(([x, y0, size, phase, color, shade]) => {
        const rise = mod(y0 + t * (0.0045 + size * 0.0055), 1);
        return { x: x * w + sin(t * 0.09 + phase) * u * 5, y: shore - u * 3 - rise * (shore + u * 26), rise, size, phase, color, shade };
      });
      for (const { x, y, rise, size, phase } of flying) { // mirrored in the lake
        const deep = shore + (shore - y) * 0.36 + u * 2, shown = min(1, rise * 8) * (1 - rise * 0.75) * (0.35 + size * 0.5);
        for (let i = 0; i < 5; i++) fade(c, shown * (0.42 - i * 0.07), () => line(c, '#d99a58', u * (0.4 + size * 0.7), () => {
          const half = u * size * (7 - i) * (0.7 + 0.3 * sin(t * 0.6 + i * 1.9 + phase)), left = x + sin(t * 0.4 + i + phase) * u * 0.8;
          c.moveTo(left - half, deep + i * u * size * 4);
          c.lineTo(left + half, deep + i * u * size * 4);
        }));
      }
      for (const { x, y, rise, size, phase, color, shade } of flying) {
        fade(c, min(1, rise * 12) * min(1, (1 - rise) * 8), () => at(c, x, y, u * size * (upright ? 1.05 : 0.95), sin(t * 0.25 + phase) * 0.07, () => paperLantern(c, t, phase, color, shade)));
      }
      at(c, w * (upright ? 0.62 : 0.66) + sin(t * 0.05) * u * 6, h * (upright ? 0.83 : 0.79) + sin(t * 0.4) * u * 0.5, u * (upright ? 1.05 : 0.9), sin(t * 0.4 + 1) * 0.025, () => { // two friends in a boat
        for (let i = 0; i < 4; i++) fade(c, 0.24 - i * 0.05, () => line(c, '#a58a86', 0.6, () => {
          c.moveTo(-19 + i * 2, 9 + i * 2.6);
          c.lineTo(19 - i * 2, 9 + i * 2.6);
        }));
        glow(c, 0, -8, 30, '232,170,95', 0.3);
        at(c, -8, -4 + sin(t * 0.6) * 0.2, 0.72, 0.16, () => bear(c));
        at(c, 6, -3.4 + sin(t * 0.6 + 1) * 0.2, 0.62, -0.14, () => bunny(c));
        fill(c, gradient(c, 0, 0, 0, 9, '#7d5b45', '#44333a'), () => {
          c.moveTo(-24, -1);
          c.quadraticCurveTo(0, 4, 24, -1);
          c.quadraticCurveTo(18, 9, 11, 9);
          c.lineTo(-11, 9);
          c.quadraticCurveTo(-18, 9, -24, -1);
        });
        line(c, '#a67f5c', 0.9, () => {
          c.moveTo(-24, -1);
          c.quadraticCurveTo(0, 4, 24, -1);
        });
        line(c, '#5d4538', 1, () => {
          c.moveTo(19, 0);
          c.lineTo(19, -15);
          c.lineTo(14.6, -15);
        });
        at(c, 14.6, -4, 0.42, 0, () => paperLantern(c, t, 3, '#c9824a', '#8a4a40'));
      });
    },
  },
});

const LEAVES = ['#9a5f38', '#8a4a35', '#a67a3c', '#7a5a34'];
function leaf(c, x, y, size, angle, color) {
  at(c, x, y, size, angle, () => {
    fill(c, color, () => {
      c.moveTo(-5, 0);
      c.quadraticCurveTo(-1, -4, 5, 0);
      c.quadraticCurveTo(-1, 4, -5, 0);
    });
    line(c, 'rgba(40,24,22,.45)', 0.5, () => {
      c.moveTo(-7, 0);
      c.lineTo(3.4, 0);
    });
  });
}

function kitten(c, t) { // curled up, the tail hangs over the sill
  const breath = 1 + sin(t * 0.65) * 0.02;
  const swing = sin(t * 0.35) * 2.4;
  line(c, '#8a6148', 4.6, () => {
    c.moveTo(-22, 10);
    c.bezierCurveTo(-31, 14, -29, 25, -28 + swing * 0.5, 30);
    c.quadraticCurveTo(-27 + swing, 36, -22 + swing, 36);
  });
  oval(c, -22.4 + swing, 36, 2.6, 2.4, '#b89a80');
  c.save();
  c.translate(0, 14);
  c.scale(1, breath);
  c.translate(0, -14);
  fill(c, gradient(c, 0, -13, 0, 14, '#a27659', '#73503f'), () => {
    c.moveTo(-26, 14);
    c.bezierCurveTo(-32, -4, -14, -15, 2, -13);
    c.bezierCurveTo(20, -11, 26, 2, 24, 14);
  });
  line(c, '#75503e', 2.2, () => {
    for (const x of [-15, -7, 1]) {
      c.moveTo(x, -10.6 - x * 0.04);
      c.quadraticCurveTo(x + 2.4, -6, x + 1, -2);
    }
  });
  c.restore();
  oval(c, 9, 12, 9, 3, '#b08a6c');
  at(c, 19, 4 + sin(t * 0.65) * 0.3, 1, 0.12, () => { // head on its paws
    for (const side of [-1, 1]) {
      fill(c, '#9a6f54', () => {
        c.moveTo(side * 10.4, -2);
        c.quadraticCurveTo(side * 11.4, -10, side * 9.4, -14);
        c.quadraticCurveTo(side * 4.6, -11, side * 2, -8);
      });
      fill(c, '#7f5148', () => {
        c.moveTo(side * 8.6, -5);
        c.lineTo(side * 8.8, -11);
        c.lineTo(side * 4.6, -8);
      });
    }
    oval(c, 0, 0, 11.4, 9.4, '#a67b5e');
    oval(c, 0, 4, 5.4, 3.8, '#c0a088');
    line(c, '#7a5441', 1.3, () => {
      for (const x of [-2.6, 0, 2.6]) {
        c.moveTo(x, -8.4 + abs(x) * 0.12);
        c.lineTo(x * 0.8, -5);
      }
    });
    for (const x of [-5, 5]) sleepingEye(c, x, -0.8, 2.1, '#2c1c1a', 1.1);
    fill(c, '#7a4640', () => {
      c.moveTo(-1.5, 2);
      c.lineTo(1.5, 2);
      c.lineTo(0, 3.6);
    });
    line(c, 'rgba(225,205,180,.4)', 0.4, () => {
      for (const side of [-1, 1]) for (const dy of [0, 2]) {
        c.moveTo(side * 5, 3.4 + dy * 0.6);
        c.lineTo(side * 14, 2.4 + dy * 1.6);
      }
    });
  });
}

function koala(c, t, phase, baby) { // asleep, its arms around the trunk at x = 13
  const breath = sin(t * 0.55 + phase) * 0.35;
  oval(c, 0, 9, 13 + breath, 15, gradient(c, 0, -6, 0, 24, '#827e88', '#575465'));
  oval(c, 4, 11, 7, 10, '#a09a9a');
  oval(c, 7, 22, 8.4, 4.6, '#6a6675', -0.3);
  if (baby) at(c, -11, 6 + breath * 0.5, 0.52, -0.22, () => koala(c, t, phase + 1, false));
  at(c, 1, -10 + breath * 0.6, 1, 0.16, () => {
    for (const side of [-1, 1]) {
      oval(c, side * 11.6, -5.6, 6.6, 6.4, '#77737f');
      oval(c, side * 11.8, -5, 4, 4, '#a89a9c');
    }
    oval(c, 0, 0, 11.6, 10.4, '#8d8992');
    oval(c, 0, 2.4, 2.8, 4, '#2c2733');
    oval(c, -0.8, 0.6, 0.9, 1.1, 'rgba(210,200,205,.35)');
    for (const x of [-5.8, 5.8]) sleepingEye(c, x, -0.6, 1.9, '#2c2733', 1);
  });
  oval(c, 12, 3, 9, 3.8, '#7b7783', 0.12); // arm
  line(c, '#4a4655', 0.8, () => {
    for (const dy of [-1.4, 0.4, 2.2]) {
      c.moveTo(18, 3.6 + dy);
      c.lineTo(20.8, 4.2 + dy);
    }
  });
}
function gumLeaves(c, x, y, size, t, phase, color) {
  at(c, x, y, size, sin(t * 0.3 + phase) * 0.06, () => {
    for (let i = 0; i < 7; i++) at(c, 0, 0, 1, 0.5 + i * 0.36 + sin(t * 0.4 + phase + i) * 0.04, () => fill(c, color, () => {
      c.moveTo(3, 0);
      c.quadraticCurveTo(12, -4.6, 25, 1);
      c.quadraticCurveTo(12, 3.4, 3, 0);
    }));
  });
}

function sailboat(c, t) {
  line(c, '#6b5044', 1.3, () => {
    c.moveTo(0, 2);
    c.lineTo(0, -50);
  });
  const belly = 3 + sin(t * 0.35) * 1.4;
  fill(c, gradient(c, 0, -48, 28, 0, '#c0a184', '#8a6d66'), () => { // main sail
    c.moveTo(1.4, -48);
    c.quadraticCurveTo(17 + belly, -26, 27, -5);
    c.quadraticCurveTo(13, -2 + belly * 0.4, 1.4, -5);
  });
  fill(c, gradient(c, -22, -40, 0, 0, '#a07a70', '#6f5560'), () => { // jib
    c.moveTo(-1.6, -43);
    c.quadraticCurveTo(-8 - belly * 0.4, -20, -22, -5);
    c.quadraticCurveTo(-11, -3, -1.6, -6);
  });
  star(c, 10.6, -17, 4.4, '#d8b67c');
  fill(c, '#a8644e', () => {
    const wave = sin(t * 0.9);
    c.moveTo(0, -50);
    c.quadraticCurveTo(5, -52 + wave, 10, -49 + wave);
    c.quadraticCurveTo(5, -47 + wave, 0, -46);
  });
  at(c, -11, -2.6 + sin(t * 0.6) * 0.2, 0.62, -0.1, () => bear(c));
  at(c, 12, -2.2 + sin(t * 0.6 + 1.4) * 0.2, 0.5, 0.12, () => bunny(c));
  fill(c, gradient(c, 0, 0, 0, 12, '#80584a', '#43303a'), () => {
    c.moveTo(-31, -2);
    c.quadraticCurveTo(0, 5, 31, -4);
    c.quadraticCurveTo(25, 11, 14, 12);
    c.lineTo(-17, 12);
    c.quadraticCurveTo(-26, 9, -31, -2);
  });
  line(c, '#b48a68', 1.1, () => {
    c.moveTo(-31, -2);
    c.quadraticCurveTo(0, 5, 31, -4);
  });
  glow(c, 28, -9, 17, '236,185,110', 0.5);
  line(c, '#5c4640', 0.8, () => {
    c.moveTo(28, -4);
    c.lineTo(28, -10);
  });
  oval(c, 28, -10, 1.6, 2.1, '#e0b474');
}

function penguin(c, t, phase, chick) {
  const lean = sin(t * 0.3 + phase) * 0.035, breath = sin(t * 0.6 + phase) * 0.3;
  oval(c, 0, 20.4, 13, 2.4, 'rgba(20,28,46,.35)');
  at(c, 0, 20, 1, lean, () => {
    c.translate(0, -20);
    for (const x of [-4.6, 4.6]) oval(c, x, 20, 4, 1.7, '#8c6440');
    const coat = chick ? ['#7c7a88', '#5a5868'] : ['#39405a', '#252b42'];
    oval(c, 0, 4, 12.4 + breath, 16.6, gradient(c, 0, -12, 0, 20, ...coat));
    oval(c, 0, 7, 8.6 + breath, 12.6, chick ? '#99959c' : '#b4a9a2');
    for (const side of [-1, 1]) oval(c, side * 11.6, 4.6, 2.7, 9.4, coat[1], side * -0.16);
    at(c, 0, -12, chick ? 1.1 : 1, 0, () => {
      oval(c, 0, 0, 8.6, 8.2, chick ? '#4c4a5a' : '#414a69');
      if (chick) for (const side of [-1, 1]) oval(c, side * 3.4, 0.4, 3.9, 4.6, '#aaa4a6');
      else for (const side of [-1, 1]) oval(c, side * 6, 3, 2.3, 3.7, '#b5854e', side * 0.3);
      for (const x of [-3.4, 3.4]) sleepingEye(c, x, -0.8, 1.6, chick ? '#2c2a38' : '#cfc2b4', 0.9);
      fill(c, '#8f6845', () => {
        c.moveTo(-1.7, 2);
        c.lineTo(1.7, 2);
        c.lineTo(0, 5.4);
      });
    });
  });
}

const MANE = ['#9a6a80', '#7d6d9a', '#5f8292', '#a6845c'];
function unicorn(c, t) { // lies on its cloud, the head resting on the front legs
  const breath = sin(t * 0.6) * 0.5;
  MANE.forEach((color, i) => line(c, color, 3, () => { // tail
    const sway = sin(t * 0.4 + i * 0.7) * 1.4;
    c.moveTo(-29, 4 + i);
    c.bezierCurveTo(-39 - i, -1 + i * 2, -40 - i * 2, 11 + sway, -47 + i * 3, 15 + i * 1.6 + sway);
  }));
  fill(c, gradient(c, 0, -14, 0, 18, '#b9aaae', '#81758a'), () => {
    c.moveTo(-30, 16);
    c.bezierCurveTo(-38, 0, -26, -12 - breath, -10, -11 - breath);
    c.bezierCurveTo(-2, -11, 3, -12, 8, -21);
    c.quadraticCurveTo(15, -27, 21, -19);
    c.bezierCurveTo(21, -7, 22, 4, 16, 16);
  });
  line(c, 'rgba(80,68,92,.5)', 0.9, () => {
    c.moveTo(-14, 15);
    c.bezierCurveTo(-11, 4, -20, -1, -28, 3);
  });
  oval(c, -12, 15, 13, 3.6, '#988b99');
  oval(c, 20, 15, 16, 3.6, '#a4969f');
  oval(c, 34.4, 15.2, 3.4, 3.2, '#77677f');
  at(c, 21, -15 + breath * 0.5, 1, 0.62, () => { // head
    fill(c, gradient(c, 6, -12, 16, -28, '#d2ac70', '#e4c890'), () => {
      c.moveTo(5.4, -7);
      c.lineTo(17, -25);
      c.lineTo(10.4, -5.4);
    });
    fill(c, '#a99aa3', () => { // ear
      c.moveTo(-3, -6);
      c.quadraticCurveTo(-4, -14, 0, -16);
      c.quadraticCurveTo(4, -11, 3, -6);
    });
    fill(c, '#bfb1b3', () => {
      c.moveTo(-9, 2);
      c.bezierCurveTo(-9, -11, 7, -11, 14, -4);
      c.bezierCurveTo(24, -1, 27, 3, 26, 6);
      c.bezierCurveTo(25, 11, 14, 9, 8, 9);
      c.bezierCurveTo(-1, 11, -9, 10, -9, 2);
    });
    oval(c, 22.6, 5, 3.8, 3.6, '#a88f98');
    oval(c, 24, 3.6, 0.8, 0.6, '#5a4557');
    sleepingEye(c, 8.6, -1.2, 2.5, '#33273a', 1.2);
    oval(c, 9, 5, 2.8, 1.5, 'rgba(190,110,120,.35)');
  });
  MANE.forEach((color, i) => line(c, color, 3.6, () => {
    const sway = sin(t * 0.4 + i * 0.8) * 1.2;
    c.moveTo(18 - i * 2.6, -25 + i * 1.4);
    c.bezierCurveTo(7 - i * 2, -21 + i * 2, 9 - i * 3, -8 + i * 2, 2 - i * 3 + sway, -2 + i * 3);
  }));
}

Object.assign(scenes, {
  hedgehogs: {
    back(c, w, h, u) {
      sky(c, w, h, '#151826', '#2a2636', '#48343a');
      starrySky(c, w, h, u, 0, 60, 0.6);
      glow(c, w * 0.72, h * 0.37, u * 32, '215,160,100', 0.34);
      moon(c, w * 0.72, h * 0.37, u * 7.5); // shines through the trees
      TRUNKS.forEach(([x, , size], i) => { // autumn trees in the dark
        const left = (i + x * 0.7) / 15.5 * w, width = u * (1.6 + size * 2.4);
        fill(c, i % 2 ? '#221f2b' : '#292430', () => c.rect(left - width / 2, h * 0.12, width, h * 0.7));
        for (let k = 0; k < 4; k++) oval(c, left + sin(i * 3 + k * 2) * u * 6, h * (0.03 + k * 0.06), u * (8 + size * 6), u * 6, i % 2 ? '#2f242a' : '#36292a');
      });
      hills(c, w, h, h * 0.7, u * 2.4, 6, 2, '#33272a');
      GRASS.forEach(([x, y, size, phase], i) => { // fallen leaves
        leaf(c, x * w, h * (0.72 + y * 0.28), u * (0.35 + size * 0.35 + y * 0.35), phase * TAU, ['#5a3a2e', '#4d302c', '#644a30', '#46362b'][i % 4]);
      });
    },
    draw(c, w, h, u, t) {
      const upright = h > w, scale = u * (upright ? 0.9 : 0.8), y = h * (upright ? 0.78 : 0.73);
      const falling = (from, to, size) => {
        for (const [x, y0, pace, phase] of SPORES.slice(from, to)) {
          const fall = mod(y0 + t * (0.008 + pace * 0.007), 1);
          fade(c, sin(fall * Math.PI) * 1.6, () => leaf(c, x * w + sin(t * 0.35 + phase * 9) * u * 7, fall * h * 0.92, u * size * (0.7 + pace * 0.5), sin(t * 0.5 + phase * 7) * 1.1 + phase * 5, LEAVES[floor(phase * 4)]));
        }
      };
      falling(0, 9, 0.5);
      falling(9, 18, 0.85); // never across a face
      glow(c, w / 2, y, scale * 66, '215,150,95', 0.26);
      const place = (dx, dy, size, time) => at(c, w / 2 + dx * scale, y + dy * scale, scale * size, 0, () => hedgehog(c, time));
      // The little ones sleep in front, every snout stays free.
      place(-4, -9, 1.4, t);
      place(-38, 19, 0.6, t * 1.1 + 2);
      place(-1, 21, 0.56, t * 1.2 + 4);
      place(34, 19, 0.6, t * 1.15 + 1);
      GRASS.slice(0, 46).forEach(([x, size, lean, phase], i) => { // their nest
        const side = x * 2 - 1;
        leaf(c, w / 2 + side * scale * 62, y + scale * (32 - 4 * side * side + size * 9), scale * (0.8 + lean * 0.6), phase * TAU, ['#7a4c34', '#6d3d31', '#866236', '#5f4830'][i % 4]);
      });
    },
  },

  kitten: {
    back(c, w, h, u) {
      sky(c, w, h, '#2a2430', '#332a33', '#241d28');
      const upright = h > w, ww = u * (upright ? 80 : 112), wh = u * (upright ? 100 : 62), x = w / 2 - ww / 2, y = h * (upright ? 0.62 : 0.72) - wh;
      c.fillStyle = gradient(c, 0, y, 0, y + wh, '#11182c', '#262a45', '#4a3b50');
      c.fillRect(x, y, ww, wh);
      glow(c, x + ww * 0.72, y + wh * 0.27, u * 26, '210,170,115', 0.32);
      moon(c, x + ww * 0.72, y + wh * 0.27, u * 6.5);
      for (let i = 0; i < 9; i++) { // roofs of the town
        const left = x + i / 9 * ww, width = ww / 9, top = y + wh * (0.84 - TRUNKS[i][0] * 0.1);
        fill(c, i % 2 ? '#1c1e30' : '#212237', () => {
          c.moveTo(left, y + wh);
          c.lineTo(left, top);
          c.lineTo(left + width / 2, top - u * 4);
          c.lineTo(left + width, top);
          c.lineTo(left + width, y + wh);
        });
        if (i % 3 !== 1) fill(c, '#a87d4e', () => c.rect(left + width * 0.4, top + u * 1.6, u * 1.5, u * 1.8));
      }
    },
    draw(c, w, h, u, t) {
      const upright = h > w, ww = u * (upright ? 80 : 112), wh = u * (upright ? 100 : 62), x = w / 2 - ww / 2, sill = h * (upright ? 0.62 : 0.72), y = sill - wh;
      for (const [sx, sy, size, phase] of STARS.slice(0, 34)) {
        const r = u * (0.16 + size * 0.28);
        fade(c, 0.25 + 0.35 * size + 0.15 * sin(t * 0.35 + phase * TAU), () => oval(c, x + sx * ww, y + sy * wh * 0.65, r, r, '#ead2a8'));
      }
      for (const [sx, sy, pace, phase] of SPORES) { // snow behind the glass
        const fall = mod(sy + t * (0.012 + pace * 0.01), 1), r = u * (0.25 + pace * 0.35);
        fade(c, sin(fall * Math.PI) * 0.6, () => oval(c, x + mod(sx + sin(t * 0.2 + phase * 9) * 0.03, 1) * ww, y + fall * wh, r, r, '#b9b4c0'));
      }
      line(c, '#57434a', u * 2, () => {
        c.rect(x, y, ww, wh);
        c.moveTo(x + ww / 2, y);
        c.lineTo(x + ww / 2, sill);
        c.moveTo(x, y + wh * 0.42);
        c.lineTo(x + ww, y + wh * 0.42);
      });
      for (const side of [-1, 1]) { // curtains
        const edge = w / 2 + side * (ww / 2 + u * 7), inner = w / 2 + side * (ww / 2 - u * (upright ? 9 : 15));
        const sway = sin(t * 0.25 + side) * u;
        fill(c, gradient(c, edge, 0, inner, 0, '#4d3440', '#6b4650'), () => {
          c.moveTo(edge, y - u * 6);
          c.lineTo(inner - side * u * 5, y - u * 6);
          c.bezierCurveTo(inner, y + wh * 0.4, inner + side * u * 3, y + wh * 0.6, edge - side * u * 6 + sway, sill - u * 3);
          c.lineTo(edge, sill - u * 3);
        });
        line(c, 'rgba(40,24,34,.35)', u * 0.7, () => {
          for (const k of [0.3, 0.6]) {
            c.moveTo(edge + (inner - edge) * k, y - u * 5);
            c.quadraticCurveTo(edge + (inner - edge) * k * 1.1, y + wh * 0.5, edge + (inner - edge) * k * 0.5 + sway * k, sill - u * 3.4);
          }
        });
      }
      line(c, '#7a5c50', u * 1.6, () => {
        c.moveTo(w / 2 - ww / 2 - u * 9, y - u * 6);
        c.lineTo(w / 2 + ww / 2 + u * 9, y - u * 6);
      });
      fill(c, gradient(c, 0, sill, 0, sill + u * 6, '#7b5c50', '#4b3840'), () => box(c, x - u * 6, sill, ww + u * 12, u * 6, u * 1.4));
      const scale = u * (upright ? 1.12 : 0.92);
      glow(c, w / 2, sill - scale * 8, scale * 46, '220,165,110', 0.24);
      fill(c, '#66525e', () => box(c, w / 2 - scale * 31, sill - scale * 5, scale * 62, scale * 5.4, scale * 2.6)); // cushion
      at(c, w / 2, sill - scale * 17.6, scale, 0, () => kitten(c, t));
    },
  },

  koalas: {
    back(c, w, h, u) {
      sky(c, w, h, '#131b26', '#243036', '#45403f');
      glow(c, w * 0.24, h * 0.18, u * 34, '215,170,110', 0.3);
      hills(c, w, h, h * 0.72, u * 5, 5, 2, '#2a3236');
      hills(c, w, h, h * 0.82, u * 4, 7, 4, '#20292c');
      for (let i = 0; i < 8; i++) { // far gum trees
        const [x, , size] = TRUNKS[i], left = (i + x * 0.7) / 7.6 * w, base = h * 0.8, tall = u * (24 + size * 16);
        line(c, '#1f292d', u * 1.1, () => {
          c.moveTo(left, base);
          c.quadraticCurveTo(left + u * 2, base - tall * 0.5, left - u, base - tall);
        });
        for (const [dx, dy, r] of [[-6, 0, 8], [5, -3, 9], [0, -8, 7]]) oval(c, left + dx * u, base - tall + dy * u, r * u, r * u * 0.55, '#243035');
      }
    },
    draw(c, w, h, u, t) {
      const upright = h > w, x = w * (upright ? 0.56 : 0.53), scale = u * (upright ? 1.02 : 0.98);
      starrySky(c, w, h, u, t, 60, 0.55);
      moon(c, w * 0.24, h * 0.18, u * 7.5);
      glow(c, x - scale * 6, h * 0.52, scale * 60, '205,165,115', 0.2);
      const trunk = (color, dx, width) => line(c, color, u * width, () => {
        c.moveTo(x + dx * u, h * 1.04);
        c.bezierCurveTo(x + (dx + 4) * u, h * 0.7, x + (dx - 3) * u, h * 0.4, x + (dx + 1) * u, -h * 0.04);
      });
      trunk('#5d5049', 0, 10);
      trunk('#7b6a5d', -2.4, 2.4);
      trunk('rgba(40,34,36,.35)', 3, 2.2);
      const bough = (side, y, reach, rise) => line(c, '#5d5049', u * 4.4, () => {
        c.moveTo(x, y);
        c.quadraticCurveTo(x + side * reach * u * 0.5, y + u * 2, x + side * reach * u, y - rise * u);
      });
      const lower = h * (upright ? 0.52 : 0.6), upper = h * (upright ? 0.36 : 0.35), low = lower + scale * 25, high = upper + scale * 17;
      bough(-1, low, 42, 7);
      bough(1, high, 38, 9);
      gumLeaves(c, x - u * 41, low - u * 6, u * 0.8, t, 1, '#47584f');
      gumLeaves(c, x + u * 37, high - u * 8, u * 0.75, t, 3, '#43544d');
      at(c, x - scale * 14, lower, scale, 0, () => koala(c, t, 0, true));
      at(c, x + scale * 15, upper, scale * 0.76, 0, () => {
        c.scale(-1, 1);
        koala(c, t, 2.4, false);
      });
      for (const [lx, ly, size, phase, color] of [[0.06, 0.03, 1.5, 0, '#26342f'], [0.36, -0.01, 1.4, 2, '#2c3b35'], [0.68, 0, 1.6, 4, '#2a3933'], [0.95, 0.04, 1.4, 1, '#25332e']]) gumLeaves(c, lx * w, ly * h, u * size * (upright ? 1 : 0.62), t, phase, color);
      for (const [fx, fy, pace, phase] of FLIES.slice(0, 7)) glow(c, (fx + sin(t * 0.08 + phase * 9) * 0.04) * w, h * (0.66 + fy * 0.28), u * 2.4, '216,190,115', 0.45 * max(0, sin(t * (0.25 + pace * 0.15) + phase * TAU)));
    },
  },

  sailboat: {
    back(c, w, h, u) {
      sky(c, w, h * 0.63, '#0f1628', '#222742', '#4b3d52');
      glow(c, w * 0.62, h * 0.3, u * 46, '215,175,120', 0.34);
      hills(c, w, h * 0.63, h * 0.615, u * 1.6, 5, 4, '#2c2c45');
      c.fillStyle = gradient(c, 0, h * 0.62, 0, h, '#33324d', '#1a2036', '#0f1526');
      c.fillRect(0, h * 0.62, w, h);
    },
    draw(c, w, h, u, t) {
      const upright = h > w, mx = w * 0.62, sea = h * 0.62;
      starrySky(c, w, h, u, t, 90, 0.55);
      moon(c, mx, h * 0.3, u * 12);
      for (let i = 0; i < 4; i++) cloud(c, mod(i * 0.42 * w - t * u * 0.3, w * 1.6) - w * 0.3, h * (0.14 + i * 0.1), u * 0.62, 'rgba(88,78,108,.32)');
      for (let i = 0; i < 17; i++) { // moonlight on the water
        const half = u * (3 + i * 0.75) * (0.7 + 0.3 * sin(t * 0.45 + i * 2.3)), y = sea + u + i * (h - sea) / 17, left = mx + sin(t * 0.3 + i * 1.7) * u * 1.6;
        fade(c, 0.36 - i * 0.017, () => line(c, '#c9a679', u * 0.7, () => {
          c.moveTo(left - half, y);
          c.lineTo(left + half, y);
        }));
      }
      waves(c, w, h, h * 0.715, u * 0.6, u * 32, -t * u * 0.7, 'rgba(36,40,66,.62)');
      at(c, w * (upright ? 0.46 : 0.42) + sin(t * 0.05) * u * 7, h * (upright ? 0.745 : 0.76) + sin(t * 0.45) * u * 0.8, u * (upright ? 1.1 : 0.98), sin(t * 0.45 + 1) * 0.04, () => sailboat(c, t));
      waves(c, w, h, h * 0.8, u, u * 44, t * u * 1.1, 'rgba(27,32,56,.86)');
      waves(c, w, h, h * 0.89, u * 1.2, u * 56, -t * u * 1.4, 'rgba(18,23,42,.92)');
    },
  },

  penguins: {
    back(c, w, h, u) {
      sky(c, w, h, '#10182c', '#25304c', '#4a4763');
      glow(c, w * 0.22, h * 0.2, u * 34, '200,170,125', 0.28);
      for (const [x, size] of [[0.08, 24], [0.42, 14], [0.7, 19], [0.97, 27]]) { // ice shelf
        fill(c, gradient(c, 0, h * 0.63 - u * size, 0, h * 0.63, '#5b6884', '#37435f'), () => {
          c.moveTo(x * w - u * size * 1.2, h * 0.635);
          c.lineTo(x * w - u * size * 0.7, h * 0.63 - u * size * 0.6);
          c.lineTo(x * w + u * size * 0.1, h * 0.63 - u * size * 0.75);
          c.lineTo(x * w + u * size * 0.8, h * 0.63 - u * size * 0.4);
          c.lineTo(x * w + u * size * 1.2, h * 0.635);
        });
      }
      c.fillStyle = gradient(c, 0, h * 0.63, 0, h, '#2c3a56', '#1a2640', '#111a2e');
      c.fillRect(0, h * 0.63, w, h);
    },
    draw(c, w, h, u, t) {
      const upright = h > w, scale = u * (upright ? 0.84 : 0.94), y = h * (upright ? 0.77 : 0.8);
      starrySky(c, w, h, u, t, 80, 0.5);
      moon(c, w * 0.22, h * 0.2, u * 7);
      for (let i = 0; i < 16; i++) {
        const [x, dy, size, phase] = GRASS[i + 20], half = u * (3 + size * 7) * (0.7 + 0.3 * sin(t * 0.4 + phase * 9));
        fade(c, 0.13 + 0.09 * sin(t * 0.3 + phase * 7), () => line(c, '#8c93ab', u * 0.45, () => {
          c.moveTo(x * w - half, h * (0.65 + dy * 0.33));
          c.lineTo(x * w + half, h * (0.65 + dy * 0.33));
        }));
      }
      at(c, w / 2 + sin(t * 0.06) * u * 4, y + sin(t * 0.35) * u * 0.8, scale, sin(t * 0.35 + 1) * 0.012, () => {
        fade(c, 0.25, () => oval(c, 0, 24, 55, 8, '#7f8dac'));
        fill(c, '#4d5c7c', () => { // edge of the floe
          c.moveTo(-50, 6);
          c.lineTo(-44, 19);
          c.lineTo(-12, 23);
          c.lineTo(26, 21);
          c.lineTo(48, 16);
          c.lineTo(51, 5);
        });
        fill(c, gradient(c, 0, -6, 0, 14, '#8e97ae', '#717c98'), () => {
          c.moveTo(-50, 6);
          c.lineTo(-33, -3);
          c.lineTo(8, -6);
          c.lineTo(41, -2);
          c.lineTo(51, 5);
          c.lineTo(24, 12);
          c.lineTo(-14, 13);
        });
        glow(c, 0, -16, 46, '215,170,120', 0.2);
        for (const [x, dy, size, phase, chick] of [[-25, -18.6, 0.92, 1, false], [22, -20.6, 1, 0, false], [-2, -24.6, 1.14, 2, false], [35, -8.4, 0.56, 4, true], [9, -6.4, 0.62, 3, true], [-12, -5.6, 0.58, 5, true]]) at(c, x, dy, size, 0, () => penguin(c, t, phase, chick));
      });
      snowfall(c, w, h, u, t, FLIES, 0.014, 0.45);
    },
  },

  unicorn: {
    back(c, w, h, u) {
      sky(c, w, h, '#161628', '#2f2946', '#543f58');
      const x = w * 0.5, y = h * 0.8, r = u * (h > w ? 58 : 66);
      ['#8c5a62', '#94704f', '#8a835a', '#567a6c', '#546f90', '#705a8c'].forEach((color, i) => fade(c, 0.26, () => line(c, color, u * 3.3, () => c.arc(x, y, r - i * u * 3.1, Math.PI, TAU))));
    },
    draw(c, w, h, u, t) {
      const upright = h > w, scale = u * (upright ? 0.86 : 0.96), y = h * (upright ? 0.63 : 0.62) + sin(t * 0.3) * u;
      starrySky(c, w, h, u, t, 90, 0.8);
      const drift = (count, dy, size, color, speed) => {
        for (let i = 0; i < count; i++) cloud(c, mod(i / count * w * 1.6 + t * u * speed, w * 1.6) - w * 0.3, h * dy + sin(i * 2.7) * u * 4, u * size, color);
      };
      drift(4, 0.34, 0.6, 'rgba(98,84,122,.32)', 0.3);
      glow(c, w / 2, y, scale * 60, '205,160,170', 0.24);
      for (const [dx, dy, size, color] of [[-26, 24, 1.15, '#5f5478'], [24, 25, 1.2, '#5b5074'], [0, 27, 1.45, '#665a7f']]) cloud(c, w / 2 + dx * scale, y + dy * scale, scale * size, color);
      at(c, w / 2, y, scale, 0, () => unicorn(c, t));
      for (const [dx, dy, size] of [[-36, 27, 0.9], [-12, 30, 1], [14, 30, 1], [38, 27, 0.95]]) cloud(c, w / 2 + dx * scale, y + dy * scale, scale * size, '#776a8f');
      for (let i = 0; i < 9; i++) { // sparks rise from the cloud
        const [px, y0, pace, phase] = FLIES[i], rise = mod(y0 + t * (0.012 + pace * 0.008), 1);
        fade(c, sin(rise * Math.PI) * 0.75, () => star(c, w / 2 + (px - 0.5) * scale * 104 + sin(t * 0.3 + phase * 9) * u * 2, y + scale * (24 - rise * 66), u * (0.7 + pace * 0.8), '#dcb882'));
      }
      drift(5, 0.92, 1.25, 'rgba(74,64,98,.6)', -0.35);
    },
  },

  burrow: {
    back(c, w, h, u) {
      const s = u * 100, portrait = h > w;
      sky(c, w, h, '#080a10', '#121814', '#1b1312');
      fill(c, gradient(c, 0, h * 0.14, 0, h, '#1a1211', '#120b0c', '#0b0708'), () => c.rect(0, h * 0.14, w, h * 0.86));
      for (let i = 0; i < 40; i++) {
        const [sx, sy, sz, rot] = STARS[i % STARS.length];
        oval(c, sx * w, h * (0.14 + sy * 0.84), s * (0.008 + sz * 0.012) * 1.4, s * (0.008 + sz * 0.012), 'rgba(58,42,36,.35)', rot * Math.PI);
      }
      const cx = w * 0.5, cy = portrait ? h * 0.52 : h * 0.53;
      const rx = portrait ? w * 0.46 : w * 0.45, ry = portrait ? h * 0.36 : h * 0.39;
      c.save();
      c.beginPath();
      c.moveTo(cx - rx, cy + ry * 0.50);
      c.bezierCurveTo(cx - rx * 1.02, cy - ry * 0.65, cx - rx * 0.38, cy - ry, cx, cy - ry * 0.96);
      c.bezierCurveTo(cx + rx * 0.42, cy - ry, cx + rx * 1.02, cy - ry * 0.62, cx + rx, cy + ry * 0.50);
      c.quadraticCurveTo(cx, cy + ry * 1.04, cx - rx, cy + ry * 0.50);
      c.closePath();
      const wallGrad = c.createRadialGradient(cx - rx * 0.32, cy + ry * 0.12, s * 0.04, cx, cy, max(rx, ry) * 1.15);
      wallGrad.addColorStop(0, 'rgba(92, 52, 32, 0.92)');
      wallGrad.addColorStop(0.55, '#2b1b16');
      wallGrad.addColorStop(1, '#140c0c');
      c.fillStyle = wallGrad;
      c.fill();
      c.lineWidth = max(3, s * 0.012);
      c.strokeStyle = '#38231a';
      c.stroke();
      c.clip();

      const floorY = cy + ry * 0.32;
      fill(c, gradient(c, 0, floorY, 0, cy + ry, '#2a1b16', '#170f0e'), () => c.rect(cx - rx, floorY, rx * 2, ry));
      line(c, 'rgba(20,12,10,.55)', 1, () => {
        for (let i = 1; i <= 5; i++) {
          const ly = floorY + (ry * 0.55 * i) / 5;
          c.moveTo(cx - rx, ly); c.lineTo(cx + rx, ly);
        }
      });

      const shelfW = rx * (portrait ? 0.84 : 0.52), shelfX = portrait ? cx - shelfW * 0.5 : cx - shelfW * 0.05;
      const shelf1Y = cy - ry * 0.42, shelf2Y = cy - ry * 0.14;
      [shelf1Y, shelf2Y].forEach((sy, idx) => {
        fill(c, '#4a3023', () => c.rect(shelfX, sy, shelfW, s * 0.018));
        fill(c, '#332018', () => {
          c.rect(shelfX + s * 0.02, sy + s * 0.018, s * 0.018, s * 0.024);
          c.rect(shelfX + shelfW - s * 0.038, sy + s * 0.018, s * 0.018, s * 0.024);
        });
        const jars = idx === 0
          ? [[0.14, '232,162,72'], [0.36, '210,94,108'], [0.58, '124,186,138'], [0.80, '240,210,115']]
          : [[0.20, '212,130,78'], [0.46, '154,162,216'], [0.72, '236,184,96']];
        for (const [jxFrac, rgb] of jars) {
          const jx = shelfX + shelfW * jxFrac, jw = s * 0.052, jh = s * 0.078, jy = sy - jh;
          glow(c, jx + jw * 0.5, jy + jh * 0.5, jw * 1.4, rgb, 0.25);
          fill(c, `rgba(${rgb}, 0.52)`, () => c.roundRect(jx, jy, jw, jh, s * 0.014));
          fill(c, '#5c4132', () => c.rect(jx + jw * 0.18, jy - s * 0.01, jw * 0.64, s * 0.012));
        }
      });

      for (const hxFrac of [0.1, 0.72]) {
        const hx = cx + rx * (hxFrac - 0.3), hy = cy - ry * 0.85;
        line(c, '#49392c', 1.4, () => { c.moveTo(hx, hy); c.lineTo(hx, hy + ry * 0.24); });
        oval(c, hx, hy + ry * 0.3, s * 0.022, s * 0.048, '#536c4b');
      }

      const stX = portrait ? cx - rx * 0.44 : cx - rx * 0.58, stY = floorY + ry * 0.06;
      const stW = s * (portrait ? 0.21 : 0.20), stH = s * (portrait ? 0.24 : 0.23);
      fill(c, '#1c1d24', () => c.rect(stX - stW * 0.28, cy - ry * 0.96, stW * 0.22, stY - stH - (cy - ry * 0.96)));
      fill(c, '#1a1b22', () => {
        c.roundRect(stX - stW * 0.5, stY - stH, stW, stH, s * 0.016);
        c.rect(stX - stW * 0.55, stY - stH - s * 0.018, stW * 1.1, s * 0.022);
        c.rect(stX - stW * 0.42, stY, stW * 0.12, s * 0.024);
        c.rect(stX + stW * 0.30, stY, stW * 0.12, s * 0.024);
      });
      const kx = stX + stW * 0.12, ky = stY - stH - s * 0.018, kr = s * 0.042;
      fill(c, '#9a5438', () => c.ellipse(kx, ky - kr * 0.72, kr, kr * 0.75, 0, 0, TAU));
      line(c, '#9a5438', max(1.8, s * 0.006), () => {
        c.arc(kx, ky - kr * 1.05, kr * 0.65, Math.PI, 0);
        c.moveTo(kx + kr * 0.75, ky - kr * 0.8); c.lineTo(kx + kr * 1.35, ky - kr * 1.35);
      });

      const rugX = portrait ? cx + rx * 0.05 : cx + rx * 0.16, rugY = floorY + ry * 0.19;
      for (const [rr, col] of [[1.0, '#4c2c34'], [0.78, '#6e4a38'], [0.54, '#3e4d46'], [0.3, '#886342']]) {
        oval(c, rugX, rugY, rx * 0.42 * rr, ry * 0.14 * rr, col);
      }

      const bedX = portrait ? cx + rx * 0.05 : cx + rx * 0.18, bedY = floorY + ry * 0.10;
      const bSize = s * (portrait ? 0.25 : 0.26);
      fill(c, '#3d251b', () => c.roundRect(bedX - bSize * 1.12, bedY - bSize * 0.2, bSize * 2.15, bSize * 0.52, bSize * 0.14));
      oval(c, bedX - bSize * 0.66, bedY - bSize * 0.18, bSize * 0.35, bSize * 0.19, '#cfc1ab', -0.1);
      c.restore();

      line(c, '#251712', s * 0.018, () => {
        for (let r = 0; r < 6; r++) {
          const rx0 = w * (0.08 + r * 0.17);
          c.moveTo(rx0, 0);
          c.quadraticCurveTo(rx0 + sin(r) * s * 0.06, h * 0.11, rx0 + (r < 3 ? -s * 0.05 : s * 0.05), h * 0.2);
        }
      });
    },
    draw(c, w, h, u, t) {
      const s = u * 100, portrait = h > w;
      const cx = w * 0.5, cy = portrait ? h * 0.52 : h * 0.53;
      const rx = portrait ? w * 0.46 : w * 0.45, ry = portrait ? h * 0.36 : h * 0.39;
      const floorY = cy + ry * 0.32;
      const ember = sin(t * 2.1) * 0.5 + 0.5, breath = sin(t * 0.78);
      const cyclePos = mod(t, 85);
      const surprise = cyclePos >= 72 && cyclePos <= 82 ? sin(((cyclePos - 72) / 10) * Math.PI) : 0;

      const stX = portrait ? cx - rx * 0.44 : cx - rx * 0.58, stY = floorY + ry * 0.06;
      const stW = s * (portrait ? 0.21 : 0.20), stH = s * (portrait ? 0.24 : 0.23);
      oval(c, stX, stY - stH * 0.32, stW * 0.85, stW * 0.85, `rgba(245,148,58,${0.06 + ember * 0.06})`);
      fill(c, 'rgba(232,126,46,0.85)', () => c.roundRect(stX - stW * 0.26, stY - stH * 0.52, stW * 0.52, stH * 0.38, s * 0.01));
      line(c, '#1a1b22', max(1.5, s * 0.005), () => {
        for (let b = -1; b <= 1; b++) { c.moveTo(stX + b * stW * 0.13, stY - stH * 0.53); c.lineTo(stX + b * stW * 0.13, stY - stH * 0.13); }
      });

      if (surprise > 0) {
        const kx = stX + stW * 0.12, ky = stY - stH - s * 0.018, kr = s * 0.042;
        const sa = sin(surprise * Math.PI);
        for (let i = 0; i < 5; i++) {
          const p = (surprise * 1.15 + i * 0.16) % 1;
          oval(c, kx + kr * 1.38 + sin(p * 6 + i) * s * 0.018, ky - kr * 1.45 - p * s * 0.14, s * (0.009 + p * 0.018), s * (0.009 + p * 0.018), `rgba(248,224,188,${sin(p * Math.PI) * sa * 0.48})`);
        }
      }

      const bedX = portrait ? cx + rx * 0.05 : cx + rx * 0.18, bedY = floorY + ry * 0.10;
      const bSize = s * (portrait ? 0.25 : 0.26);
      const hx = bedX - bSize * 0.54, hy = bedY - bSize * 0.24 + breath * bSize * 0.015;
      fill(c, '#342c2b', () => {
        c.moveTo(hx + bSize * 0.05, hy - bSize * 0.08);
        c.quadraticCurveTo(bedX - bSize * 0.26, bedY - bSize * 0.34, bedX - bSize * 0.18, bedY + bSize * 0.14);
        c.lineTo(hx - bSize * 0.05, hy + bSize * 0.2);
      });
      oval(c, hx + bSize * 0.14, hy + bSize * 0.02, bSize * 0.16, bSize * 0.1, '#524743', -0.2);

      at(c, hx, hy, 1, -0.14, () => {
        for (const [ex, ey] of [[0.18, -0.17], [0.28, -0.09]]) {
          oval(c, bSize * ex, bSize * ey, bSize * 0.065, bSize * 0.052, '#252126', 0.3);
          oval(c, bSize * (ex + 0.012), bSize * (ey - 0.012), bSize * 0.036, bSize * 0.025, '#e5dccb', 0.3);
        }
        fill(c, '#e4dac7', () => {
          c.moveTo(-bSize * 0.42, bSize * 0.06);
          c.bezierCurveTo(-bSize * 0.32, -bSize * 0.14, -bSize * 0.02, -bSize * 0.24, bSize * 0.28, -bSize * 0.16);
          c.bezierCurveTo(bSize * 0.38, -bSize * 0.06, bSize * 0.35, bSize * 0.16, bSize * 0.16, bSize * 0.22);
          c.bezierCurveTo(-bSize * 0.1, bSize * 0.24, -bSize * 0.34, bSize * 0.17, -bSize * 0.42, bSize * 0.06);
        });
        fill(c, '#201c21', () => {
          c.moveTo(-bSize * 0.33, -bSize * 0.02);
          c.quadraticCurveTo(-bSize * 0.08, -bSize * 0.16, bSize * 0.22, -bSize * 0.14);
          c.quadraticCurveTo(bSize * 0.16, -bSize * 0.04, -bSize * 0.08, -bSize * 0.03);
        });
        fill(c, '#201c21', () => {
          c.moveTo(-bSize * 0.34, bSize * 0.07);
          c.quadraticCurveTo(-bSize * 0.04, -bSize * 0.04, bSize * 0.28, bSize * 0.02);
          c.quadraticCurveTo(bSize * 0.25, bSize * 0.14, bSize * 0.02, bSize * 0.12);
          c.quadraticCurveTo(-bSize * 0.18, bSize * 0.12, -bSize * 0.34, bSize * 0.07);
        });
        oval(c, -bSize * 0.39, bSize * 0.06, bSize * 0.055, bSize * 0.042, '#151216', -0.2);
        line(c, '#d8cbb8', max(1.2, bSize * 0.017), () => {
          c.arc(-bSize * 0.07, -bSize * 0.08, bSize * 0.035, 0.2, Math.PI - 0.2);
        });
        line(c, '#d8cbb8', max(1.2, bSize * 0.017), () => {
          c.arc(bSize * 0.05, bSize * 0.04, bSize * 0.04, 0.2, Math.PI - 0.2);
        });
      });

      // Cached patchwork quilt offscreen sprite (avoids slow per-frame clip + setLineDash)
      const qRise = breath * bSize * 0.035;
      const qKey = `${Math.round(bSize)}`;
      if (this._qKey !== qKey) {
        this._qKey = qKey;
        const qc = this._quilt = document.createElement('canvas');
        const qw = Math.ceil(bSize * 1.48), qh = Math.ceil(bSize * 0.78);
        qc.width = qw; qc.height = qh;
        const qctx = qc.getContext('2d');
        qctx.beginPath();
        qctx.moveTo(bSize * 0.04, qh - bSize * 0.04);
        qctx.bezierCurveTo(bSize * 0.21, bSize * 0.04, bSize * 1.11, bSize * 0.06, bSize * 1.42, qh - bSize * 0.04);
        qctx.closePath();
        qctx.clip();
        const patchCols = ['#7b443e', '#586954', '#8b6841', '#5a455d', '#495a69', '#995f44'];
        const pw = (bSize * 1.45) / 4, ph = (bSize * 0.72) / 3;
        for (let r = 0; r < 3; r++) for (let cIdx = 0; cIdx < 4; cIdx++) {
          const px = bSize * 0.02 + cIdx * pw, py = bSize * 0.02 + r * ph;
          qctx.fillStyle = patchCols[(r * 4 + cIdx) % patchCols.length];
          qctx.fillRect(px, py, pw + 1, ph + 1);
          qctx.strokeStyle = 'rgba(235,215,185,0.28)';
          qctx.setLineDash([3, 3]);
          qctx.lineWidth = 1;
          qctx.strokeRect(px + 2, py + 2, pw - 4, ph - 4);
        }
      }
      c.drawImage(this._quilt, Math.round(bedX - bSize * 0.46), Math.round(bedY - bSize * 0.56 - qRise));

      const mx = bedX - bSize * 1.08, my = bedY + bSize * 0.08, ms = bSize * 0.22;
      line(c, '#c8968e', max(1.4, ms * 0.12), () => {
        c.moveTo(mx + ms * 0.85, my + ms * 0.2);
        c.quadraticCurveTo(mx + ms * 1.55, my + ms * 0.45, mx + ms * 1.75, my - ms * 0.05);
      });
      oval(c, mx, my, ms, ms * 0.65, '#9e8b7a');
      fill(c, '#b4a08e', () => {
        c.moveTo(mx - ms * 1.25, my + ms * 0.05);
        c.quadraticCurveTo(mx - ms * 0.85, my - ms * 0.45, mx - ms * 0.35, my - ms * 0.28);
        c.quadraticCurveTo(mx - ms * 0.35, my + ms * 0.32, mx - ms * 1.25, my + ms * 0.05);
      });
      oval(c, mx - ms * 1.25, my + ms * 0.05, ms * 0.1, ms * 0.1, '#dfa09b');
      at(c, mx - ms * 0.68, my - ms * 0.42, 1, surprise > 0 ? sin(surprise * Math.PI * 4) * 0.14 : 0, () => {
        oval(c, 0, 0, ms * 0.3, ms * 0.3, '#9e8b7a');
        oval(c, 0, 0, ms * 0.18, ms * 0.18, '#d7a49b');
      });
      line(c, '#5b4b3f', max(1, ms * 0.08), () => c.arc(mx - ms * 0.84, my - ms * 0.06, ms * 0.12, 0.2, Math.PI - 0.2));
    },
  },

  porthole: {
    back(c, w, h, u) {
      const s = u * 100, portrait = h > w, cx = w * 0.5, cy = h * 0.48, pr = s * (portrait ? 0.39 : 0.36);
      fill(c, '#070a10', () => c.rect(0, 0, w, h));

      c.save();
      c.beginPath(); c.arc(cx, cy, pr, 0, TAU); c.clip();
      fill(c, gradient(c, cx, cy - pr, cx, cy + pr, '#09223a', '#051427', '#020813'), () => c.rect(cx - pr, cy - pr, pr * 2, pr * 2));
      for (let i = 0; i < 4; i++) {
        const rx = cx + (i - 1.5) * pr * 0.45;
        fill(c, gradient(c, rx, cy - pr, rx + pr * 0.2, cy + pr * 0.7, 'rgba(90,175,220,.10)', 'rgba(90,175,220,0)'), () => {
          c.moveTo(rx - pr * 0.12, cy - pr); c.lineTo(rx + pr * 0.12, cy - pr);
          c.lineTo(rx + pr * 0.32, cy + pr * 0.8); c.lineTo(rx - pr * 0.04, cy + pr * 0.8);
        });
      }
      // Distant sunken shipwreck silhouette in the deep blue haze for depth
      fill(c, 'rgba(4,12,24,.72)', () => {
        c.moveTo(cx - pr * 0.72, cy + pr * 0.52);
        c.lineTo(cx - pr * 0.18, cy + pr * 0.32);
        c.lineTo(cx + pr * 0.12, cy + pr * 0.44);
        c.lineTo(cx + pr * 0.06, cy + pr * 0.65);
        c.lineTo(cx - pr * 0.68, cy + pr * 0.72);
      });
      line(c, 'rgba(4,12,24,.68)', max(2, pr * 0.03), () => {
        c.moveTo(cx - pr * 0.34, cy + pr * 0.4); c.lineTo(cx - pr * 0.44, cy - pr * 0.02);
        c.moveTo(cx - pr * 0.5, cy + pr * 0.14); c.lineTo(cx - pr * 0.3, cy + pr * 0.18);
      });
      c.restore();

      // Submarine steel cabin wall & riveted brass porthole frame
      c.save();
      c.beginPath(); c.rect(0, 0, w, h); c.arc(cx, cy, pr, 0, TAU, true);
      const hull = c.createRadialGradient(cx, cy, pr * 0.95, cx, cy, max(w, h) * 0.75);
      hull.addColorStop(0, '#141a24'); hull.addColorStop(0.5, '#0e131b'); hull.addColorStop(1, '#070a0f');
      c.fillStyle = hull; c.fill();
      line(c, 'rgba(40,52,68,.32)', 1.5, () => {
        for (const px of [w * 0.18, w * 0.82]) { c.moveTo(px, 0); c.lineTo(px, h); }
      });
      c.restore();

      const rimW = pr * 0.18;
      line(c, gradient(c, cx - pr, cy - pr, cx + pr, cy + pr, '#7c5c30', '#a88147', '#5d4220', '#3b2813'), rimW, () => {
        c.arc(cx, cy, pr + rimW * 0.45, 0, TAU);
      });
      line(c, 'rgba(18,12,6,.7)', max(2, s * 0.006), () => c.arc(cx, cy, pr, 0, TAU));
      line(c, 'rgba(220,185,120,.28)', max(2, s * 0.006), () => c.arc(cx, cy, pr + rimW * 0.88, Math.PI * 0.9, Math.PI * 1.65));
      const rivetR = pr + rimW * 0.45;
      for (let r = 0; r < 12; r++) {
        const a = (r / 12) * TAU, rx = cx + cos(a) * rivetR, ry = cy + sin(a) * rivetR;
        oval(c, rx + 1, ry + 1, rimW * 0.17, rimW * 0.17, '#382510');
        oval(c, rx, ry, rimW * 0.15, rimW * 0.15, '#b99153');
      }
    },
    draw(c, w, h, u, t) {
      const s = u * 100, portrait = h > w, cx = w * 0.5, cy = h * 0.48, pr = s * (portrait ? 0.39 : 0.36);
      const cyclePos = mod(t, 85);
      const surprise = cyclePos >= 72 && cyclePos <= 82 ? sin(((cyclePos - 72) / 10) * Math.PI) : 0;

      c.save();
      c.beginPath(); c.arc(cx, cy, pr - 1, 0, TAU); c.clip();

      // Distant drifting plankton motes
      for (let i = 0; i < 16; i++) {
        const [sx, sy, sz] = STARS[i];
        const px = cx - pr + mod(sx * pr * 2 + t * (4 + (i % 3) * 2), pr * 2);
        const py = cy - pr + sy * pr * 2 + sin(t * 0.5 + i) * pr * 0.04;
        oval(c, px, py, s * (0.004 + sz * 0.003), s * (0.004 + sz * 0.003), `rgba(145,225,245,${0.18 + 0.22 * sin(t * 0.9 + i)})`);
      }

      // Small deep-sea fish school gliding in the distance
      for (let f = 0; f < 5; f++) {
        const fx = cx - pr * 1.1 + mod(t * pr * 0.045 + f * pr * 0.26, pr * 2.2);
        const fy = cy - pr * 0.22 + (f % 3 - 1) * pr * 0.12 + sin(t * 0.9 + f) * pr * 0.03;
        const fs = pr * (0.045 + (f % 2) * 0.015);
        oval(c, fx, fy, fs, fs * 0.48, 'rgba(32,96,124,.55)');
        fill(c, 'rgba(32,96,124,.55)', () => {
          c.moveTo(fx - fs * 0.8, fy); c.lineTo(fx - fs * 1.45, fy - fs * 0.42); c.lineTo(fx - fs * 1.45, fy + fs * 0.42);
        });
      }

      // Swaying kelp fronds WITH leaf blades
      for (let k = 0; k < 6; k++) {
        const kx = cx + (k - 2.5) * pr * 0.34, kh = pr * (0.48 + (k % 3) * 0.18);
        const sway = sin(t * 0.55 + k * 1.3) * pr * 0.07;
        const col = k % 2 === 0 ? '#0d313a' : '#143f49';
        line(c, col, max(2, s * 0.012), () => {
          c.moveTo(kx, cy + pr * 1.04);
          c.quadraticCurveTo(kx + sway * 0.5, cy + pr - kh * 0.55, kx + sway, cy + pr - kh);
        });
        for (let l = 1; l <= 4; l++) {
          const f = l / 5, lx = kx + sway * f * 0.9, ly = cy + pr - kh * f, side = l % 2 ? 1 : -1;
          oval(c, lx + side * pr * 0.055, ly, pr * 0.065, pr * 0.024, col, side * (0.45 + sin(t * 0.8 + l + k) * 0.15));
        }
      }

      // Pulsing bioluminescent jellyfish (concentric soft ovals instead of per-frame gradient)
      const jx = cx - pr * 0.24 + sin(t * 0.22) * pr * 0.12, jy = cy - pr * 0.14 + cos(t * 0.35) * pr * 0.09;
      const jr = pr * 0.14 * (1 + sin(t * 1.6) * 0.08);
      oval(c, jx, jy, jr * 1.9, jr * 1.9, 'rgba(130,220,255,.07)');
      oval(c, jx, jy, jr * 1.3, jr * 1.3, 'rgba(130,220,255,.10)');
      line(c, 'rgba(155,225,250,.42)', max(1.2, s * 0.004), () => {
        for (let st = -2; st <= 2; st++) {
          c.moveTo(jx + st * jr * 0.28, jy + jr * 0.1);
          c.quadraticCurveTo(jx + st * jr * 0.35 + sin(t * 1.8 + st) * jr * 0.22, jy + jr * 0.9, jx + st * jr * 0.25 - sin(t * 1.8 + st) * jr * 0.15, jy + jr * 1.65);
        }
      });
      fill(c, 'rgba(165,232,255,.55)', () => {
        c.arc(jx, jy, jr, Math.PI, 0);
        c.quadraticCurveTo(jx, jy + jr * 0.22, jx - jr, jy);
      });

      // Rising air bubbles
      for (let b = 0; b < 5; b++) {
        const bp = mod(t * 0.09 + b * 0.2, 1);
        const bx = cx + pr * 0.38 + sin(bp * 8 + b) * pr * 0.05, by = cy + pr * 0.95 - bp * pr * 1.9;
        line(c, `rgba(180,235,255,${sin(bp * Math.PI) * 0.45})`, 1.2, () => c.arc(bx, by, s * (0.008 + (b % 2) * 0.005), 0, TAU));
      }

      if (surprise > 0) {
        const sFade = sin(surprise * Math.PI), tx = cx - pr * 1.2 + surprise * pr * 2.4, ty = cy + pr * 0.15 - sFade * pr * 0.22, ts = pr * 0.22;
        const wing = sin(surprise * Math.PI * 5) * ts * 0.25;
        fade(c, sFade * 0.88, () => {
          oval(c, tx, ty, ts * 1.4, ts * 1.4, 'rgba(110,235,225,.12)');
          fill(c, '#185468', () => {
            c.moveTo(tx + ts * 0.9, ty);
            c.quadraticCurveTo(tx + ts * 0.1, ty - ts * 0.85 - wing, tx - ts * 0.45, ty);
            c.quadraticCurveTo(tx + ts * 0.1, ty + ts * 0.85 + wing, tx + ts * 0.9, ty);
          });
          line(c, 'rgba(140,240,230,.6)', max(1.5, ts * 0.08), () => {
            c.moveTo(tx - ts * 0.4, ty); c.quadraticCurveTo(tx - ts * 0.9, ty + wing * 0.4, tx - ts * 1.25, ty - wing * 0.2);
          });
        });
      }

      line(c, 'rgba(200,235,255,.12)', pr * 0.05, () => c.arc(cx, cy, pr * 0.84, Math.PI * 1.15, Math.PI * 1.55));
      c.restore();
    },
  },

  hotspring: {
    back(c, w, h, u) {
      const s = u * 100, portrait = h > w, horizonY = h * (portrait ? 0.38 : 0.42), poolTop = horizonY + h * 0.04;
      sky(c, w, h, '#060a14', '#0d1628', '#162235');
      moon(c, w * 0.78, h * 0.16, s * 0.055);
      fill(c, '#0d1420', () => {
        c.moveTo(0, horizonY); c.lineTo(w * 0.22, horizonY - h * 0.1); c.lineTo(w * 0.48, horizonY - h * 0.03);
        c.lineTo(w * 0.74, horizonY - h * 0.12); c.lineTo(w, horizonY - h * 0.04); c.lineTo(w, h); c.lineTo(0, h);
      });
      fill(c, gradient(c, 0, poolTop, 0, h, '#132735', '#193545', '#0d1d28'), () => c.rect(0, poolTop, w, h - poolTop));

      // Circular radial lantern glow (no rectangular clip edge!)
      const lx = portrait ? w * 0.17 : w * 0.20, ly = poolTop + h * 0.05;
      glow(c, lx, ly - s * 0.09, s * 0.52, '235,165,85', 0.32);

      for (const [rx, ry, rw, rh, rcol] of [
        [w * 0.12, poolTop + s * 0.04, s * 0.18, s * 0.11, '#25262d'],
        [w * 0.34, poolTop + s * 0.02, s * 0.22, s * 0.09, '#1f2128'],
        [w * 0.62, poolTop + s * 0.03, s * 0.26, s * 0.1, '#272931'],
        [w * 0.88, poolTop + s * 0.05, s * 0.2, s * 0.12, '#202229'],
      ]) {
        oval(c, rx, ry, rw, rh, rcol);
        fill(c, 'rgba(205,215,230,.16)', () => c.ellipse(rx, ry - rh * 0.55, rw * 0.72, rh * 0.32, 0, Math.PI, 0));
      }

      fill(c, '#332219', () => c.rect(lx - s * 0.015, ly - s * 0.1, s * 0.03, s * 0.12));
      fill(c, '#eab366', () => c.roundRect(lx - s * 0.042, ly - s * 0.18, s * 0.084, s * 0.088, s * 0.01));
      fill(c, '#291a14', () => {
        c.moveTo(lx - s * 0.062, ly - s * 0.18); c.lineTo(lx, ly - s * 0.22); c.lineTo(lx + s * 0.062, ly - s * 0.18);
      });
      oval(c, w * 0.06, h * 0.96, s * 0.26, s * 0.13, '#14171f', 0.15);
      oval(c, w * 0.94, h * 0.97, s * 0.28, s * 0.14, '#14171f', -0.15);
    },
    draw(c, w, h, u, t) {
      const s = u * 100, portrait = h > w, horizonY = h * (portrait ? 0.38 : 0.42), poolTop = horizonY + h * 0.04;
      const lx = portrait ? w * 0.17 : w * 0.20;
      const cyclePos = mod(t, 85);
      const surprise = cyclePos >= 72 && cyclePos <= 82 ? sin(((cyclePos - 72) / 10) * Math.PI) : 0;

      starrySky(c, w, h, u, t, 24, 0.7);
      for (let r = 0; r < 6; r++) {
        oval(c, lx + sin(t * 0.8 + r) * s * 0.015, poolTop + h * (0.12 + r * 0.075), s * (0.16 - r * 0.015), s * 0.008, `rgba(240,185,105,${0.14 - r * 0.018})`);
      }

      // Soft multi-layered steam wisps (concentric translucent ovals, zero per-frame gradients/resampling)
      for (let st = 0; st < 7; st++) {
        const sp = mod(t * 0.055 + st * 0.14, 1);
        const sx = w * (0.2 + st * 0.105) + sin(sp * 5 + st) * s * 0.045;
        const sy = poolTop + h * 0.25 - sp * h * 0.28;
        const r = s * (0.11 + sp * 0.05), a = sin(sp * Math.PI);
        oval(c, sx, sy, r * 1.15, r * 0.62, `rgba(220,228,238,${a * 0.035})`);
        oval(c, sx, sy, r * 0.68, r * 0.38, `rgba(220,228,238,${a * 0.045})`);
      }

      // 1.6x larger sleeping snow monkeys resting against foreground boulder
      const mx = w * (portrait ? 0.58 : 0.58), my = poolTop + h * (portrait ? 0.30 : 0.31);
      const ms = s * (portrait ? 0.34 : 0.33), breath = sin(t * 0.72) * ms * 0.022;
      fill(c, '#262730', () => c.ellipse(mx + ms * 0.15, my + ms * 0.12, ms * 1.15, ms * 0.6, -0.08, Math.PI, 0));

      const drawMonkey = (x, y, sz, withTowel) => {
        fill(c, '#9a8b7c', () => c.ellipse(x, y + sz * 0.24, sz * 0.66, sz * 0.4, 0, Math.PI, 0));
        for (const ex of [-0.42, 0.42]) {
          oval(c, x + sz * ex, y - sz * 0.14, sz * 0.14, sz * 0.14, '#8b7b6c');
          oval(c, x + sz * ex, y - sz * 0.14, sz * 0.08, sz * 0.08, '#cf9489');
        }
        oval(c, x, y - sz * 0.12 + breath, sz * 0.42, sz * 0.42, '#aba092');
        oval(c, x, y - sz * 0.08 + breath, sz * 0.28, sz * 0.23, '#dea596');
        line(c, '#4e352e', max(1.4, sz * 0.032), () => c.arc(x - sz * 0.11, y - sz * 0.12 + breath, sz * 0.06, 0.2, Math.PI - 0.2));
        line(c, '#4e352e', max(1.4, sz * 0.032), () => c.arc(x + sz * 0.11, y - sz * 0.12 + breath, sz * 0.06, 0.2, Math.PI - 0.2));
        if (withTowel) {
          fill(c, '#ebe5d8', () => c.roundRect(x - sz * 0.22, y - sz * 0.56 + breath, sz * 0.44, sz * 0.12, sz * 0.05));
          line(c, 'rgba(180,170,155,.6)', 1, () => c.rect(x - sz * 0.18, y - sz * 0.54 + breath, sz * 0.36, sz * 0.08));
        }
      };
      drawMonkey(mx, my, ms, true);
      drawMonkey(mx - ms * 0.72, my + ms * 0.15, ms * 0.62, false);

      line(c, 'rgba(130,185,210,.25)', max(1.5, s * 0.004), () => c.ellipse(mx - ms * 0.22, my + ms * 0.22, ms * 1.15, ms * 0.16, 0, 0, Math.PI));

      if (surprise > 0) {
        const sFade = sin(surprise * Math.PI), yx = w * 0.24 + surprise * w * 0.2, yy = my + ms * 0.52 + sin(surprise * Math.PI * 3) * s * 0.008, yr = s * 0.034;
        fade(c, sFade, () => {
          line(c, 'rgba(245,210,125,.35)', 1.4, () => c.ellipse(yx, yy + yr * 0.45, yr * (1.8 + sin(surprise * Math.PI * 4) * 0.4), yr * 0.55, 0, 0, TAU));
          oval(c, yx, yy, yr, yr, '#e5aa3b');
          oval(c, yx + yr * 0.45, yy - yr * 0.85, yr * 0.38, yr * 0.18, '#4e7542', -0.5);
        });
      }
    },
  },

  // The 3D worlds are in dreams.mjs. These flat pictures show while a world is being
  // built, and on devices that cannot draw it.
  islands: {
    world: 'islands',
    back(c, w, h, u) {
      sky(c, w, h, '#14121f', '#2b2132', '#46343f');
      glow(c, w * 0.62, h * 0.2, u * 40, '205,170,120', 0.25);
      moon(c, w * 0.62, h * 0.2, u * 9);
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 70, 0.6);
      for (const [x, y, size, phase] of [[0.5, 0.56, 1, 0], [0.16, 0.45, 0.42, 2], [0.86, 0.38, 0.36, 4]]) {
        at(c, w * x, h * y + sin(t * 0.25 + phase) * u, u * size, 0, () => {
          fill(c, '#3a2c3d', () => { c.moveTo(-34, 0); c.lineTo(-20, 13); c.lineTo(-3, 26); c.lineTo(16, 15); c.lineTo(34, 0); });
          oval(c, 0, 0, 34, 5, '#3f4f38');
          fill(c, '#4c352e', () => c.rect(-14, -20, 3, 20));
          oval(c, -12, -23, 11, 8, '#5b3f58');
          fill(c, '#a08463', () => c.rect(6, -9, 14, 9));
          fill(c, '#7a4038', () => { c.moveTo(3, -9); c.lineTo(13, -18); c.lineTo(23, -9); });
          fill(c, '#dba055', () => c.rect(11, -6, 4, 4));
        });
      }
      for (let i = 0; i < 6; i++) cloud(c, mod(i / 6 * w * 1.5 + t * u * 0.35, w * 1.5) - w * 0.25, h * (0.86 + (i % 2) * 0.07), u * 1.3, 'rgba(74,60,80,.55)');
    },
  },

  jars: {
    world: 'jars',
    back(c, w, h, u) {
      sky(c, w, h, '#120f17', '#1a141d', '#120f17');
      for (const y of [0.36, 0.66, 0.96]) fill(c, '#33241e', () => c.rect(0, h * y, w, u * 3));
    },
    draw(c, w, h, u, t, post) {
      const colors = ['120,145,230', '230,170,95', '215,110,95', '140,205,125', '170,125,225', '95,195,195'];
      const count = h > w ? 3 : 6, golden = count + (h > w ? 1 : 2); // the same place as in 3D
      for (let i = 0; i < count * 3; i++) {
        const mail = post && i === golden;
        const x = w * (i % count + 0.5) / count, y = h * (0.36 + Math.floor(i / count) * 0.3), rgb = mail ? '255,190,70' : colors[i * 5 % 6];
        if (mail) glow(c, x, y - u * 8, u * (post.open ? 26 : post.fresh ? 18 : 13), rgb, 0.55 + 0.2 * sin(t * 1.4));
        fade(c, 0.5, () => fill(c, `rgba(${rgb},.3)`, () => box(c, x - u * 7, y - u * 17, u * 14, u * 17, u * 3)));
        fill(c, '#5e4936', () => box(c, x - u * 5, y - u * 20, u * 10, u * 3.4, u));
        glow(c, x, y - u * 8, u * 9, rgb, 0.45 + 0.12 * sin(t * 0.5 + i * 2));
        star(c, x, y - u * (mail && post.open ? 26 : 8) + sin(t * 0.4 + i) * u, u * (mail ? 3.6 : 2.2), mail ? '#ffd98a' : '#e2c391');
      }
      return post && [(golden % count + 0.5) / count, 0.66 - u * 9 / h, u * 13 / h];
    },
  },

  cave: {
    world: 'cave',
    back(c, w, h, u) {
      sky(c, w, h, '#12111d', '#241d2c', '#3a2b33');
      glow(c, w * 0.2, h * 0.24, u * 36, '205,170,120', 0.22);
      moon(c, w * 0.2, h * 0.24, u * 8);
      hills(c, w, h, h * 0.66, u * 4, 5, 1, '#1d1b24');
      const y = h * 0.8, r = u * (h > w ? 44 : 58);
      oval(c, w * 0.58, y, r, r * 0.86, '#352a30');
      oval(c, w * 0.58, y, r * 0.82, r * 0.68, '#1f1719');
      fill(c, '#241c1f', () => c.rect(0, y, w, h - y));
    },
    draw(c, w, h, u, t) {
      starrySky(c, w, h, u, t, 50, 0.45);
      const x = w * 0.58, y = h * 0.86, warm = 0.4 + 0.05 * sin(t * 2.3) * sin(t * 1.1);
      glow(c, x, y - u * 5, u * 46, '225,120,55', warm);
      for (const [dx, size, color, phase] of [[-25, 1.25, '#7d6040', 0], [24, 1, '#5e4634', 1], [36, 0.7, '#75634d', 2]]) { // asleep under their furs
        const breath = 1 + 0.05 * sin(t * 0.9 + phase);
        oval(c, x + dx * u, y - 5 * size * u, 13 * size * u, 6.5 * size * u * breath, color);
        oval(c, x + (dx - 12 * size) * u, y - 4.5 * size * u, 4.6 * size * u, 4.4 * size * u, phase ? '#8a6248' : color);
      }
      for (let i = 0; i < 5; i++) {
        const k = mod(t * 0.4 + i * 0.2, 1);
        fade(c, (1 - k) * 0.7, () => oval(c, x + sin(t + i * 2) * u * 1.5, y - k * u * 13, u * (3.4 - k * 2.6), u * (4.6 - k * 3), i % 2 ? '#c0602c' : '#d99343'));
      }
      line(c, '#4c352b', u * 2, () => { c.moveTo(x - u * 6, y + u); c.lineTo(x + u * 6, y - u); c.moveTo(x - u * 6, y - u); c.lineTo(x + u * 6, y + u); });
    },
  },

  reef: {
    world: 'reef',
    back(c, w, h, u) {
      sky(c, w, h, '#0d2a33', '#081a22', '#05121a');
      glow(c, w * 0.4, 0, u * 60, '110,170,170', 0.18);
      hills(c, w, h, h * 0.82, u * 3, 4, 2, '#1c2a2c');
    },
    draw(c, w, h, u, t) {
      for (let i = 0; i < 5; i++) { // kelp sways slowly
        const x = w * (0.08 + i * 0.21);
        line(c, '#22402e', u * 1.6, () => { c.moveTo(x, h); c.quadraticCurveTo(x + sin(t * 0.4 + i) * u * 8, h * 0.6, x + sin(t * 0.3 + i * 2) * u * 5, h * (0.3 + (i % 2) * 0.1)); });
      }
      const x = w * 0.5, y = h * 0.84, breath = 1 + 0.04 * sin(t * 0.5);
      oval(c, x + u * 22, y, u * 7, u * 5, '#56614a');
      oval(c, x, y, u * 22, u * 10 * breath, '#5e4c32');
      oval(c, x - u * 2, y - u * 9 * breath, u * 7, u * 3.4, '#6f5a3a');
      for (let i = 0; i < 5; i++) {
        const k = t * 0.03 + i * 1.3, jx = w * (0.15 + i * 0.18) + sin(k) * u * 10, jy = h * (0.25 + (i % 3) * 0.12) + sin(t * 0.2 + i) * u * 4;
        glow(c, jx, jy, u * 12, '170,130,225', 0.22);
        oval(c, jx, jy, u * 5, u * 3.6, 'rgba(180,140,225,.55)');
      }
      for (let i = 0; i < 6; i++) {
        const k = mod(t * 0.05 + i / 6, 1);
        fade(c, sin(k * Math.PI) * 0.5, () => oval(c, x - u * 30 + i * u * 2, y - k * h * 0.5, u * 1.2, u * 1.2, '#9cc6cc'));
      }
    },
  },

  globe: {
    world: 'globe',
    back(c, w, h, u) {
      sky(c, w, h, '#1c1a26', '#16141e', '#110f16');
      fill(c, '#2a1d19', () => c.rect(0, h * 0.78, w, h * 0.22));
      fill(c, '#1a2650', () => c.rect(w * 0.1, h * 0.06, u * 26, u * 34));
      moon(c, w * 0.1 + u * 8, h * 0.06 + u * 9, u * 4);
    },
    draw(c, w, h, u, t) {
      const x = w * 0.5, y = h * 0.5, r = min(w, h) * 0.3;
      fill(c, '#4b3129', () => c.rect(x - r * 0.85, y + r * 0.55, r * 1.7, r * 0.5));
      fill(c, '#c8a060', () => c.rect(x - r * 0.9, y + r * 0.62, r * 1.8, u * 1.5));
      glow(c, x, y + r * 0.2, r * 0.9, '255,190,120', 0.12);
      fill(c, '#d3d8e2', () => c.ellipse(x, y + r * 0.5, r * 0.8, r * 0.16, 0, 0, Math.PI * 2));
      const turn = t * 0.4; // the carousel in the middle
      fill(c, '#a3474a', () => { c.moveTo(x - r * 0.3, y + r * 0.2); c.lineTo(x, y - r * 0.05); c.lineTo(x + r * 0.3, y + r * 0.2); });
      for (let i = 0; i < 6; i++) {
        const a = turn + i * Math.PI / 3, front = sin(a) > 0;
        oval(c, x + cos(a) * r * 0.25, y + r * (0.4 + 0.04 * sin(t + i)), r * 0.05, r * 0.035, front ? '#e0d6c8' : '#8e8792');
      }
      for (let i = 0; i < 40; i++) { // falling snow inside the glass
        const k = mod(t * 0.03 + i * 0.37, 1), a = i * 2.4, d = Math.sqrt((i + 0.5) / 40) * r * 0.85;
        fade(c, 0.5, () => oval(c, x + cos(a + t * 0.05) * d, y - r * 0.8 + k * r * 1.3, u * 0.6, u * 0.6, '#dfe3ec'));
      }
      line(c, 'rgba(200,210,235,.35)', u * 0.8, () => c.arc(x, y, r, Math.PI * 0.78, Math.PI * 2.22));
    },
  },
});

// Where and how the song title moves: [motion, height across, height upright].
const TITLES = {
  dragon: ['fall', 0.9, 0.78],
  fireflies: ['fall', 0.14, 0.13],
  sheep: ['float', 0.16, 0.2],
  mushrooms: ['fall', 0.18, 0.2],
  train: ['band', 0.93, 0.92],
  whale: ['rise', 0.13, 0.12],
  fox: ['fall', 0.15, 0.36],
  lighthouse: ['float', 0.93, 0.93],
  space: ['float', 0.9, 0.88],
  sleigh: ['band', 0.92, 0.9],
  owls: ['fall', 0.92, 0.12],
  balloons: ['rise', 0.12, 0.09],
  pond: ['float', 0.1, 0.09],
  nighttrain: ['band', 0.94, 0.08],
  polarbears: ['float', 0.1, 0.94],
  dinos: ['fall', 0.1, 0.09],
  treehouse: ['fall', 0.94, 0.09],
  turtle: ['rise', 0.12, 0.12],
  lanterns: ['rise', 0.94, 0.94],
  hedgehogs: ['fall', 0.12, 0.12],
  kitten: ['float', 0.93, 0.84],
  koalas: ['fall', 0.93, 0.9],
  sailboat: ['float', 0.1, 0.1],
  penguins: ['float', 0.11, 0.11],
  unicorn: ['rise', 0.12, 0.13],
  burrow: ['float', 0.10, 0.10],
  porthole: ['float', 0.94, 0.10],
  hotspring: ['float', 0.12, 0.11],
  islands: ['float', 0.11, 0.1],
  jars: ['float', 0.1, 0.09],
  cave: ['float', 0.93, 0.14],
  reef: ['rise', 0.1, 0.09],
  globe: ['float', 0.1, 0.09],
};
function lines(c, text, width) {
  const rows = [];
  for (const word of text.split(' ')) {
    const longer = rows.length ? `${rows.at(-1)} ${word}` : word;
    if (rows.length && c.measureText(longer).width <= width) rows[rows.length - 1] = longer;
    else rows.push(word);
  }
  return rows;
}
// age counts from the start of the title, gone from its end. Both in seconds.
// The title stays below the line at top, where the room climate ends.
export function drawTitle(c, name, w, h, t, text, age, gone, still, top = 0) {
  const visible = still ? 1 : 1 - max(0, gone) / 2.5;
  if (!text || age < 0 || visible <= 0) return;
  const [motion, across, upright] = TITLES[name];
  const u = min(w, h) / 100, size = u * (h > w ? 8 : 6);
  const sway = still ? 0 : u * 1.3, pitch = size * 1.25;
  // Highest and lowest base line that keep the letters inside.
  const first = top + size * 0.95 + sway, last = h - size * 0.35 - sway;
  const wanted = h * (h > w ? upright : across);
  c.save();
  c.font = `600 ${size}px ui-rounded,system-ui,sans-serif`;
  c.fillStyle = '#ecd2a4';
  c.textAlign = 'left';
  if (motion === 'band' && !still) {
    const width = c.measureText(text).width + w;
    const x = w * 0.8 - mod(age * u * 3.4, width);
    const y = max(first, wanted);
    c.globalAlpha = 0.8 * min(1, age / 2.5) * visible;
    c.fillText(text, x, y);
    c.fillText(text, x + width, y);
    c.restore();
    return;
  }
  const rows = lines(c, text, w * 0.86).slice(0, max(1, min(4, Math.floor((last - first) / pitch) + 1)));
  const half = (rows.length - 1) / 2 * pitch;
  const y = max(first + half, min(last - half, wanted));
  const drop = min(u * 26, y - half - first); // letters do not fall through the climate either
  let n = 0;
  rows.forEach((row, i) => {
    let x = (w - c.measureText(row).width) / 2;
    const base = y + i * pitch - half;
    for (const letter of row) {
      const delay = (n * 7 % 11) * 0.22 + n * 0.04;
      const shown = still ? 1 : max(0, min(1, (age - delay) / (motion === 'float' ? 2.5 : 5)));
      const rest = (1 - shown) ** 3;
      let dx = 0, dy = still ? 0 : sin(t * 0.45 + n * 0.32) * u * (motion === 'float' ? 1.3 : 0.5);
      if (motion === 'fall') {
        dy -= rest * drop;
        dx = sin(t * 0.8 + n) * u * 3 * rest;
      }
      if (motion === 'rise') {
        dy += rest * u * 26;
        dx = sin(t * 0.8 + n) * u * 3 * rest;
      }
      c.globalAlpha = 0.82 * shown * visible;
      c.fillText(letter, x + dx, base + dy + (1 - visible) * u * 8);
      x += c.measureText(letter).width;
      n++;
    }
  });
  c.restore();
}

// Loaded with the version of this file, so that both always fit together.
async function build(world) {
  const worlds = await import(`./dreams.mjs${new URL(import.meta.url).search}`);
  return worlds[world]();
}

const FRAME = 1000 / 24;
const LONGEST = 1600; // pixels; the baby monitor needs its CPU for detection

// Draws a scene until the returned function is called. A still image with reduced motion.
// title() returns the song that is playing, or an empty text. top() returns how
// much space the room climate takes at the upper edge, in CSS pixels. post() returns
// the golden jar of the family for the scene 'jars', or nothing: { dream, fresh, open }.
// spot() hears where it stands, as in dreams.mjs.
export function play(canvas, name, title = () => '', top = () => 0, post = () => null, spot = () => {}) {
  const scene = scenes[name];
  const c = canvas.getContext('2d', { alpha: false });
  const still = window.matchMedia('(prefers-reduced-motion: reduce)');
  const back = document.createElement('canvas');
  let quality = 1, slow = 0, last = 0, started, frame, watch;
  let song = '', since = 0, old = '', gone = 0, edge = 0, letter = 'null';
  let world, born, stopped = false;

  const paint = t => {
    const { width: w, height: h } = canvas;
    const mail = post();
    letter = JSON.stringify(mail);
    const picture = world?.draw(w, h, t, mail);
    let golden = picture?.golden;
    // A still image counts as faded in, also once motion is allowed again.
    if (picture && still.matches) born = -2;
    else if (picture) born ??= t;
    const shown = !picture ? 0 : still.matches ? 1 : min(1, (t - born) / 2);
    if (shown < 1) {
      c.drawImage(back, 0, 0);
      const flat = scene.draw(c, w, h, min(w, h) / 100, t, mail);
      if (shown < 0.5) golden = flat;
    }
    spot(mail && golden || null);
    if (shown) fade(c, shown, () => c.drawImage(picture, 0, 0, w, h));
    const now = title();
    if (now !== song) {
      old = song;
      gone = t;
      song = now;
      since = old ? t + 1.5 : t; // the old title fades first
    }
    edge = top();
    const above = edge * h / (canvas.clientHeight || h);
    if (!still.matches) drawTitle(c, name, w, h, t, old, 99, t - gone, false, above);
    drawTitle(c, name, w, h, t, song, still.matches ? 0 : t - since, 0, still.matches, above);
  };
  const resize = () => {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width || !height) return;
    const scale = quality * min(2, window.devicePixelRatio || 1, LONGEST / max(width, height));
    const w = back.width = canvas.width = Math.round(width * scale);
    const h = back.height = canvas.height = Math.round(height * scale);
    scene.back(back.getContext('2d'), w, h, min(w, h) / 100);
    paint(still.matches ? 24 : started === undefined ? 0 : (last - started) / 1000);
    canvas.hidden = false;
  };
  const tick = now => {
    frame = requestAnimationFrame(tick);
    if (now - last < FRAME - 4) return;
    // A device that keeps missing frames gets a coarser picture instead of a warm battery.
    slow = last && now - last > FRAME * 2 && now - last < 1000 ? slow + 1 : max(0, slow - 0.2);
    started ??= now;
    last = now;
    if (slow > 12 && quality > 0.5) {
      quality -= 0.25;
      slow = 0;
      resize();
    } else if (slow > 12 && world) {
      // Still too slow at the coarsest step: the flat picture costs far less.
      world.end();
      world = null;
      slow = 0;
      paint((now - started) / 1000);
    } else paint((now - started) / 1000);
  };
  const begin = () => {
    cancelAnimationFrame(frame);
    clearInterval(watch);
    if (still.matches) {
      resize();
      // Only a new song, more or less room for it, or the golden jar redraws the still picture.
      watch = setInterval(() => { if (title() !== song || top() !== edge || JSON.stringify(post()) !== letter) resize(); }, 1000);
    }
    else frame = requestAnimationFrame(tick);
  };
  const observer = new ResizeObserver(resize);
  canvas.hidden = false;
  resize();
  observer.observe(canvas);
  still.addEventListener?.('change', begin);
  begin();
  if (scene.world) {
    build(scene.world).then(built => {
      if (stopped) return built.end();
      world = built;
      if (still.matches) resize();
    }).catch(() => {}); // the flat picture stays
  }
  return () => {
    stopped = true;
    world?.end();
    cancelAnimationFrame(frame);
    clearInterval(watch);
    observer.disconnect();
    still.removeEventListener?.('change', begin);
  };
}
