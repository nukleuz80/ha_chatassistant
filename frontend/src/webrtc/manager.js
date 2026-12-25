import { caCapture } from '../audio/capture.js';
import { caListDevices, caResolveDevice } from '../audio/devices.js';
import { caT } from '../core/i18n.js';
import { safeGetStorage } from '../core/storage.js';
import { CA_RECONNECT_MS, CA_RESTART_RETRY_MS } from './reconnect.js';
import { CA_CAMERA_SAVER_KEY, CA_SCREEN_SHARE_CHANNEL, caCameraVideo, caDisplaySounds, caExternalPeer, caIsMobileDevice, caScreenAudioSupported, caSystemCheck } from './screen-share.js';

export class WebRTCManager {
  constructor(onRemoteStream, onIceCandidate, onRemoteStreamEnded = () => {}, iceServers = null) {
    this._onRemoteStream = onRemoteStream;
    this._onIceCandidate = onIceCandidate;
    this._onRemoteStreamEnded = onRemoteStreamEnded;
    this._peers = new Map(); // peerId -> { pc, peerName, stream }
    this._localStream = null;
    this._rawVideoTrack = null;
    this._filteredVideoTrack = null;
    this._screenShare = null;
    this.screenSettings = { local: true, external: true, quality: 'sharp', audio: false };
    this.screenAudio = false;
    this.onScreenShareChange = () => {};
    this.onScreenShareError = () => {};
    this._onRawVideoChange = null;
    this._dspConfig = {};
    this._iceServers = iceServers || null;
    this._localOnly = false;
    // Candidates that arrive before the peer or its remote description exist
    this._pendingCandidates = [];
    // ICE restart after a network switch (v2.59.0): offer/answer go out
    // through onRenegotiate, onPeerState reports reconnecting/recovered
    this.onRenegotiate = () => {};
    this.onPeerState = () => {};
    const onNet = () => this.restartAll();
    window.addEventListener('online', onNet);
    const conn = navigator.connection;
    if (conn && conn.addEventListener) conn.addEventListener('change', onNet);
  }

  _peerById(peerId) {
    let peer = this._peers.get(peerId);
    let id = peerId;
    if (!peer && this._peers.size === 1) [id, peer] = this._peers.entries().next().value;
    return peer ? { id, peer } : null;
  }

  /**
   * Calls between stations of the same home start without STUN/TURN (LAN
   * only). A phone that leaves the Wi-Fi needs them for the new path, so
   * a restart adds the configured servers (none in privacy mode "local").
   */
  _widenIce(pc) {
    try {
      const cfg = pc.getConfiguration();
      if (cfg.iceServers && cfg.iceServers.length) return;
      const servers = Array.isArray(this._iceServers) ? this._iceServers : [{ urls: 'stun:stun.cloudflare.com:3478' }];
      if (servers.length) pc.setConfiguration({ ...cfg, iceServers: servers });
    } catch (err) {
      console.debug('[ChatAssistant] Could not add ICE servers:', err);
    }
  }

  /** New ICE round over the current network; returns the offer or null. */
  async restartIce(peerId) {
    const found = this._peerById(peerId);
    if (!found) return null;
    const { peer } = found;
    const pc = peer.pc;
    if (pc.connectionState === 'closed' || pc.signalingState === 'closed') return null;
    if (peer.restartAt && Date.now() - peer.restartAt < 3000) return null;
    peer.restartAt = Date.now();
    if (pc.signalingState === 'have-local-offer') {
      // Last restart offer never got an answer (signaling was down too)
      try { await pc.setLocalDescription({ type: 'rollback' }); } catch (e) { return null; }
    } else if (pc.signalingState !== 'stable') {
      return null;
    }
    this._widenIce(pc);
    const offer = await pc.createOffer({ iceRestart: true });
    await pc.setLocalDescription(offer);
    return { type: offer.type, sdp: offer.sdp };
  }

  async _sendRestart(peerId) {
    try {
      const offer = await this.restartIce(peerId);
      if (offer) this.onRenegotiate(peerId, offer);
    } catch (err) {
      console.warn('[ChatAssistant] ICE restart failed:', err);
    }
  }

  /** Restart every open connection, e.g. after the network changed. */
  restartAll() {
    this._peers.forEach((peer, peerId) => {
      if (peer.pc.connectionState !== 'closed' && peer.pc.remoteDescription) this._sendRestart(peerId);
    });
  }

