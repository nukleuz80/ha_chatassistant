// Lowers steady background noise in the sound for the parent devices. The
// detection never hears this version, it keeps the untouched microphone.
const SIZE = 512, HOP = 256, BINS = SIZE / 2 + 1;
const WINDOW = Float64Array.from({ length: SIZE }, (_, i) => Math.sin(Math.PI * i / SIZE));
// Two squared windows overlap and add up to one.
const SCALE = 1 / SIZE;
// Steady sound above about -30 dBFS is no hiss. It passes nearly unchanged.
const LOUDEST = 1e-3 * (SIZE / 2) * (SIZE / 2);
const PARTS = 16;

const COS = Float64Array.from({ length: SIZE / 2 }, (_, i) => Math.cos(2 * Math.PI * i / SIZE));
const SIN = Float64Array.from({ length: SIZE / 2 }, (_, i) => Math.sin(2 * Math.PI * i / SIZE));
const ORDER = Uint16Array.from({ length: SIZE }, (_, i) => {
  let out = 0;
  for (let bit = 1, from = SIZE >> 1; from; bit <<= 1, from >>= 1) if (i & bit) out |= from;
  return out;
});

// In place, without scaling. sign -1 is the way there, 1 the way back.
function fft(re, im, sign) {
  for (let i = 0; i < SIZE; i++) {
    const j = ORDER[i];
    if (j <= i) continue;
    let keep = re[i]; re[i] = re[j]; re[j] = keep;
    keep = im[i]; im[i] = im[j]; im[j] = keep;
  }
  for (let half = 1; half < SIZE; half *= 2) {
    const step = SIZE / 2 / half;
    for (let start = 0; start < SIZE; start += 2 * half) {
      for (let k = 0; k < half; k++) {
        const a = start + k, b = a + half;
        const c = COS[k * step], s = sign * SIN[k * step];
        const x = re[b] * c - im[b] * s, y = re[b] * s + im[b] * c;
        re[b] = re[a] - x; im[b] = im[a] - y;
        re[a] += x; im[a] += y;
      }
    }
  }
}

class BabyphoneListen extends AudioWorkletProcessor {
  constructor({ processorOptions = {} } = {}) {
    super();
    // Never silent: quiet sounds and a living connection stay audible.
    this.floor = processorOptions.strong ? 0.1 : 0.25;
    this.excess = processorOptions.strong ? 3 : 2;
    this.input = new Float64Array(SIZE);
    this.output = new Float64Array(SIZE);
    this.re = new Float64Array(SIZE);
    this.im = new Float64Array(SIZE);
    this.power = new Float64Array(BINS);
    this.noise = new Float64Array(BINS);
    this.clean = new Float64Array(BINS);
    this.lowest = new Float64Array(BINS).fill(Infinity);
    this.history = [];
    this.ready = new Float32Array(HOP);
    this.fill = 0;
    this.frames = 0;
    this.warm = 0;
    this.beat = 0;
    this.signal = false;
  }

  process(inputs, outputs) {
    const channel = inputs[0][0], out = outputs[0][0];
    if (!channel || !out) return true;
    for (let i = 0; i < channel.length; i++) {
      out[i] = this.ready[this.fill];
      this.input[SIZE - HOP + this.fill] = channel[i];
      if (channel[i]) this.signal = true;
      if (++this.fill === HOP) {
        this.fill = 0;
        this.frame();
      }
    }
    // The card returns to the untouched sound when these stop.
    this.beat += channel.length;
    if (this.beat >= sampleRate / 2) {
      this.beat = 0;
      this.port.postMessage(this.signal);
      this.signal = false;
    }
    return true;
  }

  frame() {
    const { input, output, re, im } = this;
    // Silence before the microphone starts is no quiet room. Later it is: some
    // devices cut the pauses between sounds, then there is no noise to lower.
    if (this.warm || input.some(Boolean)) this.warm++;
    for (let i = 0; i < SIZE; i++) {
      re[i] = input[i] * WINDOW[i];
      im[i] = 0;
    }
    fft(re, im, -1);
    if (this.warm) this.learn();
    for (let k = 0; k < BINS; k++) {
      const gain = this.gain(k, re[k] * re[k] + im[k] * im[k]);
      re[k] *= gain; im[k] *= gain;
      if (k && k < SIZE / 2) {
        re[SIZE - k] = re[k];
        im[SIZE - k] = -im[k];
      }
    }
    fft(re, im, 1);
    for (let i = 0; i < SIZE; i++) output[i] += re[i] * WINDOW[i] * SCALE;
    for (let i = 0; i < HOP; i++) this.ready[i] = output[i];
    output.copyWithin(0, HOP);
    output.fill(0, SIZE - HOP);
    input.copyWithin(0, HOP);
  }

  // The quietest moment of the last eight seconds is the background. Crying,
  // barking and speech have gaps, a fan does not.
  learn() {
    const { re, im, power, lowest, noise } = this;
    for (let k = 0; k < BINS; k++) {
      const now = re[k] * re[k] + im[k] * im[k];
      power[k] = this.warm > 1 ? 0.8 * power[k] + 0.2 * now : now;
      if (this.warm > 20 && power[k] < lowest[k]) lowest[k] = power[k];
    }
    if (this.warm <= 20 || ++this.frames % Math.round(sampleRate / 2 / HOP)) return;
    this.history.push(lowest.slice());
    if (this.history.length > PARTS) this.history.shift();
    lowest.fill(Infinity);
    let total = 0;
    for (let k = 0; k < BINS; k++) {
      let least = Infinity;
      for (const part of this.history) if (part[k] < least) least = part[k];
      total += noise[k] = least * this.excess;
    }
    if (total > LOUDEST) for (let k = 0; k < BINS; k++) noise[k] *= LOUDEST / total;
  }

  // Smoothed over time, or single tones would twitter in the background.
  gain(k, now) {
    const noise = this.noise[k];
    if (!noise) return 1;
    const ratio = 0.94 * this.clean[k] / noise + 0.06 * Math.max(now / noise - 1, 0);
    const gain = Math.max(this.floor, ratio / (1 + ratio));
    this.clean[k] = gain * gain * now;
    return gain;
  }
}
registerProcessor('babyphone-listen', BabyphoneListen);
