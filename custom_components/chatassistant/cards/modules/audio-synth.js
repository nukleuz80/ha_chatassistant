/**
 * Web Audio Synthesizer for ChatAssistant
 * Generates ringing chimes and acoustic feedback without external audio files.
 */
export class AudioSynthesizer {
  constructor() {
    this._audioCtx = null;
    this._ringInterval = null;
  }

  _getAudioContext() {
    if (!this._audioCtx || this._audioCtx.state === 'closed') {
      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      this._audioCtx = new AudioCtxClass();
    }
    if (this._audioCtx.state === 'suspended') {
      this._audioCtx.resume();
    }
    return this._audioCtx;
  }

  playRingChime() {
    this.stop();
    const ctx = this._getAudioContext();

    this._ringInterval = setInterval(() => {
      try {
        const now = ctx.currentTime;
        const osc1 = ctx.createOscillator();
        const osc2 = ctx.createOscillator();
        const gain = ctx.createGain();

        osc1.type = 'sine';
        osc2.type = 'sine';
        osc1.frequency.setValueAtTime(440, now); // A4
        osc2.frequency.setValueAtTime(480, now + 0.18); // B4

        gain.gain.setValueAtTime(0.18, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.9);

        osc1.connect(gain);
        osc2.connect(gain);
        gain.connect(ctx.destination);

        osc1.start(now);
        osc2.start(now + 0.18);
        osc1.stop(now + 0.9);
        osc2.stop(now + 0.9);
      } catch (err) {
        console.warn('[ChatAssistant] Audio synthesis error:', err);
      }
    }, 2200);
  }

  playBusyTone() {
    this.stop();
    const ctx = this._getAudioContext();
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.frequency.setValueAtTime(400, now);
    gain.gain.setValueAtTime(0.2, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.4);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.4);
  }

  stop() {
    if (this._ringInterval) {
      clearInterval(this._ringInterval);
      this._ringInterval = null;
    }
  }
}