  /**
   * Offer or answer of a renegotiation from the partner. The side that
   * answered the call first gives way when both restart at once.
   */
  async applyRenegotiation(peerId, desc) {
    const found = this._peerById(peerId);
    if (!found || !desc || !desc.type) return null;
    const { id, peer } = found;
    const pc = peer.pc;
    if (desc.type === 'answer') {
      if (pc.signalingState === 'have-local-offer') {
        await pc.setRemoteDescription(new RTCSessionDescription(desc));
        this._flushCandidates(id);
      }
      return null;
    }
    if (desc.type !== 'offer') return null;
    if (pc.signalingState !== 'stable') {
      if (peer.offerer) return null; // our own restart wins
      try { await pc.setLocalDescription({ type: 'rollback' }); } catch (e) { /* implicit rollback below */ }
    }
    // Adding display audio must not enable STUN/TURN on a LAN call.
    const addingSound = !peer.screenAudio && (desc.sdp?.match(/^m=audio /gm) || []).length === 2;
    if (!addingSound) this._widenIce(pc);
    await pc.setRemoteDescription(new RTCSessionDescription(desc));
    if (addingSound) {
      const audio = pc.getTransceivers().filter((t) => t.receiver.track.kind === 'audio');
      if (audio[1]) {
        peer.screenAudio = audio[1];
        peer.screenAudio.direction = this._screenAudioDirection(peer);
        if (this._localStream) peer.screenAudio.sender.setStreams?.(this._localStream);
      }
    }
    this._flushCandidates(id);
    const answer = await pc.createAnswer();
    await pc.setLocalDescription(answer);
    return { type: answer.type, sdp: answer.sdp };
  }

  _flushCandidates(peerId) {
    const peer = this._peers.get(peerId);
    if (!peer || !peer.pc || !peer.pc.remoteDescription) return;
    const cutoff = Date.now() - 60000;
    const singlePeer = this._peers.size === 1;
    const keep = [];
    for (const item of this._pendingCandidates) {
      if (item.at < cutoff) continue;
      if (item.peerId === peerId || (singlePeer && item.peerId === 'p2p_default')) {
        peer.pc.addIceCandidate(new RTCIceCandidate(item.candidate))
          .catch((err) => console.debug('[ChatAssistant] Buffered ICE candidate rejected:', err));
      } else {
        keep.push(item);
      }
    }
    this._pendingCandidates = keep;
  }

  setIceServers(iceServers) {
    if (Array.isArray(iceServers)) {
      this._iceServers = iceServers;
    }
  }

  async acquireLocalStream(callMode = 'video', dspConfig = {}) {
    if (this._localStream) return this._localStream;

    this._dspConfig = dspConfig;
    // Fixed for the whole call: the setting applies from the next one
    this._cameraSaver = safeGetStorage(CA_CAMERA_SAVER_KEY, '') === '1';
    const constraints = {
      audio: {
        echoCancellation: dspConfig.echoCancellation !== false,
        noiseSuppression: dspConfig.noiseSuppression !== false,
        autoGainControl: dspConfig.autoGainControl !== false,
      },
      video: callMode === 'video' ? {
        ...caCameraVideo(this._cameraSaver),
        facingMode: 'user',
      } : false,
    };

    // Chosen microphone and camera (v2.29.0). Chrome ignores an "ideal"
    // deviceId, so ask for it exactly; the fallback below takes the default
    // device when the chosen one is busy or gone.
    const mic = await caResolveDevice('audioinput');
    const cam = constraints.video ? await caResolveDevice('videoinput') : { id: '', missing: false };
    if (mic.id) constraints.audio.deviceId = { exact: mic.id };
    if (constraints.video && cam.id) {
      constraints.video.deviceId = { exact: cam.id };
      delete constraints.video.facingMode;
    }
    this.deviceFallback = [mic.missing && caT('Mikrofon'), cam.missing && caT('Kamera')].filter(Boolean);

    // Without microphone/camera the station still joins and only listens
    // and watches (v2.9.2): no HTTPS, permission denied or no device.
    if (this._receiveOnly) return null;
    this._callMode = callMode;
    const media = navigator.mediaDevices;
    if (!media || !media.getUserMedia) {
      this._receiveOnly = true;
      this.mediaIssue = window.isSecureContext === false ? 'insecure' : 'unsupported';
      console.warn('[ChatAssistant] No getUserMedia (%s): joining receive-only', this.mediaIssue);
      return null;
    }
    try {
      try {
        this._localStream = await caCapture(constraints);
      } catch (devErr) {
        const pinned = constraints.audio.deviceId || (constraints.video && constraints.video.deviceId);
        if (!pinned || (devErr && (devErr.name === 'NotAllowedError' || devErr.name === 'SecurityError'))) throw devErr;
        // Chosen device busy or gone: take the default one instead
        console.warn('[ChatAssistant] Chosen device failed, using default:', devErr);
        if (constraints.audio.deviceId) { delete constraints.audio.deviceId; this.deviceFallback.push(caT('Mikrofon')); }
        if (constraints.video && constraints.video.deviceId) { delete constraints.video.deviceId; this.deviceFallback.push(caT('Kamera')); }
        this.deviceFallback = [...new Set(this.deviceFallback)];
        this._localStream = await caCapture(constraints);
      }
      this.mediaIssue = null;
      this._rawVideoTrack = this._localStream ? (this._localStream.getVideoTracks()[0] || null) : null;
      return this._localStream;
    } catch (err) {
      console.warn('[ChatAssistant] getUserMedia failed:', err);
      if (constraints.video && err && err.name !== 'NotAllowedError' && err.name !== 'SecurityError') {
        // No or busy camera: talk without picture
        try {
          this._localStream = await caCapture({ audio: constraints.audio, video: false });
          this.mediaIssue = 'camera';
          return this._localStream;
        } catch (err2) {
          console.warn('[ChatAssistant] Audio-only getUserMedia failed:', err2);
        }
      }
      this._receiveOnly = true;
      this.mediaIssue = err && (err.name === 'NotAllowedError' || err.name === 'SecurityError')
        ? 'denied' : 'unavailable';
      return null;
    }
  }

