import { caCleanRoomMedia } from '../core/errors.js';
import { caT } from '../core/i18n.js';
import { safeGetStorage, safeSetStorage } from '../core/storage.js';
import { CA_FEATURES, CA_MIN_PROTOCOL, CA_PROTOCOL, caCleanPeerVersion } from '../core/version.js';
import { CA_VERSION } from '../header.js';

// ==========================================
// 2b. RoomSignalingClient (Anonymous P2P Broker via WSS)
// ==========================================
export class RoomSignalingClient {
  static CHUNK = 12000;

  constructor(roomId, myName, onEvent, publicKey = null) {
    this._roomId = (roomId || '').trim().toLowerCase().replace(/[^a-z0-9_-]/g, '');
    this._myName = myName || caT('Gast');
    this._onEvent = onEvent;
    this._ws = null;
    this._myPeerId = null;
    this._partnerPeerId = null;
    this._heartbeatInterval = null;
    this._reconnectTimer = null;
    this._role = null;
    this._publicKey = publicKey;
    this._partnerPublicKey = null;
  }

  connect() {
    this.disconnect();
    if (!this._roomId) return;

    this._idTaken = false;
    this._partnerSeenAt = null;
    this._sentSinceOpen = false;
    this._openedAt = 0;
    this._role = safeGetStorage(`ca_role_${this._roomId}`, null);
    if (!this._role) {
      this._role = '1';
      safeSetStorage(`ca_role_${this._roomId}`, this._role);
    }
    const otherRole = this._role === '1' ? '2' : '1';
    this._myPeerId = `ca_${this._roomId}_${this._role}`;
    this._partnerPeerId = `ca_${this._roomId}_${otherRole}`;

    const token = Math.random().toString(36).substring(2, 10);
    const wsUrl = `wss://0.peerjs.com/peerjs?key=peerjs&id=${this._myPeerId}&token=${token}`;

    try {
      this._ws = new WebSocket(wsUrl);

      this._ws.onopen = () => {
        this._openedAt = Date.now();
        console.log('[ChatAssistant Room] Verbunden.');
        this._heartbeatInterval = setInterval(() => {
          if (this._ws && this._ws.readyState === WebSocket.OPEN) {
            this._ws.send(JSON.stringify({ type: 'HEARTBEAT' }));
            // Presence: the partner answers with PONG; silence means it left
            this.sendSignal('PING', this._presencePayload());
            this.sendPublicKey();
            if (this._partnerSeenAt && Date.now() - this._partnerSeenAt > 50000) {
              this._partnerSeenAt = 0;
              this._onEvent({ event_type: 'room_partner_offline', roomId: this._roomId });
            }
          }
        }, 15000);

        this._onEvent({
          event_type: 'room_connected',
          roomId: this._roomId,
          partnerId: this._partnerPeerId,
          role: this._role,
        });

        this.sendSignal('PING', this._presencePayload());
      };

      this._ws.onmessage = (event) => {
        let msg;
        try {
          msg = JSON.parse(event.data);
        } catch (e) {
          return;
        }
        const inner = this._unwrap(msg);
        if (inner) this._handleMessage(inner);
      };

      this._ws.onerror = (err) => {
        console.warn('[ChatAssistant Room] WebSocket Fehler:', err);
      };

      const socket = this._ws;
      this._ws.onclose = () => {
        if (this._ws !== socket) return; // replaced or closed on purpose
        if (this._idTaken) return; // reconnecting would be refused again
        // The public broker drops the sender instead of relaying (seen
        // 02.12.2026): report it rather than looking connected (v2.11.53)
        if (this._sentSinceOpen && this._openedAt && Date.now() - this._openedAt < 20000) {
          this._quickCloses = (this._quickCloses || 0) + 1;
          if (this._quickCloses === 2) {
            this._onEvent({ event_type: 'room_error', roomId: this._roomId, reason: 'relay_broken' });
          }
        }
        if (this._heartbeatInterval) clearInterval(this._heartbeatInterval);
        this._heartbeatInterval = null;
        if (this._reconnectTimer) clearTimeout(this._reconnectTimer);
        this._reconnectTimer = setTimeout(() => this.connect(), 10000);
      };
    } catch (err) {
      console.error('[ChatAssistant Room] Verbindungsfehler:', err);
    }
  }

