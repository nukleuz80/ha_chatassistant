/**
 * ChatAssistant Lovelace Card
 * Fully modular E2EE Video & Voice Intercom with Mutual Consent, Live Transcription & Media Chat.
 * Version: 1.0.0
 */

import { AudioSynthesizer } from './modules/audio-synth.js';
import { SignalingClient } from './modules/signaling-client.js';
import { WebRTCManager } from './modules/webrtc-manager.js';
import { ConsentDialog } from './modules/consent-dialog.js';
import { TranscriptionEngine } from './modules/transcription.js';
import { ChatOverlay } from './modules/chat-overlay.js';

class ChatAssistantCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });

    this._hass = null;
    this._config = {};
    this._stationId = localStorage.getItem('chatassistant_station_id') || `station_${Math.random().toString(36).substring(2, 8)}`;
    this._stationName = localStorage.getItem('chatassistant_station_name') || 'Wandstation';

    this._audioSynth = new AudioSynthesizer();
    this._signaling = null;
    this._webrtc = null;
    this._transcription = null;
    this._chat = null;

    this._stations = [];
    this._call = null; // { peerId, peerName, mode, state: 'calling'|'ringing'|'connected' }
    this._isMuted = false;
    this._isVideoDisabled = false;
    this._isChatOpen = false;
  }

  setConfig(config) {
    this._config = {
      title: config.title || 'ChatAssistant',
      station_id: config.station_id || this._stationId,
      station_name: config.station_name || this._stationName,
      ...config,
    };
    if (config.station_id) this._stationId = config.station_id;
    if (config.station_name) this._stationName = config.station_name;
    this._render();
  }

  set hass(hass) {
    const firstInit = !this._hass;
    this._hass = hass;

    if (firstInit && hass && hass.connection) {
      this._initModules();
    }
  }

  _initModules() {
    this._signaling = new SignalingClient(
      this._hass,
      this._stationId,
      this._stationName,
      (event) => this._onSignalingEvent(event)
    );

    this._webrtc = new WebRTCManager(
      (remoteStream) => this._onRemoteStream(remoteStream),
      (candidate) => {
        if (this._call) {
          this._signaling.sendIceCandidate(this._call.peerId, candidate).catch(() => {});
        }
      }
    );

    this._transcription = new TranscriptionEngine((text, isFinal) => {
      if (this._call) {
        this._signaling.sendTranscription(this._call.peerId, text, isFinal).catch(() => {});
      }
    });

    this._chat = new ChatOverlay();

    this._signaling.init().catch((err) => console.error('[ChatAssistant] Connect error:', err));
  }

  _onSignalingEvent(event) {
    switch (event.event_type) {
      case 'stations_updated':
        this._stations = (event.stations || []).filter((s) => s.station_id !== this._stationId);
        this._updateView();
        break;

      case 'incoming_call':
        this._handleIncomingCall(event);
        break;

      case 'call_answered':
        this._handleCallAnswered(event);
        break;

      case 'call_rejected':
        this._handleCallRejected(event);
        break;

      case 'ice_candidate':
        if (this._webrtc) this._webrtc.addIceCandidate(event.candidate);
        break;

      case 'call_ended':
        this._terminateCall();
        break;

      case 'chat_message':
        this._chat.addMessage(
          this._call ? this._call.peerName : 'Partner',
          event.text,
          event.image,
          false
        );
        this._updateChatList();
        break;

      case 'transcription':
        if (this._transcription) {
          this._transcription.addSubtitle(this._call ? this._call.peerName : 'Partner', event.text);
          this._updateSubtitles();
        }
        break;
    }
  }

  // --- Calling Flow & Consent Handshake ---

  async _startCall(targetId, targetName, callMode) {
    if (this._call) return;
    this._call = { peerId: targetId, peerName: targetName, mode: callMode, state: 'calling' };
    this._updateView();

    try {
      await this._webrtc.initialize(callMode);
      const offer = await this._webrtc.createOffer();
      await this._signaling.sendOffer(targetId, callMode, offer);
    } catch (err) {
      alert(`Fehler beim Verbindungsaufbau: ${err.message}`);
      this._terminateCall();
    }
  }

  _handleIncomingCall(event) {
    if (this._call) {
      this._signaling.sendReject(event.caller_id, 'busy');
      return;
    }

    this._audioSynth.playRingChime();
    this._pendingOffer = event.sdp;
    this._call = {
      peerId: event.caller_id,
      peerName: event.caller_name || event.caller_id,
      mode: event.call_mode,
      state: 'ringing',
    };
    this._updateView();
  }

  async _acceptCall(withVideo) {
    this._audioSynth.stop();
    if (!this._call || !this._pendingOffer) return;

    const acceptedMode = withVideo ? 'video' : 'audio';
    this._call.mode = acceptedMode;
    this._call.state = 'connected';
    this._updateView();

    try {
      await this._webrtc.initialize(acceptedMode);
      const answer = await this._webrtc.handleOfferAndCreateAnswer(this._pendingOffer);
      await this._signaling.sendAnswer(this._call.peerId, acceptedMode, answer);

      this._transcription.start();
      this._bindMediaElements();
    } catch (err) {
      console.error('[ChatAssistant] Accept error:', err);
      this._terminateCall();
    }
  }

  async _rejectCall() {
    this._audioSynth.stop();
    if (this._call) {
      await this._signaling.sendReject(this._call.peerId, 'declined');
    }
    this._terminateCall();
  }

  async _handleCallAnswered(event) {
    if (!this._call) return;
    try {
      await this._webrtc.handleAnswer(event.sdp);
      this._call.state = 'connected';
      this._call.mode = event.accepted_mode;
      this._updateView();
      this._transcription.start();
      this._bindMediaElements();
    } catch (err) {
      console.error('[ChatAssistant] Handshake error:', err);
    }
  }

  _handleCallRejected(event) {
    this._audioSynth.playBusyTone();
    alert(`Anruf abgelehnt (${event.reason || 'Besetzt'}).`);
    this._terminateCall();
  }

  _terminateCall() {
    this._audioSynth.stop();
    if (this._transcription) this._transcription.stop();

    if (this._call && this._signaling) {
      this._signaling.sendCallEnd(this._call.peerId).catch(() => {});
    }
    if (this._webrtc) this._webrtc.close();
    if (this._chat) this._chat.clear();

    this._call = null;
    this._pendingOffer = null;
    this._remoteStream = null;
    this._isMuted = false;
    this._isVideoDisabled = false;
    this._isChatOpen = false;
    this._updateView();
  }

  _onRemoteStream(stream) {
    this._remoteStream = stream;
    this._bindMediaElements();
  }

  _bindMediaElements() {
    const remoteVideo = this.shadowRoot.getElementById('remoteVideo');
    const localVideo = this.shadowRoot.getElementById('localVideo');

    if (remoteVideo && this._remoteStream) {
      remoteVideo.srcObject = this._remoteStream;
    }
    if (localVideo && this._webrtc && this._webrtc._localStream) {
      localVideo.srcObject = this._webrtc._localStream;
    }
  }

  // --- In-Call Action Bar Controls ---

  _toggleMute() {
    this._isMuted = !this._isMuted;
    if (this._webrtc) this._webrtc.toggleMicrophone(this._isMuted);
    const btn = this.shadowRoot.getElementById('btnMute');
    if (btn) {
      btn.innerHTML = this._isMuted ? '🔇' : '🎙️';
      btn.classList.toggle('off', this._isMuted);
    }
  }

  _toggleVideo() {
    this._isVideoDisabled = !this._isVideoDisabled;
    if (this._webrtc) this._webrtc.toggleCamera(this._isVideoDisabled);
    const btn = this.shadowRoot.getElementById('btnCamera');
    if (btn) {
      btn.innerHTML = this._isVideoDisabled ? '🚫' : '📷';
      btn.classList.toggle('off', this._isVideoDisabled);
    }
  }

  _toggleChat() {
    this._isChatOpen = !this._isChatOpen;
    const drawer = this.shadowRoot.getElementById('chatDrawer');
    if (drawer) drawer.classList.toggle('open', this._isChatOpen);
  }

  _sendChatMessage(text, imageBase64 = null) {
    if (!this._call || (!text && !imageBase64)) return;
    this._chat.addMessage('Ich', text, imageBase64, true);
    this._updateChatList();
    this._signaling.sendChatMessage(this._call.peerId, text, imageBase64);
  }

  _updateChatList() {
    const list = this.shadowRoot.getElementById('chatList');
    if (list && this._chat) this._chat.renderMessages(list);
  }

  _updateSubtitles() {
    const container = this.shadowRoot.getElementById('subtitlesContainer');
    if (container && this._transcription) this._transcription.renderSubtitles(container);
  }

  // --- Render DOM ---

  _render() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          --ca-bg: var(--ha-card-background, var(--card-background-color, #18191a));
          --ca-primary: var(--primary-color, #3b82f6);
          --ca-text: var(--primary-text-color, #ffffff);
          --ca-subtext: var(--secondary-text-color, #9ca3af);
          --ca-green: #10b981;
          --ca-red: #ef4444;
          --ca-radius: 20px;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        }

        .card-box {
          background: var(--ca-bg);
          border-radius: var(--ca-radius);
          padding: 18px;
          color: var(--ca-text);
          box-shadow: 0 4px 24px rgba(0, 0, 0, 0.28);
          position: relative;
          overflow: hidden;
          min-height: 290px;
        }

        .header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 16px;
        }

        .logo-wrap {
          display: flex;
          align-items: center;
          gap: 10px;
          font-weight: 700;
          font-size: 1.15rem;
          letter-spacing: -0.01em;
        }

        .station-badge {
          font-size: 0.8rem;
          background: rgba(255, 255, 255, 0.1);
          padding: 4px 12px;
          border-radius: 20px;
          color: var(--ca-subtext);
        }

        /* Station Directory */
        .station-list {
          display: flex;
          flex-direction: column;
          gap: 10px;
        }

        .station-card {
          display: flex;
          justify-content: space-between;
          align-items: center;
          background: rgba(255, 255, 255, 0.04);
          border: 1px solid rgba(255, 255, 255, 0.08);
          border-radius: 14px;
          padding: 12px 16px;
        }

        .station-left {
          display: flex;
          align-items: center;
          gap: 12px;
        }

        .indicator {
          width: 10px;
          height: 10px;
          border-radius: 50%;
          background: var(--ca-green);
        }

        .indicator.busy { background: var(--ca-red); }

        .btn-row {
          display: flex;
          gap: 8px;
        }

        button {
          cursor: pointer;
          border: none;
          outline: none;
          border-radius: 12px;
          padding: 9px 14px;
          font-size: 0.85rem;
          font-weight: 600;
          display: flex;
          align-items: center;
          gap: 6px;
          transition: transform 0.12s ease, opacity 0.2s;
        }

        button:active { transform: scale(0.96); }

        .btn-video { background: var(--ca-primary); color: white; }
        .btn-audio { background: rgba(255, 255, 255, 0.12); color: var(--ca-text); }
        .btn-success { background: var(--ca-green); color: white; }
        .btn-danger { background: var(--ca-red); color: white; }

        /* Modal Dialogs */
        .call-modal {
          text-align: center;
          padding: 32px 14px;
        }

        .pulse-ring {
          width: 72px;
          height: 72px;
          border-radius: 50%;
          background: rgba(59, 130, 246, 0.2);
          margin: 0 auto 18px;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 2rem;
          animation: pulse 1.8s infinite;
        }

        .pulse-ring.ring-active { background: rgba(16, 185, 129, 0.25); }

        @keyframes pulse {
          0% { transform: scale(0.96); box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.4); }
          70% { transform: scale(1.04); box-shadow: 0 0 0 18px rgba(59, 130, 246, 0); }
          100% { transform: scale(0.96); box-shadow: 0 0 0 0 rgba(59, 130, 246, 0); }
        }

        .call-modal-title { font-size: 1.25rem; font-weight: 700; margin-bottom: 6px; }
        .call-modal-caller { color: var(--ca-subtext); font-size: 0.95rem; margin-bottom: 24px; }
        .consent-buttons { display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; }

        /* Active Call Stage */
        .stage {
          position: relative;
          width: 100%;
          height: 390px;
          background: #000;
          border-radius: 16px;
          overflow: hidden;
        }

        #remoteVideo {
          width: 100%;
          height: 100%;
          object-fit: cover;
        }

        #localVideo {
          position: absolute;
          bottom: 74px;
          right: 14px;
          width: 110px;
          height: 145px;
          border-radius: 12px;
          object-fit: cover;
          border: 2px solid rgba(255, 255, 255, 0.65);
          box-shadow: 0 6px 16px rgba(0, 0, 0, 0.6);
          background: #222;
          z-index: 5;
        }

        .e2ee-tag {
          position: absolute;
          top: 12px;
          left: 12px;
          background: rgba(0, 0, 0, 0.65);
          backdrop-filter: blur(10px);
          padding: 5px 12px;
          border-radius: 20px;
          font-size: 0.75rem;
          color: var(--ca-green);
          display: flex;
          align-items: center;
          gap: 6px;
          z-index: 6;
        }

        /* Live Subtitles Ticker */
        .subtitles-box {
          position: absolute;
          bottom: 74px;
          left: 14px;
          right: 135px;
          z-index: 6;
          display: flex;
          flex-direction: column;
          gap: 4px;
          pointer-events: none;
        }

        .transcript-line {
          background: rgba(0, 0, 0, 0.72);
          backdrop-filter: blur(8px);
          padding: 5px 9px;
          border-radius: 7px;
          font-size: 0.8rem;
          line-height: 1.25;
          max-width: fit-content;
        }

        .transcript-line.me { color: #60a5fa; }
        .transcript-line.peer { color: #34d399; }
        .transcript-sender { font-weight: 700; margin-right: 4px; }

        /* Floating Controls Bar */
        .action-bar {
          position: absolute;
          bottom: 14px;
          left: 50%;
          transform: translateX(-50%);
          background: rgba(22, 22, 24, 0.88);
          backdrop-filter: blur(14px);
          border: 1px solid rgba(255, 255, 255, 0.15);
          border-radius: 36px;
          padding: 6px 16px;
          display: flex;
          gap: 12px;
          z-index: 10;
        }

        .circle-btn {
          background: rgba(255, 255, 255, 0.12);
          color: white;
          width: 44px;
          height: 44px;
          border-radius: 50%;
          padding: 0;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 1.15rem;
        }

        .circle-btn.off { background: #f59e0b; color: black; }
        .circle-btn.hangup { background: var(--ca-red); }

        /* Chat Overlay Drawer */
        .chat-drawer {
          position: absolute;
          top: 0;
          right: 0;
          width: 290px;
          height: 100%;
          background: rgba(18, 19, 21, 0.96);
          backdrop-filter: blur(16px);
          border-left: 1px solid rgba(255, 255, 255, 0.1);
          z-index: 15;
          display: flex;
          flex-direction: column;
          transform: translateX(100%);
          transition: transform 0.26s cubic-bezier(0.16, 1, 0.3, 1);
        }

        .chat-drawer.open { transform: translateX(0); }

        .chat-top {
          padding: 12px 16px;
          border-bottom: 1px solid rgba(255, 255, 255, 0.1);
          display: flex;
          justify-content: space-between;
          align-items: center;
          font-weight: 600;
          font-size: 0.9rem;
        }

        .chat-list {
          flex: 1;
          padding: 12px;
          overflow-y: auto;
          display: flex;
          flex-direction: column;
          gap: 8px;
        }

        .chat-bubble {
          max-width: 84%;
          padding: 8px 12px;
          border-radius: 14px;
          font-size: 0.85rem;
        }

        .chat-bubble.outgoing {
          background: var(--ca-primary);
          align-self: flex-end;
          color: white;
        }

        .chat-bubble.incoming {
          background: rgba(255, 255, 255, 0.12);
          align-self: flex-start;
          color: var(--ca-text);
        }

        .chat-sender { font-size: 0.7rem; opacity: 0.7; margin-bottom: 3px; }
        .chat-img { width: 100%; border-radius: 9px; margin-top: 4px; }

        .chat-bottom {
          padding: 10px;
          border-top: 1px solid rgba(255, 255, 255, 0.1);
          display: flex;
          gap: 8px;
          align-items: center;
        }

        .chat-bottom input[type="text"] {
          flex: 1;
          background: rgba(255, 255, 255, 0.08);
          border: 1px solid rgba(255, 255, 255, 0.14);
          border-radius: 18px;
          padding: 7px 12px;
          color: white;
          outline: none;
          font-size: 0.85rem;
        }
      </style>

      <div class="card-box">
        <div class="header">
          <div class="logo-wrap">
            <span>💬</span> ${this._config.title}
          </div>
          <div class="station-badge">📍 ${this._stationName}</div>
        </div>

        <div id="viewContainer"></div>
      </div>
    `;

    this._updateView();
  }

  _updateView() {
    const container = this.shadowRoot.getElementById('viewContainer');
    if (!container) return;

    if (!this._call) {
      // IDLE DIRECTORY
      container.innerHTML = `
        <div class="station-list">
          <div style="font-size: 0.85rem; color: var(--ca-subtext); margin-bottom: 6px;">
            Erkannte Stationen im Haus (${this._stations.length}):
          </div>
          ${this._stations.length === 0 ? `
            <div style="text-align: center; color: var(--ca-subtext); padding: 36px 10px;">
              Keine weiteren ChatAssistant-Stationen online.<br>
              <span style="font-size: 0.75rem; opacity: 0.75;">Öffne das Dashboard auf einem weiteren Gerät oder Tablet.</span>
            </div>
          ` : this._stations.map((s) => `
            <div class="station-card">
              <div class="station-left">
                <div class="indicator ${s.status !== 'idle' ? 'busy' : ''}"></div>
                <div>
                  <div style="font-weight: 600;">${this._escape(s.name)}</div>
                  <div style="font-size: 0.75rem; color: var(--ca-subtext);">${s.status === 'idle' ? 'Bereit' : 'Im Gespräch'}</div>
                </div>
              </div>
              <div class="btn-row">
                <button class="btn-audio" data-audio="${s.station_id}" data-name="${s.name}" ${s.status !== 'idle' ? 'disabled' : ''}>
                  🎙️ Audio
                </button>
                <button class="btn-video" data-video="${s.station_id}" data-name="${s.name}" ${s.status !== 'idle' ? 'disabled' : ''}>
                  📹 Video
                </button>
              </div>
            </div>
          `).join('')}
        </div>
      `;

      container.querySelectorAll('[data-video]').forEach((btn) => {
        btn.onclick = () => this._startCall(btn.dataset.video, btn.dataset.name, 'video');
      });
      container.querySelectorAll('[data-audio]').forEach((btn) => {
        btn.onclick = () => this._startCall(btn.dataset.audio, btn.dataset.name, 'audio');
      });

    } else if (this._call.state === 'calling') {
      container.innerHTML = ConsentDialog.renderCalling(this._escape(this._call.peerName));
      this.shadowRoot.getElementById('btnCancelCall').onclick = () => this._terminateCall();

    } else if (this._call.state === 'ringing') {
      container.innerHTML = ConsentDialog.renderIncomingCall(this._escape(this._call.peerName), this._call.mode);
      const vBtn = this.shadowRoot.getElementById('btnAcceptVideo');
      if (vBtn) vBtn.onclick = () => this._acceptCall(true);
      this.shadowRoot.getElementById('btnAcceptAudio').onclick = () => this._acceptCall(false);
      this.shadowRoot.getElementById('btnReject').onclick = () => this._rejectCall();

    } else if (this._call.state === 'connected') {
      container.innerHTML = `
        <div class="stage">
          <div class="e2ee-tag">🔒 DTLS-SRTP E2EE (Lokal)</div>

          <video id="remoteVideo" autoplay playsinline></video>
          ${this._call.mode === 'video' ? `
            <video id="localVideo" autoplay playsinline muted></video>
          ` : ''}

          <div class="subtitles-box" id="subtitlesContainer"></div>

          <div class="action-bar">
            <button class="circle-btn" id="btnMute" title="Mikrofon stummschalten">🎙️</button>
            ${this._call.mode === 'video' ? `
              <button class="circle-btn" id="btnCamera" title="Kamera ein/aus">📷</button>
            ` : ''}
            <button class="circle-btn" id="btnChatToggle" title="Chat & Bilder">💬</button>
            <button class="circle-btn hangup" id="btnHangup" title="Auflegen">🔴</button>
          </div>

          <div class="chat-drawer" id="chatDrawer">
            <div class="chat-top">
              <span>💬 Chat & Bilder</span>
              <button id="btnCloseChat" style="background: none; color: white; padding: 4px;">✕</button>
            </div>
            <div class="chat-list" id="chatList"></div>
            <div class="chat-bottom">
              <input type="file" id="fileInput" accept="image/*" style="display: none;" />
              <button id="btnSnap" style="background: none; font-size: 1.15rem; padding: 4px;" title="Foto aufnehmen / senden">📷</button>
              <input type="text" id="chatInput" placeholder="Nachricht schreiben..." />
              <button id="btnSend" class="btn-video" style="padding: 7px 11px;">➤</button>
            </div>
          </div>
        </div>
      `;

      this._bindMediaElements();
      this._updateSubtitles();
      this._updateChatList();

      this.shadowRoot.getElementById('btnMute').onclick = () => this._toggleMute();
      const camBtn = this.shadowRoot.getElementById('btnCamera');
      if (camBtn) camBtn.onclick = () => this._toggleVideo();
      this.shadowRoot.getElementById('btnChatToggle').onclick = () => this._toggleChat();
      this.shadowRoot.getElementById('btnCloseChat').onclick = () => this._toggleChat();
      this.shadowRoot.getElementById('btnHangup').onclick = () => this._terminateCall();

      const input = this.shadowRoot.getElementById('chatInput');
      const sendBtn = this.shadowRoot.getElementById('btnSend');
      const snapBtn = this.shadowRoot.getElementById('btnSnap');
      const fileInput = this.shadowRoot.getElementById('fileInput');

      sendBtn.onclick = () => {
        const text = input.value.trim();
        if (text) {
          this._sendChatMessage(text);
          input.value = '';
        }
      };
      input.onkeydown = (e) => {
        if (e.key === 'Enter') sendBtn.click();
      };

      snapBtn.onclick = () => {
        // Offer snapshot from camera if video is active, or trigger file picker
        if (this._call.mode === 'video' && this.shadowRoot.getElementById('localVideo')) {
          const snapshot = this._chat.captureSnapshot(this.shadowRoot.getElementById('localVideo'));
          if (snapshot) {
            this._sendChatMessage(null, snapshot);
            return;
          }
        }
        fileInput.click();
      };

      fileInput.onchange = (e) => {
        const file = e.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = (ev) => this._sendChatMessage(null, ev.target.result);
        reader.readAsDataURL(file);
        e.target.value = '';
      };
    }
  }

  _escape(text) {
    const div = document.createElement('div');
    div.innerText = text;
    return div.innerHTML;
  }

  getCardSize() {
    return 4;
  }
}

customElements.define('chatassistant-card', ChatAssistantCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: 'chatassistant-card',
  name: 'ChatAssistant Card',
  description: 'Modulare E2EE Video- & Sprach-Gegensprechanlage mit beidseitiger Bestätigung, Live-Transkription und Chat.',
  preview: true,
});

console.info(
  '%c CHATASSISTANT %c v1.0.0 geladen ',
  'background: #3b82f6; color: #fff; font-weight: bold; border-radius: 4px 0 0 4px;',
  'background: #10b981; color: #fff; font-weight: bold; border-radius: 0 4px 4px 0;'
);