  _createPeer(peerId = 'p2p_default', peerName = '', localOnly = false) {
    if (this._peers.has(peerId)) {
      try { this._peers.get(peerId).pc.close(); } catch (e) {}
      this._peers.delete(peerId);
    }

    const useEmpty = Boolean(localOnly || this._localOnly);
    const config = {
      iceServers: useEmpty
        ? []
        : (Array.isArray(this._iceServers) ? this._iceServers : [{ urls: 'stun:stun.cloudflare.com:3478' }]),
    };

    const pc = new RTCPeerConnection(config);
    const external = peerId === 'p2p_default' ? !localOnly : caExternalPeer(peerId);
    const peerInfo = { pc, peerId, peerName: peerName || peerId, stream: null, external };
    this._peers.set(peerId, peerInfo);

    pc.ondatachannel = ({ channel }) => {
      if (channel.label === CA_SCREEN_SHARE_CHANNEL) this._bindScreenShareChannel(peerInfo, channel);
    };
    pc.onsignalingstatechange = () => {
      if (pc.signalingState !== 'stable' || this._peers.get(peerId) !== peerInfo) return;
      this.onScreenShareChange();
      if (peerInfo.audioRequested) this._offerScreenAudio(peerInfo).catch(this.onScreenShareError);
      // Include a conference peer that negotiated video during the share.
      const share = this._screenShare;
      if (share?.track && this._canShareWith(peerInfo)) {
        this._syncPeerVideo(peerInfo).catch(() => {
          if (this._screenShare === share && this._peers.get(peerId) === peerInfo) {
            this.stopScreenShare().then(this.onScreenShareError, this.onScreenShareError);
          }
        });
      }
    };

    pc.ontrack = (event) => {
      if (this._peers.get(peerId) !== peerInfo) return;
      // Without a stream id (some Safari/iOS offers) build our own stream
      // instead of dropping the track: the picture stayed missing (v2.11.43)
      let stream = event.streams && event.streams[0];
      if (!stream) {
        stream = peerInfo.stream || new MediaStream();
        if (!stream.getTracks().includes(event.track)) stream.addTrack(event.track);
      }
      const audio = pc.getTransceivers().filter((t) => t.receiver.track.kind === 'audio');
      const display = audio[1]?.receiver.track;
      if (display && stream.getTracks().includes(display)) {
        stream.removeTrack(display);
        caDisplaySounds.set(stream, new MediaStream([display]));
      }
      peerInfo.stream = stream;
      this._onRemoteStream(peerId, stream, peerInfo.peerName);
    };

    pc.onicecandidate = (event) => {
      if (event.candidate) {
        this._onIceCandidate(peerId, event.candidate.toJSON());
      }
    };

    pc.onconnectionstatechange = () => {
      const state = pc.connectionState;
      // A replaced connection (same peer joined again) must not remove the new one
      const current = () => {
        const info = this._peers.get(peerId);
        return !!info && info.pc === pc;
      };
      if (!current()) return;
      const broken = () => current() && pc.connectionState !== 'connected' && pc.connectionState !== 'closed';
      if (state === 'closed') {
        this._onRemoteStreamEnded(peerId, 'failed');
      } else if (state === 'connected') {
        this._startMeter();
        if (peerInfo.troubleSince) {
          peerInfo.troubleSince = 0;
          this.onPeerState(peerId, 'recovered');
        }
      } else if ((state === 'disconnected' || state === 'failed') && !peerInfo.troubleSince) {
        // Network switch or Wi-Fi hiccup (v2.59.0): negotiate a new path
        // over the current network and only give up after CA_RECONNECT_MS
        peerInfo.troubleSince = Date.now();
        this.onPeerState(peerId, 'reconnecting');
        const since = peerInfo.troubleSince;
        const attempt = () => {
          if (!broken() || peerInfo.troubleSince !== since) return;
          if (Date.now() - since >= CA_RECONNECT_MS) {
            peerInfo.troubleSince = 0;
            this._onRemoteStreamEnded(peerId, 'failed');
            return;
          }
          this._sendRestart(peerId);
          setTimeout(attempt, CA_RESTART_RETRY_MS);
        };
        // 'disconnected' often heals by itself within a moment
        setTimeout(attempt, state === 'failed' ? 0 : 2000);
        setTimeout(() => {
          if (broken() && peerInfo.troubleSince === since) {
            peerInfo.troubleSince = 0;
            this._onRemoteStreamEnded(peerId, 'failed');
          }
        }, CA_RECONNECT_MS);
      }
    };

    if (this._localStream) {
      this._localStream.getTracks().forEach((track) => {
        const sender = pc.addTrack(track, this._localStream);
        if (track.kind === 'video') peerInfo.videoSender = sender;
      });
    }

    return pc;
  }