  _handleMessage(msg) {
    if (!msg || !msg.type) return;

    if (msg.type === 'ID-TAKEN') {
      // Another tab or device already uses this role in the room
      this._idTaken = true;
      this._onEvent({ event_type: 'room_error', roomId: this._roomId, reason: 'id_taken' });
      return;
    }
    // The relay stamps the real sender into src: only the room partner may
    // ring, hang up or chat here (server notices like OPEN carry no src)
    const SIGNALS = ['PING', 'PONG', 'CHATKEY', 'OFFER', 'ANSWER', 'CANDIDATE', 'RENEGO', 'BYE', 'REJECT', 'CHAT', 'TRANSCRIPTION', 'TX_CONSENT', 'MUTE', 'EXPIRE', 'LEAVE'];
    if (SIGNALS.includes(msg.type) && msg.src !== this._partnerPeerId) return;
    if (msg.type === 'EXPIRE' || msg.type === 'LEAVE') {
      // EXPIRE: the server could not deliver to the partner; LEAVE: it left
      if (this._partnerSeenAt !== 0 || msg.type === 'LEAVE') {
        this._partnerSeenAt = 0;
        this._onEvent({ event_type: 'room_partner_offline', roomId: this._roomId });
      }
      return;
    }
    if (msg.src && msg.src === this._partnerPeerId) {
      this._partnerSeenAt = Date.now();
      this._quickCloses = 0;
    }

    if (msg.type === 'PING') {
      this.sendSignal('PONG', this._presencePayload());
      this.sendPublicKey();
      this._onEvent({
        event_type: 'room_partner_online',
        roomId: this._roomId,
        partnerName: (msg.payload && msg.payload.senderName) || caT('Kumpel'),
        partnerVersion: caCleanPeerVersion(msg.payload && msg.payload.caVer),
      });
    } else if (msg.type === 'PONG') {
      this.sendPublicKey();
      this._onEvent({
        event_type: 'room_partner_online',
        roomId: this._roomId,
        partnerName: (msg.payload && msg.payload.senderName) || caT('Kumpel'),
        partnerVersion: caCleanPeerVersion(msg.payload && msg.payload.caVer),
      });
    } else if (msg.type === 'CHATKEY') {
      this._partnerPublicKey = msg.payload && msg.payload.public_key;
      this._onEvent({ event_type: 'room_chat_key', roomId: this._roomId });
    } else if (msg.type === 'OFFER') {
      this._onEvent({
        event_type: 'incoming_call',
        caller_id: 'room_partner',
        caller_name: (msg.payload && msg.payload.caller_name) || caT('Kumpel (Raum: {0})', this._roomId),
        call_mode: (msg.payload && msg.payload.call_mode) || 'video',
        sdp: msg.payload && msg.payload.sdp,
        is_room: true,
      });
    } else if (msg.type === 'ANSWER') {
      this._onEvent({
        event_type: 'call_answered',
        callee_id: 'room_partner',
        accepted_mode: (msg.payload && msg.payload.accepted_mode) || 'video',
        sdp: msg.payload && msg.payload.sdp,
        is_room: true,
      });
    } else if (msg.type === 'CANDIDATE') {
      this._onEvent({
        event_type: 'ice_candidate',
        candidate: msg.payload && msg.payload.candidate,
      });
    } else if (msg.type === 'RENEGO') {
      this._onEvent({
        event_type: 'renegotiate',
        sender_id: 'room_partner',
        sdp: msg.payload && msg.payload.sdp,
      });
    } else if (msg.type === 'BYE') {
      this._onEvent({
        event_type: 'call_ended',
        reason: (msg.payload && msg.payload.reason) || 'hangup',
      });
    } else if (msg.type === 'REJECT') {
      this._onEvent({
        event_type: 'call_rejected',
        reason: (msg.payload && msg.payload.reason) || 'declined',
      });
    } else if (msg.type === 'CHAT') {
      this._onEvent({
        event_type: 'chat_message',
        sender_id: 'room_partner',
        text: msg.payload && msg.payload.text,
        image: msg.payload && msg.payload.image,
        media: caCleanRoomMedia(msg.payload && msg.payload.media),
        encrypted: msg.payload && msg.payload.encrypted,
        direct: !(msg.payload && msg.payload.in_call),
        timestamp: (msg.payload && msg.payload.timestamp) || Date.now(),
      });
    } else if (msg.type === 'MUTE') {
      this._onEvent({
        event_type: 'peer_muted',
        sender_id: 'room_partner',
        muted: !!(msg.payload && msg.payload.muted),
      });
    } else if (msg.type === 'TX_CONSENT') {
      this._onEvent({
        event_type: 'transcript_consent',
        sender_id: 'room_partner',
        sender_name: (msg.payload && msg.payload.senderName) || caT('Kumpel'),
        action: msg.payload && msg.payload.action,
      });
    } else if (msg.type === 'TRANSCRIPTION') {
      this._onEvent({
        event_type: 'transcription',
        sender_id: 'room_partner',
        text: msg.payload && msg.payload.text,
        is_final: msg.payload && msg.payload.is_final,
      });
    }
  }

