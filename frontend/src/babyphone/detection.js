import { CA_VERSION } from '../header.js';

// A continuous run of loud samples triggers one alert per cooldown.
// A suspended tab must not count the time between samples as noise.
export class CaNoiseDetector {
  constructor({ sensitivity, duration, cooldown }) {
    this.threshold = 10 ** ((-10 - sensitivity * 0.5) / 20);
    this.duration = duration * 1000;
    this.cooldown = cooldown * 1000;
    this.next = 0;
  }

  rms(samples) {
    let power = 0;
    for (const value of samples) power += value * value;
    return Math.sqrt(power / samples.length);
  }

  loud(samples) {
    return this.rms(samples) >= this.threshold;
  }

  sample(samples, now) {
    if (now - this.last > 500) this.since = null;
    this.last = now;
    if (!this.loud(samples)) {
      this.since = null;
      return false;
    }
    this.since ??= now;
    if (now - this.since < this.duration || now < this.next) return false;
    this.next = now + this.cooldown;
    return true;
  }
}

// Each slot is a one-second window, advanced by half a second.
// Allow one second of breathing space, never count overlapping hits twice.
class CaCryDetector extends CaNoiseDetector {
  constructor(options) {
    const prefilter = options.cry_prefilter ?? 'auto';
    super({ ...options, sensitivity: prefilter === 'auto' ? 80 : prefilter });
    this.levels = prefilter === 'auto' ? [] : null;
    this.required = Math.max(2, options.duration);
    this.cutoff = { low: 0.30, medium: 0.20, high: 0.15 }[options.cry_sensitivity] ?? 0.20;
    this.reset();
  }

  // Never learn the room's level from the device's own music.
  loud(samples, playing = false) {
    const rms = this.rms(samples);
    if (this.levels && !playing) {
      this.levels.push(rms);
      // 49 overlapping windows cover 25 s. Double the median (+6 dB),
      // keeping digital silence below the gate even after a muted start.
      if (this.levels.length === 49) {
        this.levels.sort((a, b) => a - b);
        this.threshold = Math.max(0.0001, 2 * this.levels[24]);
        this.levels = null;
      }
    }
    return rms >= this.threshold;
  }

  reset() {
    this.frames = [];
  }

  classify(score, now, checkOnly = false) {
    if (now - this.last > 1100) this.reset();
    this.last = now;
    const hit = Number.isFinite(score) && score >= this.cutoff && score <= 1;
    this.frames.unshift(hit ? score : 0);
    if (this.frames.length > 2 * this.required + 1) this.frames.pop();
    if (!hit || (!checkOnly && now < this.next)) return null;

    // Greedily take the newest hit, then skip its overlapping neighbour.
    let seconds = 0, minimum = 1;
    for (let i = 0; i < this.frames.length; i++) {
      if (!this.frames[i]) continue;
      minimum = Math.min(minimum, this.frames[i]);
      seconds++;
      i++;
    }
    if (seconds < this.required) return null;
    if (!checkOnly) this.next = now + this.cooldown;
    return { trigger: 'yamnet', score: minimum, seconds };
  }
}

// Only pooled YAMNet features survive inference. Keep at most one pending
// alarm snapshot so a late reply never labels the sound at reply time.
class CaCryBuffer {
  frames = [];

  add(embedding, at) {
    if (embedding?.length !== 1024) return;
    this.frames.push({ at, embedding });
    this.expire(at);
  }

  expire(at) {
    while (this.frames.length > 30 || this.frames[0]?.at <= at - 15000) this.frames.shift();
  }

  recent(now, seconds = 10) {
    return this.frames.filter(f => f.at <= now && f.at > now - seconds * 1000).slice(-20).map(f => f.embedding);
  }

  snapshot(id, now, duration) {
    this.pending = { id, frames: this.recent(now, Math.min(10, Math.max(2, duration) + 1)) };
  }

  take(id, now) {
    if (id && id !== this.pending?.id) return [];
    const frames = id ? this.pending.frames : this.recent(now);
    // Never train and validate on the same window via two overlapping reports.
    const used = new Set(frames);
    this.frames = this.frames.filter(f => !used.has(f.embedding));
    if (id) this.pending = null;
    else if (this.pending) this.pending.frames = this.pending.frames.filter(f => !used.has(f));
    return frames;
  }
}

// Zero-based rows in the bundled yamnet_label_list.txt. Mouse means rodents.
const caSoundClasses = {
  baby: [], dog: [70, 72, 75, 74], cat: [78, 77, 79, 80],
  mouse: [118], alarm: [393, 435, 437, 11], custom: [],
};
export const caSoundNames = {
  baby: 'Baby', dog: 'Hund', cat: 'Katze', mouse: 'Maus', alarm: 'Alarm', custom: 'Eigenes Geräusch',
};