  /** Measure a video call for the system check. Whatever fails here, the call goes on. */
  _startMeter() {
    if (this._meter || this._callMode !== 'video') return;
    const meter = { stop() {} };
    this._meter = meter;
    caSystemCheck().then(({ measureCall }) => {
      if (this._meter !== meter) return;
      this._meter = measureCall({
        saver: this._cameraSaver,
        connections: () => [...this._peers.values()].map((peer) => peer.pc).filter((pc) => pc.connectionState === 'connected'),
        camera: () => (!this._screenShare && this._rawVideoTrack?.enabled ? this._rawVideoTrack : null),
      });
    }).catch((err) => console.debug('[ChatAssistant] Call is not measured:', err));
  }

  _stopMeter() {
    const meter = this._meter;
    this._meter = null;
    try { meter?.stop(); } catch (err) { console.debug('[ChatAssistant] Measurement was not saved:', err); }
  }

  async initialize(callMode, dspConfig = {}, peerId = 'p2p_default', peerName = '', localOnly = false) {
    if (peerId === 'p2p_default') {
      this.closePeers();
    }
    this._localOnly = Boolean(localOnly);
    await this.acquireLocalStream(callMode, dspConfig);
    this._createPeer(peerId, peerName, Boolean(localOnly));
    return this._localStream;
  }

  async createOffer(peerId = 'p2p_default', localOnly = false) {
    if (typeof peerId !== 'string') peerId = 'p2p_default';
    let peer = this._peers.get(peerId);
    if (!peer) {
      this._createPeer(peerId, '', Boolean(localOnly));
      peer = this._peers.get(peerId);
    }
    if (!this._localStream && peer.pc.getTransceivers().length === 0) {
      // Receive-only: still ask for the peer's sound and picture
      peer.pc.addTransceiver('audio', { direction: 'recvonly' });
      if (this._callMode !== 'audio') peer.pc.addTransceiver('video', { direction: 'recvonly' });
    }
    if (peer.offerer === undefined) {
      peer.offerer = true;
      if (peer.pc.getTransceivers().some((t) => t.receiver.track.kind === 'video')) {
        this._bindScreenShareChannel(peer, peer.pc.createDataChannel(CA_SCREEN_SHARE_CHANNEL));
      }
    }
    const offer = await peer.pc.createOffer();
    await peer.pc.setLocalDescription(offer);
    return { type: offer.type, sdp: offer.sdp };
  }

