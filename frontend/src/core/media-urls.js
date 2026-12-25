/**
 * Signed URLs of one HA connection. HA signs with a new key after every
 * restart and counts requests with an old URL as failed logins, so nothing
 * signed before a disconnect may be used again.
 */
class CaSignedUrls {
  constructor(connection) {
    this._connection = connection;
    this._urls = new Map();
    this._watchers = new Set();
    this._waiting = [];
    this._run = 0;
    connection.addEventListener?.('disconnected', () => this._reset(false));
    connection.addEventListener?.('ready', () => this._reset(true));
  }

  _reset(ready) {
    this._run += 1;
    this._urls.clear();
    if (ready) this._waiting.splice(0).forEach((resolve) => resolve());
    for (const watcher of [...this._watchers]) {
      try { watcher(ready); } catch (err) { console.warn('[ChatAssistant] Signed URLs:', err); }
    }
  }

  /** fn(ready) runs after the URLs were dropped: false = connection lost, true = back. */
  watch(fn) { this._watchers.add(fn); }

  unwatch(fn) { this._watchers.delete(fn); }

  keys() { return this._urls.keys(); }

  delete(path) { return this._urls.delete(path); }

  peek(path) {
    const hit = this._urls.get(path);
    return hit && hit.expires > Date.now() ? hit.url : '';
  }

  async get(hass, path, seconds) {
    for (;;) {
      const known = this.peek(path);
      if (known) return known;
      if (this._connection.connected === false) {
        await new Promise((resolve) => { this._waiting.push(resolve); });
      }
      const run = this._run;
      const asked = Date.now();
      try {
        const { path: url } = await hass.callWS({ type: 'auth/sign_path', path, expires: seconds });
        if (run === this._run) {
          // Some time in reserve, so that a slow download still starts in time
          this._urls.set(path, { url, expires: asked + seconds * 900 });
          return url;
        }
      } catch (err) {
        // Lost with the connection: ask again once it is back
        if (run === this._run && this._connection.connected !== false) throw err;
      }
    }
  }
}

const caSignedUrlStores = new WeakMap();

export function caSignedUrls(hass) {
  const connection = hass.connection || hass;
  if (!caSignedUrlStores.has(connection)) caSignedUrlStores.set(connection, new CaSignedUrls(connection));
  return caSignedUrlStores.get(connection);
}

// Completely loaded players never ask the server again
export function caFullyBuffered(el) {
  const { buffered, duration } = el;
  return Boolean(buffered?.length && buffered.start(0) < 0.25 && buffered.end(0) >= duration - 0.25);
}

// Only our own blob: URLs and signed call-media paths are ever used as a
// source. The server deletes the files after a day, just like the signature.
export function caChatMediaSrc(md) {
  const src = (md && md.src) || '';
  if (src.startsWith('blob:')) return src;
  return src.startsWith('/api/chatassistant/call_media/') && !(md.until <= Date.now()) ? src : '';
}