class CaSoundProfiles {
  constructor(options) {
    this.priority = options.priority ?? [];
    this.entries = (options.detect ?? ['baby']).map(profile => {
      const settings = options.profiles?.[profile] ?? {};
      const detector = new CaCryDetector({ ...options, ...settings });
      if (profile !== 'baby') {
        detector.required = settings.duration ?? options.duration;
        detector.cutoff = 0.2;
      }
      detector.cutoff = settings.min_score ?? detector.cutoff;
      const classes = profile === 'custom' ? settings.classes : caSoundClasses[profile];
      return { profile, detector, classes, refresh: 0 };
    });
    this.classes = [...new Set(this.entries.flatMap(entry => entry.classes))];
  }

  reset() {
    for (const { detector } of this.entries) detector.reset();
  }

  value({ profile, classes }, { score, scores }) {
    return profile === 'baby' ? score : Math.max(...classes.map(i => scores?.[i] ?? 0));
  }

  classify(data, now) {
    const hits = [];
    for (const entry of this.entries) {
      const evidence = entry.detector.classify(this.value(entry, data), now, true);
      if (evidence) hits.push({ entry, evidence });
    }
    // Resolve conflicts before applying cooldown, even while the winner is muted.
    const winner = this.priority.find(name => hits.some(hit => hit.entry.profile === name));
    const reports = [];
    for (const { entry, evidence } of hits) {
      const { detector, profile } = entry;
      if (winner && winner !== profile && this.priority.includes(profile)) continue;
      if (now < detector.next && now < entry.refresh) continue;
      if (now >= detector.next) detector.next = now + detector.cooldown;
      // Renew HA's five-second presence timer even during notification cooldown.
      entry.refresh = now + 2000;
      reports.push(profile === 'baby' ? evidence : { ...evidence, profile });
    }
    return reports;
  }
}

// Sleep music from this device can leak into its own microphone. Instead of
// guessing, fade it out for a moment and listen: what remains is no music.
// When in doubt (no window analysed), the alarm goes through.
const CA_HUSH_MS = 4000;
const CA_HUSH_SETTLE_MS = 600; // fade and output latency

export class CaMusicCheck {
  constructor(session, report, dismissed) {
    this.session = session;
    this.report = report;
    this.dismissed = dismissed;
    this.confirmed = new Map();
    this.rejected = new Map();
  }

  // Older hits can still contain music for a moment after it ended.
  playing(now = performance.now()) {
    const music = this.session.saver?.music;
    if (music?.active && music.hush) this.until = now + 3000;
    return now < this.until;
  }

  // The rearm callback lifts the cooldown that a dismissed hit has started.
  hear(evidence, strength, rearm) {
    const now = performance.now();
    const key = evidence.profile ?? evidence.trigger;
    if (!this.playing(now)) return this.report(evidence);
    if (now < this.confirmed.get(key)) {
      this.confirmed.set(key, now + 15000);
      return this.report(evidence);
    }
    if (this.items?.has(key)) return;
    // The same sound again needs no new pause, a clearly stronger one does.
    const before = this.rejected.get(key);
    if (before && now < before.until && strength <= 1.25 * before.strength) return rearm();
    this.items ??= new Map();
    this.items.set(key, { evidence, strength, rearm, windows: 0, hits: 0 });
    if (this.timer) return;
    this.session.saver.music.hush();
    this.quietAt = now + CA_HUSH_SETTLE_MS;
    this.timer = setTimeout(() => this.finish(), CA_HUSH_MS);
  }

  // One analysed piece of sound that began at the given time.
  window(from, hit, needed = 1) {
    if (!this.items || from < this.quietAt) return;
    for (const [key, item] of this.items) {
      const result = hit(key);
      if (result === undefined) continue;
      item.windows++;
      if (result && ++item.hits >= needed) return this.finish(key);
    }
  }

  finish(heard) {
    const { items } = this;
    clearTimeout(this.timer);
    this.items = this.timer = null;
    this.session.saver?.music.release?.();
    const now = performance.now();
    for (const [key, item] of items) {
      if (key === heard || (!heard && !item.windows)) {
        this.rejected.delete(key);
        this.confirmed.set(key, now + 15000);
        this.report(item.evidence);
        continue;
      }
      item.rearm();
      if (heard) continue; // not tested to the end, may ask again
      const before = this.rejected.get(key);
      const wait = before && now < before.until + 60000 ? Math.min(30000, 2 * before.wait) : 10000;
      this.rejected.set(key, { strength: item.strength, wait, until: now + wait });
      this.dismissed(item.evidence);
    }
  }