  async handleOfferAndCreateAnswer(arg1, arg2, arg3, arg4) {
    let peerId = 'p2p_default';
    let offerSdp = arg1;
    let peerName = '';
    let localOnly = false;
    if (typeof arg1 === 'string' && arg2) {
      peerId = arg1;
      offerSdp = arg2;
      peerName = arg3 || '';
      localOnly = Boolean(arg4);
    } else {
      localOnly = Boolean(arg2);
    }
    let peer = this._peers.get(peerId);
    if (!peer) {
      this._createPeer(peerId, peerName, localOnly);
      peer = this._peers.get(peerId);
    }
    if (peer.offerer === undefined) peer.offerer = false;
    await peer.pc.setRemoteDescription(new RTCSessionDescription(offerSdp));
    this._flushCandidates(peerId);
    const answer = await peer.pc.createAnswer();
    await peer.pc.setLocalDescription(answer);
    return { type: answer.type, sdp: answer.sdp };
  }

  async handleAnswer(arg1, arg2) {
    let peerId = 'p2p_default';
    let answerSdp = arg1;
    if (typeof arg1 === 'string' && arg2) {
      peerId = arg1;
      answerSdp = arg2;
    }
    let peer = this._peers.get(peerId);
    if (!peer && this._peers.size === 1) {
      peer = this._peers.values().next().value;
    }
    if (peer && peer.pc) {
      await peer.pc.setRemoteDescription(new RTCSessionDescription(answerSdp));
      for (const [id, info] of this._peers) {
        if (info === peer) this._flushCandidates(id);
      }
    }
  }

  async addIceCandidate(arg1, arg2) {
    let peerId = 'p2p_default';
    let candidateJson = arg1;
    if (typeof arg1 === 'string' && arg2) {
      peerId = arg1;
      candidateJson = arg2;
    }
    if (!candidateJson) return;
    let peer = this._peers.get(peerId);
    if (!peer && this._peers.size === 1) {
      peer = this._peers.values().next().value;
    }
    if (!peer || !peer.pc || !peer.pc.remoteDescription) {
      // Callee still ringing or offer/answer not applied yet: keep it
      this._pendingCandidates.push({ peerId, candidate: candidateJson, at: Date.now() });
      if (this._pendingCandidates.length > 200) this._pendingCandidates.shift();
      return;
    }
    try {
      await peer.pc.addIceCandidate(new RTCIceCandidate(candidateJson));
    } catch (err) {
      // Candidate of an older or newer ICE round (restart in flight)
      console.debug('[ChatAssistant] ICE candidate rejected:', err);
    }
  }

  /** Device of the running microphone or camera track. */
  currentDevice(kind) {
    const stream = this._localStream;
    const track = stream && (kind === 'audioinput' ? stream.getAudioTracks()[0] : stream.getVideoTracks()[0]);
    if (!track) return '';
    const settings = track.getSettings ? track.getSettings() : {};
    return settings.deviceId || '';
  }

  _screenAudioDirection(peer) {
    const settings = this.screenSettings;
    return settings.audio && settings[peer.external ? 'external' : 'local'] ? 'sendrecv' : 'recvonly';
  }

  _canShareWith(peer) {
    const settings = this._screenShare?.grant || this.screenSettings;
    return Boolean(settings[peer.external ? 'external' : 'local']
      && peer.videoSender && peer.pc.signalingState !== 'closed' && peer.pc.getTransceivers().some((t) =>
      t.sender === peer.videoSender && (t.currentDirection === 'sendrecv' || t.currentDirection === 'sendonly')
    ));
  }

  screenShareBlockReason() {
    const { local, external, enabled } = this.screenSettings;
    if (!(enabled ?? (local || external))) return 'off';
    const peers = [...this._peers.values()];
    if (!peers.length) return 'receiver';
    if (!peers.some((peer) => peer.external ? external : local)) return 'permission';
    if (!window.isSecureContext) return 'insecure';
    if (caIsMobileDevice() || typeof navigator.mediaDevices?.getDisplayMedia !== 'function') return 'device';
    return peers.some((peer) => this._canShareWith(peer)) ? null : 'receiver';
  }

  canShareScreen() {
    return this.screenShareBlockReason() === null;
  }

  canShareAudio() {
    return this.screenSettings.audio && caScreenAudioSupported() && [...this._peers.values()].some((peer) =>
      this._canShareWith(peer) && peer.supportsScreenAudio
    );
  }

  get screenSharePending() {
    return Boolean(this._screenShare && !this._screenShare.track);
  }

  get screenStream() {
    return this._screenShare?.stream || null;
  }

  get previewStream() {
    return this.screenStream || this._localStream;
  }

  isRemoteScreen(stream) {
    return Boolean(stream && [...this._peers.values()].some((peer) => peer.stream === stream && peer.remoteScreen));
  }

