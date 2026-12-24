// Lullabies and nature sounds for the baby monitor, generated without audio files.
// Loaded only when such a sound starts. Sources of all melodies: SONGS.md.
// A note is name, accidental, octave and length in sixteenths: 'bb4:6'.
// Chords share their bar evenly. The first bar of a song may be an upbeat without a chord.

const RATE = 22050;
const { PI, sin, cos, exp, min, max, random, round, sqrt } = Math;

export const songs = {
  brahms: { tempo: 66, bar: 12, notes: `g4:2 g4:2 | bb4:6 g4:2 g4:4 | bb4:4 r:4 g4:2 bb4:2 | eb5:4 d5:6 c5:2
    | c5:4 bb4:4 f4:2 g4:2 | ab4:4 f4:4 f4:2 g4:2 | ab4:4 r:4 f4:2 ab4:2 | d5:2 c5:2 bb4:4 d5:4 | eb5:4 r:4 eb4:2 eb4:2
    | eb5:8 c5:2 ab4:2 | bb4:8 g4:2 eb4:2 | ab4:4 bb4:4 c5:4 | bb4:8 eb4:2 eb4:2
    | eb5:8 c5:2 ab4:2 | bb4:8 g4:2 eb4:2 | ab4:4 g4:4 f4:4 | eb4:8`,
  chords: '- Eb Eb Eb Eb Bb7 Bb7 Bb7 Eb Ab Eb Bb7 Eb Ab Eb Bb7 Eb' },
  stars: { tempo: 72, bar: 12, notes: `f4:2 g4:2 | a4:4 a4:4 bb4:2 g4:2 | d5:2 c5:2 c5:4 a4:2 c5:2
    | c5:2 bb4:2 bb4:4 c5:2 bb4:2 | a4:8 f4:2 g4:2 | a4:4 a4:4 bb4:2 g4:2 | d5:2 c5:2 c5:4 a4:2 c5:2
    | c5:2 bb4:2 bb4:4 c5:2 bb4:2 | a4:8 c5:2 a4:2 | a4:2 g4:2 g4:4 d5:2 bb4:2 | bb4:2 a4:2 a4:4 c5:2 a4:2
    | a4:2 g4:2 g4:4 d5:2 bb4:2 | bb4:2 a4:2 a4:4 f4:2 g4:2 | a4:4 a4:4 bb4:2 g4:2 | d5:4 c5:4 a4:2 c5:2
    | c5:2 bb4:2 bb4:4 c5:2 bb4:2 | a4:8`,
  chords: '- F F Gm F F F Gm F C7 F C7 F F F C7 F' },
  kindlein: { tempo: 60, bar: 8, notes: `a4:4 g4:2 g4:2 | f4:4 r:2 f4:1 a4:1 | c5:2 c5:2 bb4:2 bb4:2 | a4:4 r:2 a4:2
    | bb4:2 bb4:2 g4:2 g4:2 | c5:2 c5:2 a4:2 a4:2 | bb4:2 bb4:2 g4:2 g4:2 | c5:2 c5:2 a4:4
    | bb4:4 g4:2 g4:2 | f4:4 r:4`,
  chords: 'F,C7 F F,C7 F C7 F C7 F C7 F' },
  moon: { tempo: 66, bar: 16, notes: `f4:4 | g4:4 f4:4 bb4:4 a4:4 | g4:8 f4:4 a4:4 | a4:4 a4:4 d5:4 c5:4 | bb4:8 a4:4 a4:4
    | a4:4 a4:4 bb4:4 a4:4 | g4:12 f4:4 | g4:4 f4:4 bb4:4 a4:4 | g4:8 f4:4 a4:4 | a4:4 a4:4 d5:4 c5:4 | bb4:8 a4:4 a4:4
    | a4:4 a4:4 bb4:4 a4:4 | g4:4 g4:4 f4:8`,
  chords: '- C7,F,Bb,F C7,C7,F,F F,F,Bb,F C7,C7,F,F Dm,Dm,Gm,F C7 C7,F,Bb,F C7,C7,F,F F,F,Bb,F C7,C7,F,F Dm,Dm,Gm,F C7,C7,F,F' },
  flowers: { tempo: 72, bar: 16, notes: `d4:4 | g4:6 a4:2 b4:4 a4:4 | g4:8 f#4:4 g4:4 | a4:2 b4:2 c5:4 b4:2 a4:2 g4:4 | a4:8 r:4 d4:4
    | g4:6 a4:2 b4:4 a4:4 | g4:8 f#4:4 g4:4 | a4:2 b4:2 c5:4 b4:2 a4:2 g4:4 | a4:8 r:4 b4:2 c5:2
    | d5:4 b4:4 c5:4 d5:4 | e5:6 d5:2 c5:4 a4:2 b4:2 | c5:4 c5:4 b4:4 d5:4 | a4:8 r:8
    | d5:6 b4:2 a4:8 | b4:6 a4:2 g4:2 a4:2 b4:2 c5:2 | d5:4 g4:2 a4:2 b4:4 a4:4 | g4:8 r:4`,
  chords: '- G,G,G,D7 G,G,D7,G D7,D7,G,G D7 G,G,G,D7 G,G,D7,G D7,D7,G,G D7 G C,C,Am,Am D7,D7,G,G D7 G,G,D7,D7 G G,G,G,D7 G' },
  prince: { tempo: 78, bar: 12, notes: `f#4:2 g4:2 f#4:2 e4:2 d4:2 e4:2 | d4:4 r:8 | d4:2 g4:2 g4:2 g4:2 a4:2 b4:2 | a4:4 r:8
    | e4:2 d#4:2 e4:2 e4:2 d#4:2 e4:2 | g4:4 r:8 | f#4:2 f#4:2 f#4:2 g4:2 f#4:2 g4:2 | a4:4 r:8
    | b4:2 b4:2 b4:2 b4:2 a#4:2 b4:2 | d5:4 r:8 | a4:2 a4:2 a4:2 a4:2 g#4:2 a4:2 | d5:4 r:8
    | g4:2 a4:2 g4:2 f#4:2 g4:2 a4:2 | e4:4 r:8 | f#4:2 g4:2 f#4:2 e4:2 d4:2 e4:2 | d4:4 r:6 f#4:2
    | a4:7 g#4:1 g4:1 f#4:1 g4:1 e4:1 | d4:4 r:8`,
  chords: 'D,A7 D G D A7 A7 D D G G D D Em,D A7 D,A7 D D,A7 D' },
  twinkle: { tempo: 76, bar: 16, notes: `c4:4 c4:4 g4:4 g4:4 | a4:4 a4:4 g4:8 | f4:4 f4:4 e4:4 e4:4 | d4:4 d4:4 c4:8
    | g4:4 g4:4 f4:4 f4:4 | e4:4 e4:4 d4:8 | g4:4 g4:4 f4:4 f4:4 | e4:4 e4:4 d4:8
    | c4:4 c4:4 g4:4 g4:4 | a4:4 a4:4 g4:8 | f4:4 f4:4 e4:4 e4:4 | d4:4 d4:4 c4:8`,
  chords: 'C F,C F,C G7,C C,F C,G7 C,F C,G7 C F,C F,C G7,C' },
  tired: { tempo: 50, bar: 8, notes: `f4:6 f4:2 | f4:2 f4:2 e4:2 f4:2 | a4:4 g4:2 r:2 | g4:6 g4:2 | g4:2 g4:2 f4:2 g4:2 | bb4:4 a4:2 r:2
    | a4:6 a4:2 | a4:2 a4:2 g4:2 f4:2 | d5:4 r:4 | c5:6 a4:2 | c5:2 bb4:2 d4:2 e4:2 | f4:4 r:4`,
  chords: 'F F C7 C7 C7 F F F Bb F C7 F' },
  jacques: { tempo: 76, bar: 16, notes: `f4:4 g4:4 a4:4 f4:4 | f4:4 g4:4 a4:4 f4:4 | a4:4 bb4:4 c5:8 | a4:4 bb4:4 c5:8
    | c5:2 d5:2 c5:2 bb4:2 a4:4 f4:4 | c5:2 d5:2 c5:2 bb4:2 a4:4 f4:4 | f4:4 c4:4 f4:8 | f4:4 c4:4 f4:8`,
  chords: 'F,C7,F,F F,C7,F,F F,C7,F,F F,C7,F,F F,C7,F,F F,C7,F,F F,C7,F,F F,C7,F,F' },
  lune: { tempo: 80, bar: 16, notes: `g4:4 g4:4 g4:4 a4:4 | b4:8 a4:8 | g4:4 b4:4 a4:4 a4:4 | g4:12 r:4
    | g4:4 g4:4 g4:4 a4:4 | b4:8 a4:8 | g4:4 b4:4 a4:4 a4:4 | g4:12 r:4
    | a4:4 a4:4 a4:4 a4:4 | e4:8 e4:8 | a4:4 g4:4 f#4:4 e4:4 | d4:12 r:4
    | g4:4 g4:4 g4:4 a4:4 | b4:8 a4:8 | g4:4 b4:4 a4:4 a4:4 | g4:12 r:4`,
  chords: 'G G,D7 G,D7 G G G,D7 G,D7 G D7 Am D7 D7 G G,D7 G,D7 G' },
  land: { tempo: 66, bar: 12, notes: `c4:2 c4:2 c4:2 | f4:4 a4:4 g4:2 f4:2 | g4:4 r:2 c4:2 c4:2 c4:2 | f4:4 a4:4 g4:2 f4:2 | g4:4 r:2 a4:2 f4:2 g4:2
    | a4:2 c5:2 bb4:2 a4:2 g4:2 f4:2 | g4:2 bb4:2 a4:2 g4:2 f4:2 g4:2 | a4:4 r:2 a4:2 f4:2 g4:2
    | a4:2 c5:2 bb4:2 a4:2 g4:2 f4:2 | g4:2 bb4:2 a4:2 g4:2 f4:2 e4:2 | f4:4 r:2`,
  chords: '- F C7 F C7,F F C7 F F C7 F' },
  schubert: { tempo: 50, bar: 16, notes: `c5:4 eb5:4 bb4:3 c5:1 db5:4 | c5:2 c5:2 bb4:1 ab4:1 g4:1 ab4:1 bb4:4 eb4:4
    | c5:4 eb5:4 bb4:3 c5:1 db5:4 | c5:2 c5:2 bb4:1 c5:1 db5:1 bb4:1 ab4:4 r:4
    | bb4:6 bb4:2 c5:3 bb4:1 ab4:4 | eb5:4 db5:2 c5:2 bb4:4 eb4:4
    | c5:4 eb5:4 bb4:3 c5:1 db5:4 | c5:2 c5:2 bb4:1 c5:1 db5:1 bb4:1 ab4:4 r:4`,
  chords: 'Ab,Eb7 Ab,Eb7,Eb,Eb Ab,Eb7 Ab,Eb7,Ab,Ab Eb,Eb,Ab,Ab Ab,Ab,Eb,Eb7 Ab,Eb7 Ab,Eb7,Ab,Ab' },
};

