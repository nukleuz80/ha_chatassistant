import { caT } from '../core/i18n.js';
import { CaSttSegment, TranscriptionEngine } from './engine.js';
import { CaResampler, CaVad, caFloatToPcm16 } from './vad.js';

// Festnetz phone calls have a client-side WebRTC leg with separate local and
// remote audio tracks. This coordinator records only STT text; no audio is
// persisted and no subtitles are rendered.
export class CaPhoneTranscriber {
  constructor({ getHass, onChange = () => {} } = {}) {
    this._getHass = getHass || (() => null);
    this._onChange = onChange;
    this._entries = [];
    this._call = null;
    this._active = false;
    this._localStarted = false;
    this._remoteStarted = false;
    this._localMuted = false;
    this._local = new TranscriptionEngine({
      getHass: this._getHass,
      onChange,
      onLocal: (text, isFinal) => this._record('Ich', text, isFinal),
    });
    this._remote = new TranscriptionEngine({
      getHass: this._getHass,
      onChange,
      onLocal: (text, isFinal) => this._record(caT('Gegenstelle'), text, isFinal),
    });
    this._local.configure('ha');
    this._remote.configure('ha');
  }

  get active() {
    return this._active;
  }

  get lines() {
    return this._entries.length;
  }

  prime() {
    this._local.prime();
    this._remote.prime();
  }

  async info() {
    return this._local._loadInfo();
  }

  async start(call, phone) {
    this.reset();
    const info = await this.info();
    if (phone?.call !== call) return;
    if (!info || !info.available) {
      const err = new Error('no_ha_stt');
      err.code = info && info.error ? info.error : 'no_ha_stt';
      throw err;
    }
    this._active = true;
    this._call = { ...call };
    this.setLocalMuted(Boolean(call && call.muted));
    this.setStreams(phone && phone.audioStreams ? phone.audioStreams() : {});
  }

  reset() {
    this.stop();
    this._local.clearLog();
    this._remote.clearLog();
    this._entries = [];
    this._call = null;
    this._localStarted = false;
    this._remoteStarted = false;
  }

  stop() {
    this._active = false;
    this._local.stop();
    this._remote.stop();
    this._localStarted = false;
    this._remoteStarted = false;
  }

  finish() {
    this.stop();
    const call = this._call;
    const entries = this._entries
      .slice()
      .sort((a, b) => (a.time || 0) - (b.time || 0));
    this._call = null;
    return { call, entries };
  }

  setLocalMuted(muted) {
    this._localMuted = Boolean(muted);
    this._local.setMuted(this._localMuted);
  }

  setStreams(streams = {}) {
    if (!this._active) return;
    const local = streams.local || null;
    const remote = streams.remote || null;
    if (local && !this._localStarted && local.getAudioTracks().length) {
      this._localStarted = true;
      this._local.start(local, this._localMuted, {
        speaker: 'Ich',
        hideOutput: true,
        requireHa: true,
      }).catch(() => {
        this._localStarted = false;
        this._onChange();
      });
    }
    if (remote && !this._remoteStarted && remote.getAudioTracks().length) {
      this._remoteStarted = true;
      this._remote.start(remote, false, {
        speaker: caT('Gegenstelle'),
        hideOutput: true,
        requireHa: true,
      }).catch(() => {
        this._remoteStarted = false;
        this._onChange();
      });
    }
  }

  setRemoteStream(stream) {
    if (stream) this.setStreams({ remote: stream });
  }

  _record(sender, text, isFinal) {
    const clean = String(text || '').trim();
    if (!this._active || !isFinal || !clean) return;
    this._entries.push({ sender, text: clean, time: Date.now() / 1000 });
    if (this._entries.length > 3000) this._entries.splice(0, this._entries.length - 3000);
    this._onChange();
  }
}

if (typeof window !== 'undefined') {
  window.ChatAssistantStt = {
    CaResampler,
    CaVad,
    caFloatToPcm16,
    TranscriptionEngine,
    CaSttSegment,
    CaPhoneTranscriber,
  };
}

