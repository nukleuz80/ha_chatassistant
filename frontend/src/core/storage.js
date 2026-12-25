export function safeGetStorage(key, fallback) {
  try {
    return (typeof window !== 'undefined' && window.localStorage && window.localStorage.getItem(key)) || fallback;
  } catch (e) {
    return fallback;
  }
}

export function safeSetStorage(key, val) {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(key, val);
    }
  } catch (e) {}
}

// Own keywords for a call transcript. They stay in this browser, separate for
// each Home Assistant user, and are never part of what the others receive.
export const CA_KEYWORDS_MAX = 1000;
export const caKeywords = {
  prefix: 'chatassistant_tx_keywords_',
  moved: new Map(),
  load(user) {
    try {
      const all = JSON.parse(window.localStorage.getItem(this.prefix + user));
      return all && typeof all === 'object' && !Array.isArray(all) ? all : {};
    } catch (e) {
      return {};
    }
  },
  save(user, all) {
    try {
      if (Object.keys(all).length) window.localStorage.setItem(this.prefix + user, JSON.stringify(all));
      else window.localStorage.removeItem(this.prefix + user);
      return true;
    } catch (e) {
      return false;
    }
  },
  get(user, name) {
    if (!user) return '';
    return String(this.load(user)[this.moved.get(name) || name]?.text || '');
  },
  // False when the browser refuses to store them
  set(user, name, text) {
    if (!user) return false;
    const all = this.load(user);
    const value = String(text || '').slice(0, CA_KEYWORDS_MAX);
    const key = this.moved.get(name) || name;
    if (value.trim()) all[key] = { text: value, at: Date.now(), seen: Date.now() };
    else delete all[key];
    return this.save(user, all);
  },
  // A call only gets its file name when it is over. Whoever left a conference
  // early has a part (earlier) before the whole transcript arrives.
  attach(user, filename, earlier = null) {
    if (!user) return;
    const all = this.load(user);
    // Two of them if the call grew into a conference
    const live = Object.keys(all).filter((name) => name.startsWith('live:'));
    const texts = [earlier, ...live].map((name) => all[name]?.text).filter(Boolean);
    if (!texts.length) return;
    for (const name of live) {
      this.moved.set(name, filename);
      delete all[name];
    }
    all[filename] = { text: texts.join('\n').slice(0, CA_KEYWORDS_MAX), at: Date.now(), seen: Date.now() };
    this.save(user, all);
  },
  // Keywords of a call that never got a transcript must not reach the next one
  startCall(user, name) {
    if (!user) return;
    const all = this.load(user);
    const old = Object.keys(all).filter((key) => key.startsWith('live:') && key !== name);
    if (!old.length) return;
    for (const key of old) delete all[key];
    this.save(user, all);
  },
  // Transcripts vanish on other devices or by age: their keywords go as well,
  // those of users who no longer sign in here after 30 days
  sweep(user, filenames) {
    const now = Date.now();
    const known = new Set(filenames);
    let users = [];
    try {
      users = Object.keys(window.localStorage).filter((key) => key.startsWith(this.prefix));
    } catch (e) { /* storage blocked: nothing kept either */ }
    for (const key of users) {
      const id = key.slice(this.prefix.length);
      const all = this.load(id);
      const before = JSON.stringify(all);
      for (const [name, entry] of Object.entries(all)) {
        const own = id === user;
        if (own && entry && known.has(name) && !(now - entry.seen < 24 * 3600 * 1000)) entry.seen = now;
        // An hour of grace: the list may be older than a transcript just saved
        const gone = own && !known.has(name) && !name.startsWith('live:') && !(now - entry?.at < 3600 * 1000);
        if (gone || !(now - entry?.seen < 30 * 24 * 3600 * 1000)) delete all[name];
      }
      if (JSON.stringify(all) !== before) this.save(id, all);
    }
  },
};