// Partials as [ratio, level, decay per second], plus attack in seconds and octave.
export const tones = {
  box: { shift: 12, attack: 0.003, gain: 0.8, partials: [[1, 1, 2.6], [2.01, 0.12, 4], [5.4, 0.06, 11]] },
  harp: { shift: 0, attack: 0.005, gain: 0.7, partials: [[1, 1, 1.7], [2, 0.42, 2.6], [3, 0.2, 3.8], [4, 0.09, 5], [5, 0.04, 7]] },
  bells: { shift: 12, attack: 0.002, gain: 0.7, partials: [[1, 1, 1.9], [2.756, 0.2, 6], [5.404, 0.07, 14]] },
  piano: { shift: 0, attack: 0.018, gain: 0.85, partials: [[0.9993, 0.5, 1.5], [1.0007, 0.5, 1.8], [2.001, 0.24, 2.6], [3.004, 0.08, 4], [4.01, 0.03, 6]] },
  kalimba: { shift: 0, attack: 0.004, partials: [[1, 1, 3], [2, 0.08, 5], [5.9, 0.12, 22]] },
};

const STEPS = { c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11 };
const KINDS = { '': [0, 7, 12, 16], 7: [0, 10, 16, 19], m: [0, 7, 12, 15] };
const semitone = (name, sign) => STEPS[name] + (sign === '#' ? 1 : sign === 'b' ? -1 : 0);