  // Since late 2026 the public PeerJS server only relays messages shaped like
  // its own (OFFER/ANSWER/CANDIDATE with known fields, ~17 KB at most) and
  // drops the rest. Every room signal therefore travels as a CANDIDATE with
  // an extra "ca" field; big ones (pictures) go in pieces (v2.11.55).
  _wire(ca) {
    return JSON.stringify({
      type: 'CANDIDATE',
      dst: this._partnerPeerId,
      payload: { candidate: { candidate: '' }, type: 'data', connectionId: 'ca', ca },
    });
  }

  async sendPublicKey() {
    if (!this._publicKey) return;
    try {
      const publicKey = await this._publicKey;
      if (publicKey) this.sendSignal('CHATKEY', { public_key: publicKey });
    } catch (err) {
      console.warn('[ChatAssistant Room] Chat-Schlüssel konnte nicht gesendet werden:', err);
    }
  }

  /** Presence ping with name and version, so both sides see a mismatch (v2.49.0). */
  _presencePayload() {
    return {
      senderName: this._myName,
      caVer: { version: CA_VERSION, protocol: CA_PROTOCOL, min_protocol: CA_MIN_PROTOCOL, features: CA_FEATURES },
    };
  }

  sendSignal(type, payload = {}) {
    if (!this._ws || this._ws.readyState !== WebSocket.OPEN) return;
    this._sentSinceOpen = true;
    const body = JSON.stringify({ t: type, p: payload });
    if (body.length <= RoomSignalingClient.CHUNK) {
      this._ws.send(this._wire({ t: type, p: payload }));
      return;
    }
    const id = Math.random().toString(36).slice(2, 10);
    const n = Math.ceil(body.length / RoomSignalingClient.CHUNK);
    for (let i = 0; i < n; i++) {
      const d = body.slice(i * RoomSignalingClient.CHUNK, (i + 1) * RoomSignalingClient.CHUNK);
      this._ws.send(this._wire({ t: '_PART', id, i, n, d }));
    }
  }

  /** Turn a relayed message back into {type, src, payload}; null while incomplete. */
  _unwrap(msg) {
    const ca = msg && msg.type === 'CANDIDATE' && msg.payload && msg.payload.ca;
    if (!ca || typeof ca !== 'object') return msg; // server notices (OPEN, ID-TAKEN, EXPIRE)
    if (ca.t !== '_PART') return { type: ca.t, src: msg.src, payload: ca.p || {} };
    const n = Number(ca.n);
    const i = Number(ca.i);
    if (!(n > 1 && n <= 400 && i >= 0 && i < n) || typeof ca.d !== 'string') return null;
    this._parts = this._parts || new Map();
    const key = `${msg.src}|${ca.id}`;
    let entry = this._parts.get(key);
    if (!entry) {
      entry = { pieces: new Array(n), got: 0, at: Date.now() };
      this._parts.set(key, entry);
      for (const [k, v] of this._parts) {
        if (Date.now() - v.at > 60000) this._parts.delete(k); // lost pieces
      }
    }
    if (entry.pieces[i] === undefined) {
      entry.pieces[i] = ca.d;
      entry.got += 1;
    }
    if (entry.got < n) return null;
    this._parts.delete(key);
    try {
      const whole = JSON.parse(entry.pieces.join(''));
      return { type: whole.t, src: msg.src, payload: whole.p || {} };
    } catch (e) {
      return null;
    }
  }

  switchRole() {
    this._role = this._role === '1' ? '2' : '1';
    safeSetStorage(`ca_role_${this._roomId}`, this._role);
    this.connect();
  }

  disconnect() {
    if (this._heartbeatInterval) clearInterval(this._heartbeatInterval);
    this._heartbeatInterval = null;
    if (this._reconnectTimer) clearTimeout(this._reconnectTimer);
    this._reconnectTimer = null;
    if (this._ws) {
      const socket = this._ws;
      // Tell the partner right away instead of letting it wait for a timeout
      if (socket.readyState === WebSocket.OPEN) {
        try {
          socket.send(this._wire({ t: 'LEAVE', p: {} }));
        } catch (e) {
          console.debug('[ChatAssistant] Room leave failed:', e);
        }
      }
      this._ws = null; // makes the old onclose a no-op, no reconnect loop
      socket.onclose = null;
      socket.onmessage = null;
      socket.onerror = null;
      try { socket.close(); } catch (e) {
        console.debug('[ChatAssistant] Room socket close failed:', e);
      }
    }
  }
}

