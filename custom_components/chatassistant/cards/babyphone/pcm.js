// Collect one-second mono windows with a half-second hop.
class BabyphonePCM extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Float32Array(sampleRate);
    this.offset = 0;
  }

  process(inputs) {
    const channel = inputs[0][0];
    if (!channel) return true;
    let pos = 0;
    while (pos < channel.length) {
      const count = Math.min(channel.length - pos, sampleRate - this.offset);
      this.samples.set(channel.subarray(pos, pos + count), this.offset);
      this.offset += count;
      pos += count;
      if (this.offset < sampleRate) break;

      const next = new Float32Array(sampleRate);
      this.offset = Math.floor(sampleRate / 2);
      next.set(this.samples.subarray(sampleRate - this.offset));
      this.port.postMessage(this.samples, [this.samples.buffer]);
      this.samples = next;
    }
    return true;
  }
}
registerProcessor('babyphone-pcm', BabyphonePCM);