  _bindScreenShareChannel(peer, channel) {
    if (peer.screenChannel) return;
    peer.screenChannel = channel;
    channel.onopen = () => {
      if (channel.readyState === 'open') channel.send('screen-audio-v1');
      if (peer.sendingScreen) this._sendScreenState(peer);
    };
    channel.onmessage = ({ data }) => {
      if (data === 'screen-audio-v1' && !peer.supportsScreenAudio) {
        peer.supportsScreenAudio = true;
        this.onScreenShareChange();
        if (this._screenShare?.audio) this._syncPeerVideo(peer).catch(this.onScreenShareError);
        return;
      }
      if (data === 'screen-audio-request' && peer.offerer && peer.supportsScreenAudio) {
        peer.audioRequested = true;
        this._offerScreenAudio(peer).catch(this.onScreenShareError);
        return;
      }
      if (data !== 'screen' && data !== 'camera') return;
      const sharing = data === 'screen';
      if (Boolean(peer.remoteScreen) === sharing) return;
      peer.remoteScreen = sharing;
      this.onScreenShareChange();
    };
    channel.onclose = () => {
      peer.supportsScreenAudio = false;
      peer.audioRequested = false;
      peer.remoteScreen = false;
      this.onScreenShareChange();
    };
  }

  _sendScreenState(peer) {
    if (peer.screenChannel?.readyState === 'open') {
      try { peer.screenChannel.send(peer.sendingScreen ? 'screen' : 'camera'); } catch (_e) { /* Channel closed. */ }
    }
  }

  // Only the original offerer adds the extra m-line, even if both users
  // start sharing at once. A pending ICE restart gets to finish first.
  async _offerScreenAudio(peer) {
    const pc = peer.pc;
    if (pc.signalingState !== 'stable') return;
    peer.audioRequested = false;
    if (peer.screenAudio || !peer.supportsScreenAudio) return;
    peer.screenAudio = pc.addTransceiver('audio', {
      direction: this._screenAudioDirection(peer),
      streams: this._localStream ? [this._localStream] : [],
    });
    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
    this.onRenegotiate(peer.peerId, { type: offer.type, sdp: offer.sdp });
  }

  _syncPeerVideo(peer) {
    // Serialize camera/filter changes, sharing and restoration for this sender.
    const update = (peer.videoUpdate || Promise.resolve()).catch(() => {}).then(async () => {
      const sender = peer.videoSender;
      if (!sender || peer.pc.signalingState === 'closed') return false;
      const screen = this._screenShare?.track;
      const sharing = screen?.readyState === 'live' && this._canShareWith(peer);
      const camera = this._localStream?.getVideoTracks()[0] || null;
      const track = sharing ? screen : camera;
      try {
        if (sender.track !== track) await sender.replaceTrack(track);
        const sound = sharing && peer.supportsScreenAudio ? this._screenShare?.audio : null;
        const audio = peer.screenAudio;
        if (audio) {
          const canSend = ['sendrecv', 'sendonly'].includes(audio.currentDirection);
          const next = canSend && sound ? sound : null;
          if (audio.sender.track !== next) await audio.sender.replaceTrack(next);
        } else if (sound?.readyState === 'live') {
          if (peer.offerer) await this._offerScreenAudio(peer);
          else if (peer.screenChannel?.readyState === 'open') peer.screenChannel.send('screen-audio-request');
        }
      } finally {
        const sendingScreen = Boolean(sharing && sender.track === this._screenShare?.track);
        if (Boolean(peer.sendingScreen) !== sendingScreen) {
          peer.sendingScreen = sendingScreen;
          this._sendScreenState(peer);
        }
      }
      return Boolean(peer.sendingScreen);
    });
    peer.videoUpdate = update;
    return update;
  }

