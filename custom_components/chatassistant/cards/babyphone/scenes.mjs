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

// Where and how the song title moves: [motion, height across, height upright].
const TITLES = {
  dragon: ['fall', 0.9, 0.78],
  fireflies: ['fall', 0.14, 0.13],
  sheep: ['float', 0.16, 0.2],
  mushrooms: ['fall', 0.18, 0.2],
  train: ['band', 0.93, 0.92],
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
export function drawTitle(c, name, w, h, t, text, age, gone, still) {
  const visible = still ? 1 : 1 - max(0, gone) / 2.5;
  if (!text || age < 0 || visible <= 0) return;
  const [motion, across, upright] = TITLES[name];
  const u = min(w, h) / 100, size = u * (h > w ? 8 : 6);
  const y = h * (h > w ? upright : across);
  c.save();
  c.font = `600 ${size}px ui-rounded,system-ui,sans-serif`;
  c.fillStyle = '#ecd2a4';
  c.textAlign = 'left';
  if (motion === 'band' && !still) {
    const width = c.measureText(text).width + w;
    const x = w * 0.8 - mod(age * u * 3.4, width);
    c.globalAlpha = 0.8 * min(1, age / 2.5) * visible;
    c.fillText(text, x, y);
    c.fillText(text, x + width, y);
    c.restore();
    return;
  }
  const rows = lines(c, text, w * 0.86).slice(0, 4);
  let n = 0;
  rows.forEach((row, i) => {
    let x = (w - c.measureText(row).width) / 2;
    const base = y + (i - (rows.length - 1) / 2) * size * 1.25;
    for (const letter of row) {
      const delay = (n * 7 % 11) * 0.22 + n * 0.04;
      const shown = still ? 1 : max(0, min(1, (age - delay) / (motion === 'fall' ? 5 : 2.5)));
      const rest = (1 - shown) ** 3;
      let dx = 0, dy = still ? 0 : sin(t * 0.45 + n * 0.32) * u * (motion === 'float' ? 1.3 : 0.5);
      if (motion === 'fall') {
        dy -= rest * u * 26;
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

const FRAME = 1000 / 24;
const LONGEST = 1600; // pixels; the baby monitor needs its CPU for detection

// Draws a scene until the returned function is called. A still image with reduced motion.
// title() returns the song that is playing, or an empty text.
export function play(canvas, name, title = () => '') {
  const scene = scenes[name];
  const c = canvas.getContext('2d', { alpha: false });
  const still = window.matchMedia('(prefers-reduced-motion: reduce)');
  const back = document.createElement('canvas');
  let quality = 1, slow = 0, last = 0, started, frame, watch;
  let song = '', since = 0, old = '', gone = 0;

  const paint = t => {
    const { width: w, height: h } = canvas;
    c.drawImage(back, 0, 0);
    scene.draw(c, w, h, min(w, h) / 100, t);
    const now = title();
    if (now !== song) {
      old = song;
      gone = t;
      song = now;
      since = old ? t + 1.5 : t; // the old title fades first
    }
    if (!still.matches) drawTitle(c, name, w, h, t, old, 99, t - gone);
    drawTitle(c, name, w, h, t, song, still.matches ? 0 : t - since, 0, still.matches);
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
    } else paint((now - started) / 1000);
  };
  const begin = () => {
    cancelAnimationFrame(frame);
    clearInterval(watch);
    if (still.matches) {
      resize();
      // Only a new song redraws the still picture.
      watch = setInterval(() => { if (title() !== song) resize(); }, 2000);
    }
    else frame = requestAnimationFrame(tick);
  };
  const observer = new ResizeObserver(resize);
  canvas.hidden = false;
  resize();
  observer.observe(canvas);
  still.addEventListener?.('change', begin);
  begin();
  return () => {
    cancelAnimationFrame(frame);
    clearInterval(watch);
    observer.disconnect();
    still.removeEventListener?.('change', begin);
  };
}
