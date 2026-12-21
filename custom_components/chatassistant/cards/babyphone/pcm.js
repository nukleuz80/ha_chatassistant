// Collect contiguous seconds of mono PCM without blocking the audio thread.
class BabyphonePCM extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Float32Array(sampleRate);
    this.offset = 0;
  }

  process(inputs) {
    const channel = inputs[0][0];
    if (!channel) return true;
    const count = Math.min(channel.length, this.samples.length - this.offset);
    this.samples.set(channel.subarray(0, count), this.offset);
    this.offset += count;
    if (this.offset === this.samples.length) {
      this.port.postMessage(this.samples, [this.samples.buffer]);
      this.samples = new Float32Array(sampleRate);
      this.samples.set(channel.subarray(count));
      this.offset = channel.length - count;
    }
    return true;
  }
}
registerProcessor('babyphone-pcm', BabyphonePCM);