  async toggleScreenShare() {
    if (this.screenSharePending) return;
    if (this._screenShare) {
      await this.stopScreenShare();
      return;
    }
    if (!this.canShareScreen()) return;
    const share = {};
    this._screenShare = share;
    try {
      const smooth = this.screenSettings.quality === 'smooth';
      const audio = Boolean(this.screenAudio && this.canShareAudio());
      // Keep user activation for the picker. Never feed the call tab or
      // mixed system output back into the call when sharing tab audio.
      const capture = navigator.mediaDevices.getDisplayMedia({
        video: {
          width: { max: smooth ? 1280 : 1920 }, height: { max: smooth ? 720 : 1080 },
          frameRate: { max: smooth ? 30 : 15 },
        },
        audio,
        ...(audio ? { selfBrowserSurface: 'exclude', systemAudio: 'exclude' } : {}),
      });
      this.onScreenShareChange();
      const stream = await capture;
      if (this._screenShare !== share) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      share.stream = stream;
      share.grant = this.authorizeScreenShare ? await this.authorizeScreenShare() : this.screenSettings;
      if (this._screenShare !== share) return;
      const sound = stream.getAudioTracks()[0];
      if (audio && share.grant.audio && sound?.readyState === 'live') {
        share.audio = sound;
        sound.onended = () => {
          if (this._screenShare !== share) return;
          share.audio = null;
          for (const peer of this._peers.values()) {
            this._syncPeerVideo(peer).catch(this.onScreenShareError);
          }
        };
      } else if (sound) sound.stop();
      share.track = stream.getVideoTracks()[0];
      if (!share.track || share.track.readyState !== 'live') throw new Error('No live display track');
      share.track.onended = () => {
        if (this._screenShare === share) this.stopScreenShare().catch(() => this.onScreenShareError());
      };
      const peers = [...this._peers.values()].filter((peer) => this._canShareWith(peer));
      const results = await Promise.allSettled(peers.map((peer) => this._syncPeerVideo(peer)));
      if (this._screenShare !== share) return;
      const failed = results.some((result, index) => result.status === 'rejected' && this._canShareWith(peers[index]));
      if (failed || !results.some((result) => result.value === true)) {
        throw new Error('Could not replace the video track');
      }
      this.onScreenShareChange();
    } catch (err) {
      if (this._screenShare !== share) return;
      await this.stopScreenShare();
      if (err?.name !== 'NotAllowedError' && err?.name !== 'AbortError') throw err;
    }
  }

  _discardScreenShare() {
    const share = this._screenShare;
    this._screenShare = null;
    if (share?.track) share.track.onended = null;
    if (share?.audio) share.audio.onended = null;
    share?.stream?.getTracks().forEach((track) => track.stop());
  }

  async stopScreenShare() {
    const hadTrack = Boolean(this._screenShare?.track);
    this._discardScreenShare();
    this.onScreenShareChange();
    if (!hadTrack) return;
    const peers = [...this._peers.values()];
    const results = await Promise.allSettled(peers.map((peer) => this._syncPeerVideo(peer)));
    if (results.some((result, index) => result.status === 'rejected' && peers[index].pc.signalingState !== 'closed')) {
      throw new Error('Could not restore the video track');
    }
  }

  /** Swap microphone or camera during a call without a new offer (v2.29.0). */
  async switchDevice(kind, deviceId, videoPick = null) {
    const stream = this._localStream;
    if (!stream) return false;
    const isAudio = kind === 'audioinput';
    const old = isAudio ? stream.getAudioTracks()[0] : (this._rawVideoTrack || stream.getVideoTracks()[0]);
    if (!isAudio && !old) return false; // audio call: no camera to swap
    const dsp = this._dspConfig || {};
    const pick = deviceId ? { deviceId: { exact: deviceId } } : {};
    const constraints = isAudio
      ? { audio: { echoCancellation: dsp.echoCancellation !== false, noiseSuppression: dsp.noiseSuppression !== false, autoGainControl: dsp.autoGainControl !== false, ...pick } }
      : { video: { ...caCameraVideo(this._cameraSaver), ...(videoPick || (deviceId ? pick : { facingMode: 'user' })) } };
    let fresh;
    try {
      fresh = (await caCapture(constraints)).getTracks()[0];
    } catch (err) {
      // Some cameras and headsets open only once: free the old one and retry
      if (!old || (err && err.name !== 'NotReadableError' && err.name !== 'AbortError')) throw err;
      old.stop();
      fresh = (await caCapture(constraints)).getTracks()[0];
    }
    if (this._localStream !== stream) {
      fresh.stop();
      return false;
    }
    if (old) fresh.enabled = old.enabled;
    if (!isAudio) {
      this._rawVideoTrack = fresh;
      if (this._filteredVideoTrack) {
        if (old && old !== fresh) old.stop();
        if (this._onRawVideoChange) this._onRawVideoChange(fresh);
        return true;
      }
      try {
        await this._setCameraTrack(fresh);
      } catch (err) {
        if (this._rawVideoTrack === fresh) this._rawVideoTrack = old;
        fresh.stop();
        throw err;
      }
      old.stop();
      return true;
    }
    for (const peer of this._peers.values()) {
      const sender = peer.pc.getSenders().find((x) => x !== peer.screenAudio?.sender && x.track && x.track.kind === fresh.kind);
      if (sender) await sender.replaceTrack(fresh);
    }
    const streamOld = stream.getAudioTracks()[0];
    if (streamOld) {
      stream.removeTrack(streamOld);
      streamOld.stop();
    }
    if (old && old !== streamOld) old.stop();
    stream.addTrack(fresh);
    return true;
  }

