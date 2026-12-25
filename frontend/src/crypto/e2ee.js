import { caT } from '../core/i18n.js';
import { safeGetStorage, safeSetStorage } from '../core/storage.js';
import { caBytesToBase64 } from '../ui/bytes.js';

export class CaChatE2ee {
  constructor(stationId) {
    this._stationId = stationId;
    this._promise = null;
  }

  async ensureKeys() {
    if (!this._promise) this._promise = this._loadOrCreateKeys();
    return this._promise;
  }

  async _loadOrCreateKeys() {
    if (!globalThis.crypto || !globalThis.crypto.subtle) {
      throw new Error(caT('Dieser Browser unterstützt keine Ende-zu-Ende-Verschlüsselung.'));
    }
    const storageKey = `chatassistant_e2ee_${this._stationId}`;
    let privateJwk = null;
    try {
      privateJwk = JSON.parse(safeGetStorage(storageKey, 'null'));
    } catch (_err) {}
    let pair;
    if (privateJwk && privateJwk.kty === 'EC' && privateJwk.crv === 'P-256' && privateJwk.d) {
      const privateKey = await crypto.subtle.importKey(
        'jwk', privateJwk, { name: 'ECDH', namedCurve: 'P-256' }, false, ['deriveKey']
      );
      pair = { privateKey, publicKey: null, publicJwk: { kty: 'EC', crv: 'P-256', x: privateJwk.x, y: privateJwk.y } };
    } else {
      const generated = await crypto.subtle.generateKey(
        { name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveKey']
      );
      const exportedPrivate = await crypto.subtle.exportKey('jwk', generated.privateKey);
      safeSetStorage(storageKey, JSON.stringify(exportedPrivate));
      pair = {
        privateKey: generated.privateKey,
        publicKey: generated.publicKey,
        publicJwk: null,
      };
      pair.publicJwk = await crypto.subtle.exportKey('jwk', generated.publicKey);
    }
    this._privateKey = pair.privateKey;
    this._publicJwk = {
      kty: 'EC',
      crv: 'P-256',
      x: pair.publicJwk.x,
      y: pair.publicJwk.y,
    };
    return this._publicJwk;
  }

  async publicKey() {
    await this.ensureKeys();
    return { ...this._publicJwk };
  }

  async _sharedKey(publicJwk) {
    await this.ensureKeys();
    const publicKey = await crypto.subtle.importKey(
      'jwk',
      { kty: 'EC', crv: 'P-256', x: publicJwk.x, y: publicJwk.y },
      { name: 'ECDH', namedCurve: 'P-256' },
      false,
      []
    );
    return crypto.subtle.deriveKey(
      { name: 'ECDH', public: publicKey },
      this._privateKey,
      { name: 'AES-GCM', length: 256 },
      false,
      ['encrypt', 'decrypt']
    );
  }

  async prepare(recipients) {
    await this.ensureKeys();
    const entries = Object.entries(recipients || {});
    if (!entries.length) throw new Error(caT('Für diesen Kontakt ist noch kein Schlüssel verfügbar.'));
    const contentKey = await crypto.subtle.generateKey(
      { name: 'AES-GCM', length: 256 }, true, ['encrypt', 'decrypt']
    );
    const rawKey = await crypto.subtle.exportKey('raw', contentKey);
    const wrapped = {};
    for (const [recipientId, publicJwk] of entries) {
      const shared = await this._sharedKey(publicJwk);
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const encrypted = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, shared, rawKey);
      wrapped[String(recipientId)] = {
        iv: caBytesToBase64(iv),
        key: caBytesToBase64(new Uint8Array(encrypted)),
      };
    }
    return { contentKey, wrapped, senderPublic: { ...this._publicJwk } };
  }

  async seal(session, payload) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const bytes = new TextEncoder().encode(JSON.stringify(payload));
    const encrypted = await crypto.subtle.encrypt(
      { name: 'AES-GCM', iv }, session.contentKey, bytes
    );
    return {
      version: 1,
      algorithm: 'ECDH-P256+A256GCM',
      sender_public: session.senderPublic,
      recipients: session.wrapped,
      iv: caBytesToBase64(iv),
      ciphertext: caBytesToBase64(new Uint8Array(encrypted)),
    };
  }

  async encryptBlob(session, blob) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const encrypted = await crypto.subtle.encrypt(
      { name: 'AES-GCM', iv }, session.contentKey, await blob.arrayBuffer()
    );
    return {
      blob: new Blob([encrypted], { type: 'application/octet-stream' }),
      iv: caBytesToBase64(iv),
    };
  }

  async open(envelope, recipientId, expectedSenderPublic = null) {
    if (!envelope || envelope.version !== 1 || envelope.algorithm !== 'ECDH-P256+A256GCM') {
      throw new Error(caT('Unbekanntes verschlüsseltes Chatformat.'));
    }
    const wrapped = envelope.recipients && envelope.recipients[String(recipientId)];
    if (!wrapped) throw new Error(caT('Diese Nachricht ist nicht für diese Station verschlüsselt.'));
    const senderPublic = envelope.sender_public;
    if (
      expectedSenderPublic
      && (expectedSenderPublic.x !== senderPublic.x || expectedSenderPublic.y !== senderPublic.y)
    ) {
      throw new Error(caT('Schlüssel der Gegenstelle hat sich unerwartet geändert.'));
    }
    const shared = await this._sharedKey(senderPublic);
    const rawKey = await crypto.subtle.decrypt(
      {
        name: 'AES-GCM',
        iv: Uint8Array.from(atob(wrapped.iv), (c) => c.charCodeAt(0)),
      },
      shared,
      Uint8Array.from(atob(wrapped.key), (c) => c.charCodeAt(0))
    );
    const contentKey = await crypto.subtle.importKey(
      'raw', rawKey, { name: 'AES-GCM' }, false, ['decrypt']
    );
    const plain = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: Uint8Array.from(atob(envelope.iv), (c) => c.charCodeAt(0)) },
      contentKey,
      Uint8Array.from(atob(envelope.ciphertext), (c) => c.charCodeAt(0))
    );
    return { payload: JSON.parse(new TextDecoder().decode(plain)), contentKey };
  }

  async decryptBlob(contentKey, encryptedBlob, iv) {
    const plain = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: Uint8Array.from(atob(iv), (c) => c.charCodeAt(0)) },
      contentKey,
      await encryptedBlob.arrayBuffer()
    );
    return new Blob([plain]);
  }
}

