/**
 * Live Transcription Engine for ChatAssistant
 * Uses browser-native Web Speech API and manages real-time subtitle tickers.
 */
export class TranscriptionEngine {
  constructor(onLocalTranscript) {
    this._onLocalTranscript = onLocalTranscript;
    this._recognition = null;
    this._transcripts = [];
  }

  start() {
    const SpeechRecClass = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecClass) {
      console.log('[ChatAssistant] Web Speech API not supported in this environment.');
      return;
    }

    try {
      this._recognition = new SpeechRecClass();
      this._recognition.continuous = true;
      this._recognition.interimResults = true;
      this._recognition.lang = 'de-DE';

      this._recognition.onresult = (event) => {
        let transcript = '';
        for (let i = event.resultIndex; i < event.results.length; ++i) {
          transcript += event.results[i][0].transcript;
        }
        const text = transcript.trim();
        if (text) {
          const isFinal = event.results[event.results.length - 1].isFinal;
          this.addSubtitle('Ich', text);
          this._onLocalTranscript(text, isFinal);
        }
      };

      this._recognition.onerror = (e) => {
        console.warn('[ChatAssistant] Speech recognition event:', e.error);
      };

      this._recognition.onend = () => {
        if (this._recognition) {
          try { this._recognition.start(); } catch (err) {}
        }
      };

      this._recognition.start();
    } catch (err) {
      console.warn('[ChatAssistant] Unable to start recognition:', err);
    }
  }

  stop() {
    if (this._recognition) {
      try { this._recognition.stop(); } catch (err) {}
      this._recognition = null;
    }
    this._transcripts = [];
  }

  addSubtitle(sender, text) {
    this._transcripts.push({ sender, text, timestamp: Date.now() });
    if (this._transcripts.length > 4) this._transcripts.shift();
  }

  renderSubtitles(container) {
    if (!container) return;
    container.innerHTML = this._transcripts.map((t) => `
      <div class="transcript-line ${t.sender === 'Ich' ? 'me' : 'peer'}">
        <span class="transcript-sender">${t.sender}:</span>
        <span class="transcript-text">${this._escape(t.text)}</span>
      </div>
    `).join('');
  }

  _escape(str) {
    const el = document.createElement('div');
    el.innerText = str;
    return el.innerHTML;
  }
}
