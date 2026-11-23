/**
 * WebRTC Manager for ChatAssistant
 * Handles RTCPeerConnection, DTLS-SRTP encryption, media streams and tracks.
 */
export class WebRTCManager {
  constructor(onRemoteStream, onIceCandidate) {
    this._onRemoteStream = onRemoteStream;
    this._onIceCandidate = onIceCandidate;
    this._pc = null;
    this._localStream = null;
  }

  async initialize(callMode) {
    this.close();

    const config = {
      iceServers: [
        { urls: 'stun:stun.l.google.com:19302' },
        { urls: 'stun:stun1.l.google.com:19302' },
      ],
    };

    this._pc = new RTCPeerConnection(config);

    this._pc.ontrack = (event) => {
      if (event.streams && event.streams[0]) {
        this._onRemoteStream(event.streams[0]);
      }
    };

    this._pc.onicecandidate = (event) => {
      if (event.candidate) {
        this._onIceCandidate(event.candidate.toJSON());
      }
    };

    const constraints = {
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
      video: callMode === 'video' ? {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: 'user',
      } : false,
    };

    try {
      this._localStream = await navigator.mediaDevices.getUserMedia(constraints);
      this._localStream.getTracks().forEach((track) => {
        this._pc.addTrack(track, this._localStream);
      });
      return this._localStream;
    } catch (err) {
      console.error('[ChatAssistant] getUserMedia failed:', err);
      throw new Error(`Kamera- oder Mikrofonzugriff fehlgeschlagen: ${err.message}`);
    }
  }

  async createOffer() {
    const offer = await this._pc.createOffer();
    await this._pc.setLocalDescription(offer);
    return { type: offer.type, sdp: offer.sdp };
  }

  async handleOfferAndCreateAnswer(offerSdp) {
    await this._pc.setRemoteDescription(new RTCSessionDescription(offerSdp));
    const answer = await this._pc.createAnswer();
    await this._pc.setLocalDescription(answer);
    return { type: answer.type, sdp: answer.sdp };
  }

  async handleAnswer(answerSdp) {
    if (this._pc) {
      await this._pc.setRemoteDescription(new RTCSessionDescription(answerSdp));
    }
  }

  async addIceCandidate(candidateJson) {
    if (this._pc) {
      await this._pc.addIceCandidate(new RTCIceCandidate(candidateJson));
    }
  }

  toggleMicrophone(mute) {
    if (this._localStream) {
      const track = this._localStream.getAudioTracks()[0];
      if (track) track.enabled = !mute;
    }
  }

  toggleCamera(disable) {
    if (this._localStream) {
      const track = this._localStream.getVideoTracks()[0];
      if (track) track.enabled = !disable;
    }
  }

  close() {
    if (this._localStream) {
      this._localStream.getTracks().forEach((t) => t.stop());
      this._localStream = null;
    }
    if (this._pc) {
      this._pc.close();
      this._pc = null;
    }
  }
}