// All notes of one verse as { at, note, level }, times in sixteenths, note as MIDI number.
export function arrange({ notes, chords, bar }) {
  const events = [];
  const bars = notes.split('|').map(text => text.trim().split(/\s+/));
  const harmony = chords.split(' ');
  let at = 0;
  bars.forEach((tokens, index) => {
    const start = at;
    for (const token of tokens) {
      const [, name, sign, octave, length] = /^([a-g]|r)([#b]?)(\d?):(\d+)$/.exec(token);
      if (name !== 'r') {
        events.push({ at, note: 12 * (Number(octave) + 1) + semitone(name, sign), level: at === start ? 1 : 0.86 });
      }
      at += Number(length);
    }
    if (harmony[index] === '-') return;
    const parts = harmony[index].split(',');
    const size = bar / parts.length;
    let count = 0, last;
    // One quiet, low chord note per quarter, starting with the root.
    for (let beat = 0; beat < at - start; beat += 4) {
      const chord = parts[Math.floor(beat / size)];
      if (chord !== last) count = 0;
      last = chord;
      const [, name, sign, kind] = /^([A-G])([#b]?)(m|7|)$/.exec(chord);
      const root = 48 + (semitone(name.toLowerCase(), sign) + 7) % 12 - 7;
      const pattern = KINDS[kind];
      events.push({ at: start + beat, note: root + pattern[count++ % 4], level: beat ? 0.26 : 0.36 });
    }
  });
  return { events, length: at };
}

function noteBuffer(ctx, tone, note) {
  const { attack, partials, shift, gain = 1 } = tones[tone];
  const pitch = 440 * 2 ** ((note + shift - 69) / 12);
  const buffer = ctx.createBuffer(1, round(2.6 * RATE), RATE);
  const samples = buffer.getChannelData(0);
  for (const [ratio, level, decay] of partials) {
    const step = 2 * PI * pitch * ratio / RATE;
    if (step > 0.9 * PI) continue;
    // High notes ring shorter and softer.
    const fall = decay * (pitch / 440) ** 0.35;
    let loud = 0.3 * gain * level * min(1, (700 / pitch) ** 0.4);
    const fade = exp(-fall / RATE);
    for (let i = 0; i < samples.length; i++, loud *= fade) samples[i] += loud * sin(step * i);
  }
  const end = samples.length;
  for (let i = 0; i < end; i++) samples[i] *= min(1, i / (attack * RATE), (end - i - 1) / (0.4 * RATE));
  return buffer;
}

// A quiet room: decaying, darkening noise.
function room(ctx) {
  // The impulse must have the rate of the audio context.
  const rate = ctx.sampleRate;
  const buffer = ctx.createBuffer(1, round(1.6 * rate), rate);
  const samples = buffer.getChannelData(0);
  let low = 0, energy = 0;
  for (let i = 0; i < samples.length; i++) {
    const t = i / rate;
    low += (0.5 - 0.25 * t) * (2 * random() - 1 - low);
    samples[i] = low * exp(-3.2 * t) * min(1, t * 60);
    energy += samples[i] ** 2;
  }
  for (let i = 0; i < samples.length; i++) samples[i] /= sqrt(energy);
  const reverb = ctx.createConvolver();
  reverb.normalize = false;
  reverb.buffer = buffer;
  return reverb;
}

// Plays like one audio source node. Each verse is scheduled on the audio clock,
// a silent source marks its end, so no timers and no long buffers are needed.
class SongSource {
  constructor(ctx, { sound, tone, shuffle, title }) {
    this.ctx = ctx;
    this.tone = Object.hasOwn(tones, tone) ? tone : 'box';
    this.title = title;
    this.playlist = sound === 'songs';
    this.shuffle = shuffle;
    this.list = this.playlist ? Object.keys(songs) : [sound];
    this.index = -1;
    this.buffers = new Map();
    this.out = ctx.createGain();
    this.dry = ctx.createGain();
    this.reverb = room(ctx);
    this.wet = ctx.createGain();
    this.wet.gain.value = 0.22;
    this.dry.connect(this.out);
    this.dry.connect(this.reverb).connect(this.wet).connect(this.out);
    this.clock = this.silence();
    this.clock.loop = true;
    this.clock.onended = () => {
      this.ended = true;
      this.cut(0);
      this.onended?.();
    };
  }

  connect(target) { return this.out.connect(target); }

  disconnect() {
    this.ended = true;
    this.cut(0);
    for (const node of [this.dry, this.reverb, this.wet, this.out]) node.disconnect();
  }

  silence() {
    const source = this.ctx.createBufferSource();
    source.buffer = this.quiet ??= this.ctx.createBuffer(1, RATE, RATE);
    source.connect(this.out);
    return source;
  }

  start(at) {
    this.clock.start(at);
    this.next(1, at + 0.8);
  }

  stop(at) { this.clock.stop(at); }

  skip(step) {
    if (this.ended) return;
    this.cut(0.5);
    this.next(step < 0 ? -1 : 1, this.ctx.currentTime + 0.7);
  }

  // Fade out everything of the current verse that is still scheduled.
  cut(seconds) {
    const { verse, ctx } = this;
    this.verse = null;
    if (!verse) return;
    const now = ctx.currentTime;
    verse.gain.gain.setValueAtTime(1, now);
    verse.gain.gain.linearRampToValueAtTime(0, now + seconds);
    verse.end.onended = null;
    for (const source of [verse.end, ...verse.sources]) source.stop(now + seconds);
  }

  next(step, at) {
    const { list } = this;
    this.index += step;
    if (this.index < 0) this.index = list.length - 1;
    if (this.index >= list.length) this.index = 0;
    if (!this.index && this.shuffle && step > 0) {
      const last = this.id;
      for (let i = list.length - 1; i > 0; i--) {
        const j = Math.floor(random() * (i + 1));
        [list[i], list[j]] = [list[j], list[i]];
      }
      // Never the same song twice in a row.
      if (list.length > 1 && list[0] === last) list.push(list.shift());
    }
    this.id = list[this.index];
    this.title?.(this.id);
    this.play(at, this.playlist ? 1 : 0);
  }

  play(at, again) {
    const { ctx } = this;
    const song = songs[this.id];
    const { events, length } = this.score?.id === this.id ? this.score
      : this.score = { id: this.id, ...arrange(song) };
    const beat = 15 / song.tempo;
    const gain = ctx.createGain();
    gain.connect(this.dry);
    const sources = events.map(event => {
      const source = ctx.createBufferSource();
      let buffer = this.buffers.get(event.note);
      if (!buffer) this.buffers.set(event.note, buffer = noteBuffer(ctx, this.tone, event.note));
      source.buffer = buffer;
      const level = ctx.createGain();
      level.gain.value = event.level;
      source.connect(level).connect(gain);
      source.onended = () => level.disconnect();
      source.start(at + event.at * beat);
      return source;
    });
    const end = this.silence();
    const stop = at + length * beat + 1.2;
    end.onended = () => {
      if (this.ended || this.verse?.end !== end) return;
      const start = max(stop, ctx.currentTime) + 0.3;
      this.verse = null;
      gain.disconnect();
      if (again || !this.playlist) this.play(start, again - 1);
      else this.next(1, start + 1);
    };
    end.start(at);
    end.loop = true;
    end.stop(stop);
    this.verse = { gain, end, sources };
  }
}

const SECONDS = 16;

// Each entry returns a function that yields the samples one by one.
const nature = {
  rain() {
    let low = 0, high = 0, drop = 0, phase = 0, step = 0;
    return () => {
      const white = 2 * random() - 1;
      low += 0.35 * (white - low);
      high += 0.04 * (low - high);
      if (random() < 45 / RATE) {
        drop = 0.1 + 0.25 * random() ** 3;
        step = 2 * PI * (900 + 1900 * random()) / RATE;
        phase = 0;
      }
      drop *= 0.9965;
      phase += step;
      return 0.6 * (low - high) + drop * sin(phase);
    };
  },
  // A resting mother's heart, 60 beats a minute, heard through the body.
  heart() {
    let low = 0, deep = 0;
    const thump = (t, pitch, level) => t < 0 ? 0
      : level * min(1, t * 70) * exp(-15 * t) * (sin(2 * PI * pitch * t) + 0.45 * sin(4 * PI * pitch * t) + 0.18 * sin(6 * PI * pitch * t));
    return i => {
      const t = i / RATE % 1;
      low += 0.02 * (2 * random() - 1 - low);
      deep += 0.05 * (low - deep);
      return thump(t - 0.05, 58, 1) + thump(t - 0.37, 72, 0.65) + 1.1 * deep * (1 + 0.5 * cos(2 * PI * (t - 0.25)));
    };
  },
  wind() {
    let low = 0, band = 0;
    return i => {
      // Whole periods per loop, so that the gusts continue across the seam.
      const turn = 2 * PI * i / RATE / SECONDS;
      const gust = 0.5 + 0.25 * sin(2 * turn) + 0.15 * sin(3 * turn + 1) + 0.1 * sin(7 * turn + 2);
      const f = 2 * sin(PI * (170 + 330 * gust) / RATE);
      low += f * band;
      band += f * (0.5 * (2 * random() - 1) - low - 0.7 * band);
      return low * (0.35 + 0.9 * gust);
    };
  },
  brook() {
    const bubbles = Array.from({ length: 8 }, () => ({ level: 0, phase: 0, step: 0 }));
    let low = 0, high = 0, turn = 0;
    return () => {
      low += 0.16 * (2 * random() - 1 - low);
      high += 0.03 * (low - high);
      if (random() < 38 / RATE) {
        const bubble = bubbles[turn++ % bubbles.length];
        bubble.level = 0.05 + 0.2 * random() ** 2;
        bubble.step = 2 * PI * (350 + 900 * random()) / RATE;
        bubble.phase = bubble.age = 0;
      }
      let sum = 0.45 * (low - high);
      for (const b of bubbles) {
        if (b.level < 0.001) continue;
        b.level *= 0.9985;
        b.step *= 1.00012;
        b.phase += b.step;
        b.age++;
        sum += b.level * min(1, b.age / 60) * sin(b.phase);
      }
      return sum;
    };
  },
  fire() {
    let low = 0, deep = 0, crack = 0, fall = 0, soft = 0;
    return i => {
      const white = 2 * random() - 1;
      low += 0.03 * (white - low);
      deep += 0.02 * (low - deep);
      if (random() < 9 / RATE) {
        crack = 0.1 + 0.5 * random() ** 3;
        fall = 1 - 1 / (RATE * (0.002 + 0.008 * random()));
      }
      crack *= fall;
      soft += 0.3 * (white * crack - soft);
      return 1.6 * deep * (1 + 0.25 * sin(2 * PI * 3 * i / RATE / SECONDS)) + 0.25 * low + soft;
    };
  },
  // Three crickets far away. Low, soft chirps, whole periods per loop.
  crickets() {
    let low = 0, deep = 0;
    const crickets = [[20, 0.1, 2450, 1], [13, 0.5, 2750, 0.6], [9, 0.8, 2200, 0.45]];
    return i => {
      const t = i / RATE;
      low += 0.06 * (2 * random() - 1 - low);
      deep += 0.02 * (low - deep);
      let sum = 1.3 * (low - deep) * (1 + 0.3 * sin(2 * PI * 2 * t / SECONDS));
      for (const [count, shift, pitch, level] of crickets) {
        const chirp = ((t * count / SECONDS + shift) % 1) * SECONDS / count;
        if (chirp > 0.24) continue;
        sum += 0.11 * level * sin(PI * chirp / 0.24) * sin(PI * chirp / 0.04) ** 2 * sin(2 * PI * pitch * t);
      }
      return sum;
    };
  },
  // Breathes in and out every four seconds, a little deeper on the way out.
  purr() {
    let low = 0, soft = 0;
    return i => {
      const t = i / RATE, breath = t / 4 % 1, out = breath >= 0.45;
      const part = out ? (breath - 0.45) / 0.55 : breath / 0.45;
      const swell = min(1, part * 6, (1 - part) * 6);
      const beat = t * (out ? 22 : 25) % 1;
      low += 0.09 * (2 * random() - 1 - low);
      soft += 0.12 * (low - soft);
      const pulse = exp(-7 * beat) * min(1, beat * 12);
      return (0.1 + swell * pulse * (out ? 1.6 : 1.25)) * (soft + 0.16 * sin(2 * PI * (out ? 88 : 100) * t));
    };
  },
  // A sleeping car: rolling wheels and two soft double beats at each rail joint.
  train() {
    let low = 0, deep = 0, knock = 0;
    const beats = [0, 0.17, 0.62, 0.79];
    return i => {
      const t = i / RATE, joint = t % 1.6, white = 2 * random() - 1;
      low += 0.035 * (white - low);
      deep += 0.02 * (low - deep);
      let hit = 0;
      for (const [k, at] of beats.entries()) {
        const age = joint - at;
        if (age >= 0) hit += (k % 2 ? 0.7 : 1) * min(1, age * 90) * exp(-22 * age);
      }
      knock += 0.08 * (white - knock);
      return 1.5 * deep * (1 + 0.2 * sin(2 * PI * 3 * t / SECONDS)) + 0.3 * low + hit * (0.5 * knock + 0.09 * sin(2 * PI * 75 * t));
    };
  },
};
export const sounds = Object.keys(nature);

function natureSource(ctx, sound) {
  const size = SECONDS * RATE, seam = RATE;
  const buffer = ctx.createBuffer(1, size, RATE);
  const samples = buffer.getChannelData(0);
  const sample = nature[sound]();
  const lead = Float32Array.from({ length: seam }, (_, i) => sample(size - seam + i));
  let energy = 0;
  for (let i = 0; i < size; i++) {
    samples[i] = sample(i);
    // Blend the end into what was played before the start: no gap, no click.
    const mix = max(0, (i - size + seam) / seam);
    if (mix) samples[i] = samples[i] * cos(mix * PI / 2) + lead[i - size + seam] * sin(mix * PI / 2);
    energy += samples[i] ** 2;
  }
  // Same loudness for all sounds, without hard peaks.
  const gain = 0.075 / sqrt(energy / size);
  for (let i = 0; i < size; i++) samples[i] = 0.8 * Math.tanh(samples[i] * gain / 0.8);
  const source = ctx.createBufferSource();
  source.buffer = buffer;
  source.loop = true;
  return source;
}

// options: sound (song id, nature sound or 'songs' for all), tone, shuffle, title(id)
export function create(ctx, options) {
  return Object.hasOwn(nature, options.sound) ? natureSource(ctx, options.sound) : new SongSource(ctx, options);
}