  close() {
    clearTimeout(this.timer);
    this.items = this.timer = null;
  }
}

// The worklet assembles uninterrupted mono samples. Only loud windows go to
// the classifier worker. Never send PCM or recordings to a server.
export class CaCryMonitor {
  constructor(session, options, report, status) {
    this.profiles = new CaSoundProfiles(options);
    this.detect = new CaCryDetector(options);
    this.useBaby = (options.detect ?? ['baby']).includes('baby');
    this.buffer = new CaCryBuffer();
    this.duration = options.profiles?.baby?.duration ?? options.duration;
    this.session = session;
    this.report = report;
    this.status = status;
  }

  async start() {
    const { context } = this.session;
    const url = file => `/chatassistant_card/babyphone/${file}?v=${encodeURIComponent(CA_VERSION)}`;
    const fallback = () => this.fallback();
    try {
      this.deadline = setTimeout(fallback, 20000);
      await context.audioWorklet.addModule(url('pcm.js'));
      if (this.closed) return;
      const worker = this.worker = new Worker(url('classifier.js'));
      worker.onerror = fallback;
      worker.onmessage = ({ data }) => {
        if (this.closed || data.failed) return fallback();
        clearTimeout(this.deadline);
        if (data.ready) {
          try {
            if (this.profiles.classes.length) worker.postMessage({ classes: this.profiles.classes });
            if (this.weights) worker.postMessage({ weights: this.weights });
            const pcm = this.pcm = new AudioWorkletNode(context, 'babyphone-pcm', {
              channelCount: 1, channelCountMode: 'explicit',
            });
            pcm.onprocessorerror = fallback;
            pcm.port.onmessage = event => this.window(event.data);
            this.session.input.connect(pcm);
            this.connected = true;
            pcm.connect(context.destination); // output is silent
            this.status('yamnet');
          } catch { fallback(); }
          return;
        }
        this.busy = false;
        const now = performance.now();
        // The parent's voice from the speaker is no alarm.
        if (now < this.session.talking) return this.profiles.reset();
        if (context.state !== 'running' || this.skipped > 1 || now - this.sentAt > 1100) {
          return this.profiles.reset();
        }
        if (this.useBaby) this.buffer.add(data.embedding, this.sentAt);
        const reports = this.profiles.classify(data, now);
        if (this.skipped) this.profiles.classify({}, now);
        for (const evidence of reports) {
          if (!evidence.profile) this.alarmAt = this.sentAt;
          const entry = this.profiles.entries.find(e => e.profile === (evidence.profile ?? 'baby'));
          this.report(evidence, evidence.score, () => { entry.detector.next = entry.refresh = 0; });
        }
        this.listen(data); // last, so a confirmed hit is reported once
      };
    } catch { fallback(); }
  }

  update(weights, reset) {
    this.weights = weights;
    if (reset) this.buffer = new CaCryBuffer();
    if (this.connected) this.worker.postMessage({ weights });
  }

  // Every window covers the second before it arrived.
  listen(data) {
    this.session.check?.window(this.sentAt - 1000, key => {
      const entry = this.profiles.entries.find(e => e.profile === (key === 'yamnet' ? 'baby' : key));
      return entry && this.profiles.value(entry, data) >= entry.detector.cutoff;
    });
  }

  window(samples) {
    if (this.closed) return;
    if (performance.now() < this.session.talking) {
      this.session.meter?.(this.detect.rms(samples));
      return this.profiles.reset();
    }
    const loud = this.detect.loud(samples, this.session.check?.playing());
    this.session.meter?.(this.detect.rms(samples));
    if (this.busy) {
      // A slow worker can still analyse every other window without a queue.
      this.skipped++;
      return;
    }
    if (!loud) {
      this.sentAt = performance.now();
      this.buffer.expire(this.sentAt);
      this.listen({});
      this.profiles.classify({}, this.sentAt);
      return;
    }
    this.skipped = 0;
    this.sentAt = performance.now();
    this.busy = true;
    this.deadline = setTimeout(() => this.fallback(), 5000);
    this.worker.postMessage(samples, [samples.buffer]);
  }

  fallback() {
    if (this.closed) return;
    this.close();
    this.status('level');
  }

  close() {
    if (this.closed) return;
    this.closed = true;
    clearTimeout(this.deadline);
    this.buffer = new CaCryBuffer();
    this.worker?.terminate();
    this.pcm?.port.close();
    this.pcm?.disconnect();
    if (this.connected) this.session.input.disconnect(this.pcm);
  }
}