  /** Replace active outgoing/local video track with a filtered canvas track (or restore raw camera). */
  async setVideoFilterTrack(filteredTrack) {
    this._filteredVideoTrack = filteredTrack || null;
    const stream = this._localStream;
    const active = this._filteredVideoTrack || this._rawVideoTrack;
    if (!stream || !active) return false;
    await this._setCameraTrack(active);
    return true;
  }

  async _setCameraTrack(active) {
    const stream = this._localStream;
    const current = stream.getVideoTracks()[0];
    if (current && current !== active) {
      stream.removeTrack(current);
    }
    if (!stream.getVideoTracks().includes(active)) {
      stream.addTrack(active);
    }
    try {
      await Promise.all([...this._peers.values()].map((peer) => this._syncPeerVideo(peer)));
    } catch (err) {
      if (this._localStream === stream && current !== active && stream.getVideoTracks()[0] === active) {
        stream.removeTrack(active);
        if (current) stream.addTrack(current);
        await Promise.allSettled([...this._peers.values()].map((peer) => this._syncPeerVideo(peer)));
      }
      throw err;
    }
  }

  /**
   * Front <-> rear camera (v2.30.0). Phones report facingMode; elsewhere
   * step to the next camera. Returns the new facing ('user',
   * 'environment' or 'other'), or '' without a camera.
   */
  async flipCamera() {
    const stream = this._localStream;
    const track = this._rawVideoTrack || (stream && stream.getVideoTracks()[0]);
    if (!track) return '';
    const settings = track.getSettings ? track.getSettings() : {};
    if (settings.facingMode === 'user' || settings.facingMode === 'environment') {
      const next = settings.facingMode === 'user' ? 'environment' : 'user';
      try {
        await this.switchDevice('videoinput', '', { facingMode: { exact: next } });
        return next;
      } catch (err) {
        if (!err || (err.name !== 'OverconstrainedError' && err.name !== 'NotFoundError')) throw err;
      }
    }
    const cams = await caListDevices('videoinput');
    if (cams.length < 2) return '';
    const i = cams.findIndex((d) => d.deviceId === settings.deviceId);
    await this.switchDevice('videoinput', cams[(i + 1) % cams.length].deviceId);
    const now = this._rawVideoTrack || stream.getVideoTracks()[0];
    const fm = now && now.getSettings ? now.getSettings().facingMode : '';
    return fm || 'other';
  }

  toggleMicrophone(mute) {
    if (this._localStream) {
      const track = this._localStream.getAudioTracks()[0];
      if (track) track.enabled = !mute;
    }
  }

  toggleCamera(disable) {
    if (this._rawVideoTrack) this._rawVideoTrack.enabled = !disable;
    if (this._filteredVideoTrack) this._filteredVideoTrack.enabled = !disable;
    if (this._localStream) {
      const track = this._localStream.getVideoTracks()[0];
      if (track) track.enabled = !disable;
    }
  }

  closePeer(peerId) {
    const peer = this._peers.get(peerId);
    if (peer) {
      try { peer.pc.close(); } catch (e) {}
      this._peers.delete(peerId);
      if (!this._peers.size) this._stopMeter();
      this._onRemoteStreamEnded(peerId);
    }
  }

  closePeers() {
    this._stopMeter();
    this._peers.forEach((peer, peerId) => {
      try { peer.pc.close(); } catch (e) {}
      this._onRemoteStreamEnded(peerId);
    });
    this._peers.clear();
  }

  close() {
    this._discardScreenShare();
    if (this._rawVideoTrack) {
      try { this._rawVideoTrack.stop(); } catch (_e) {}
      this._rawVideoTrack = null;
    }
    if (this._filteredVideoTrack) {
      try { this._filteredVideoTrack.stop(); } catch (_e) {}
      this._filteredVideoTrack = null;
    }
    if (this._localStream) {
      this._localStream.getTracks().forEach((t) => t.stop());
      this._localStream = null;
    }
    this._receiveOnly = false;
    this.mediaIssue = null;
    this.closePeers();
    this._pendingCandidates = [];
  }
}

