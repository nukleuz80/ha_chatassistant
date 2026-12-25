const CA_STT_RATE = 16000;
export const CA_STT_FRAME = 320; // 20 ms at 16 kHz

// Streaming downsampler (box filter + fractional step): good enough for speech
export class CaResampler {
  constructor(inRate, outRate = CA_STT_RATE) {
    this.ratio = inRate / outRate;
    this._rest = new Float32Array(0);
    this._pos = 0;
  }

  process(input) {
    const data = new Float32Array(this._rest.length + input.length);
    data.set(this._rest, 0);
    data.set(input, this._rest.length);
    const r = this.ratio;
    if (r <= 1) {
      this._rest = new Float32Array(0);
      return data;
    }
    const out = new Float32Array(Math.floor((data.length - this._pos) / r) + 1);
    let n = 0;
    let pos = this._pos;
    while (pos + r <= data.length) {
      const s = Math.floor(pos);
      const e = Math.min(data.length, Math.floor(pos + r));
      let sum = 0;
      for (let i = s; i < e; i++) sum += data[i];
      out[n++] = sum / Math.max(1, e - s);
      pos += r;
    }
    const keep = Math.floor(pos);
    this._rest = data.slice(keep);
    this._pos = pos - keep;
    return out.subarray(0, n);
  }
}

// Voice activity detection on 20 ms frames. The noise floor is the quietest
// level of the last 3 s ("minimum statistics"): words always have short gaps,
// so it follows a fan or TV switched on mid-call, yet stays put while talking.
// feed() returns events: {type:'start', frames:[…pre-roll]}, {type:'frame',
// frame}, {type:'end', reason:'silence'|'max'}.
export class CaVad {
  constructor(opts = {}) {
    this.startFrames = opts.startFrames || 4; // 80 ms of speech to start
    this.hangFrames = opts.hangFrames || 40; // 800 ms of silence to end
    this.maxFrames = opts.maxFrames || 750; // 15 s per sentence at most
    this.prerollFrames = opts.prerollFrames || 15; // 300 ms before the start
    this.minLevel = opts.minLevel ?? -52; // dBFS, never treat quieter as speech
    this.margin = opts.margin ?? 11; // dB above the noise floor
    this.window = opts.window || 150; // frames for the noise floor (3 s)
    this.warmup = opts.warmup || 10; // frames before the first decision
    this.floor = -100;
    this.speaking = false;
    this._levels = [];
    this._loud = 0;
    this._quiet = 0;
    this._count = 0;
    this._preroll = [];
  }

  static level(frame) {
    let sum = 0;
    for (let i = 0; i < frame.length; i++) sum += frame[i] * frame[i];
    const rms = Math.sqrt(sum / Math.max(1, frame.length));
    return rms > 0 ? 20 * Math.log10(rms) : -100;
  }

  feed(frame) {
    const db = CaVad.level(frame);
    const events = [];
    this._levels.push(db);
    if (this._levels.length > this.window) this._levels.shift();
    let floor = 0;
    for (const l of this._levels) floor = Math.min(floor, l);
    this.floor = floor;
    if (this._levels.length < this.warmup) return events;
    const startLevel = Math.max(this.minLevel, floor + this.margin);
    const keepLevel = Math.max(this.minLevel - 3, floor + this.margin - 4);
    if (!this.speaking) {
      this._preroll.push(frame);
      if (this._preroll.length > this.prerollFrames + this.startFrames) this._preroll.shift();
      this._loud = db > startLevel ? this._loud + 1 : 0;
      if (this._loud >= this.startFrames) {
        this.speaking = true;
        this._quiet = 0;
        this._count = this._preroll.length;
        events.push({ type: 'start', frames: this._preroll.slice() });
        this._preroll = [];
      }
      return events;
    }
    this._count += 1;
    events.push({ type: 'frame', frame });
    this._quiet = db > keepLevel ? 0 : this._quiet + 1;
    if (this._quiet >= this.hangFrames) {
      events.push({ type: 'end', reason: 'silence' });
      this._reset();
    } else if (this._count >= this.maxFrames) {
      events.push({ type: 'end', reason: 'max' });
      this._reset();
      // Still talking: the next sentence starts right away
      this._loud = this.startFrames - 1;
    }
    return events;
  }

  _reset() {
    this.speaking = false;
    this._loud = 0;
    this._quiet = 0;
    this._count = 0;
    this._preroll = [];
  }
}

export function caFloatToPcm16(frames) {
  let len = 0;
  for (const f of frames) len += f.length;
  const out = new Int16Array(len);
  let o = 0;
  for (const f of frames) {
    for (let i = 0; i < f.length; i++) {
      const v = Math.max(-1, Math.min(1, f[i]));
      out[o++] = v < 0 ? v * 0x8000 : v * 0x7fff;
    }
  }
  return out;
}

