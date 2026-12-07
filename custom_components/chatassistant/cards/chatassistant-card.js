/**
 * ChatAssistant Lovelace Card
 * Self-contained modular architecture: E2EE Video & Voice Intercom with Mutual Consent,
 * Multi-Party WebRTC Mesh Intercom, Doorbell Snapshot Archiving, Live Transcription & Chat.
 * Version: 2.62.2
 */

// Served by the integration itself (v2.8.1+), whichever way the card is loaded
const CA_ICON_URL = '/chatassistant_card/icon.svg';
// Shown next to the title, so the active version is visible at a glance (v2.26.0)
const CA_VERSION = '2.62.2';
const CA_GLOBAL_DOORBELL_KEY = 'chatassistant_global_doorbell_';

// Translations (v2.61.9): the German text is the key; every other language
// gets English. The table is caEnTexts() at the end of the file.
let caLangCode = (() => {
  try {
    const chosen = JSON.parse(localStorage.getItem('selectedLanguage') || 'null');
    if (chosen) return String(chosen);
  } catch (_e) { /* no storage */ }
  return (typeof navigator !== 'undefined' && navigator.language) || 'de';
})();
let caEnTable = null;

// Tables of texts built while the file loads (v2.61.17). Home Assistant tells
// the card its language only later, so they hold the German text marked with
// caK() and are translated again whenever the language changes.
const caTextKeys = new Set();
const caTables = [];
const caTableOriginals = new WeakMap();
function caK(text) {
  caTextKeys.add(text);
  return text;
}
function caLocalizeIn(obj) {
  let orig = caTableOriginals.get(obj);
  if (!orig) {
    orig = {};
    for (const [k, v] of Object.entries(obj)) if (typeof v === 'string' && caTextKeys.has(v)) orig[k] = v;
    caTableOriginals.set(obj, orig);
  }
  for (const [k, v] of Object.entries(orig)) obj[k] = caT(v);
  for (const v of Object.values(obj)) if (v && typeof v === 'object') caLocalizeIn(v);
}
function caTable(obj) {
  caTables.push(obj);
  caLocalizeIn(obj);
  return obj;
}

function caSetLang(hass) {
  const lang = hass && ((hass.locale && hass.locale.language) || hass.language);
  if (!lang || String(lang) === caLangCode) return;
  caLangCode = String(lang);
  caTables.forEach(caLocalizeIn);
}

function caIsGerman() {
  return caLangCode.toLowerCase().startsWith('de');
}

function caLocale() {
  return caIsGerman() ? 'de-DE' : caLangCode;
}

function caT(text, ...args) {
  let out = text;
  if (!caIsGerman()) {
    if (!caEnTable) caEnTable = caEnTexts();
    out = caEnTable[text] || text;
  }
  if (args.length) out = out.replace(/\{(\d+)\}/g, (m, i) => (args[i] === undefined ? m : String(args[i])));
  return out;
}

// Building an Intl.DateTimeFormat is slow; the card formats hundreds of
// dates per render, so formatters are kept per locale and options (D9).
const caFmtCache = new Map();
function caFmt(options) {
  const key = `${caLocale()}|${JSON.stringify(options)}`;
  let fmt = caFmtCache.get(key);
  if (!fmt) {
    fmt = new Intl.DateTimeFormat(caLocale(), options);
    caFmtCache.set(key, fmt);
  }
  return fmt;
}

// Version notice between connection partners (v2.49.0); keep in step with
// PROTOCOL_VERSION, MIN_PROTOCOL_VERSION and PARTNER_FEATURES in const.py
const CA_PROTOCOL = 1;
const CA_MIN_PROTOCOL = 1;
const CA_FEATURES = ['chat', 'call_media', 'guest_conference', 'guest_chat', 'turn_relay', 'chat_extras', 'chat_edit'];
const CA_FEATURE_NAMES = caTable({
  chat: caK('verschlüsselter Chat'),
  call_media: caK('Medien im Anruf-Chat'),
  guest_conference: caK('Gäste in der Hauskonferenz'),
  guest_chat: caK('Chat und Untertitel für Gäste'),
  turn_relay: caK('TURN-Relay für Fernanrufe'),
  chat_extras: caK('Emoji-Reaktionen und Live-Status im Chat'),
  chat_edit: caK('Nachrichten bearbeiten, für alle löschen und anheften'),
});

/** Only plausible version fields of a partner; anything else becomes null. */
function caCleanPeerVersion(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const version = typeof raw.version === 'string' && /^\d{1,4}\.\d{1,4}\.\d{1,4}([-.+][0-9A-Za-z.-]{1,20})?$/.test(raw.version.trim())
    ? raw.version.trim() : null;
  if (!version) return null;
  const num = (v) => (Number.isInteger(v) && v >= 1 && v <= 9999 ? v : null);
  const features = Array.isArray(raw.features)
    ? raw.features.filter((f) => typeof f === 'string' && /^[a-z0-9_]{1,32}$/.test(f)).slice(0, 32)
    : null;
  return { version, protocol: num(raw.protocol), min_protocol: num(raw.min_protocol), features };
}

/**
 * How a partner's version fits ours: null when nothing needs saying, else
 * { level: info | warn | critical, short, text }. assumeOld: the partner
 * always reports a version since v2.49.0, so silence means an older one.
 */
function caVersionCompat(peer, ownVersion, { assumeOld = false, name = caT('Der Partner') } = {}) {
  if (!peer || !peer.version) {
    if (!assumeOld) return null;
    return { level: 'info', short: caT('älter'), text: caT('{0} nutzt eine ältere ChatAssistant-Version (vor 2.49), die genaue Version ist unbekannt.', name) };
  }
  const protocol = peer.protocol || 1;
  const minProtocol = peer.min_protocol || 1;
  if (minProtocol > CA_PROTOCOL) {
    return { level: 'critical', short: `v${peer.version}`, text: caT('{0} nutzt v{1} und versteht diese Version (v{2}) nicht mehr. Bitte hier ChatAssistant aktualisieren.', name, peer.version, ownVersion) };
  }
  if (protocol < CA_MIN_PROTOCOL) {
    return { level: 'critical', short: `v${peer.version}`, text: caT('{0} nutzt v{1}, das ist zu alt für eine Verbindung mit v{2}. Der Partner muss ChatAssistant aktualisieren.', name, peer.version, ownVersion) };
  }
  if (Array.isArray(peer.features)) {
    const missing = CA_FEATURES.filter((f) => !peer.features.includes(f));
    if (missing.length) {
      return { level: 'warn', short: `v${peer.version}`, text: caT('{0} nutzt v{1}. Dort fehlt noch: {2}. Anrufe gehen trotzdem.', name, peer.version, missing.map((f) => CA_FEATURE_NAMES[f] || f).join(', ')) };
    }
  }
  if (peer.version !== ownVersion) {
    return { level: 'info', short: `v${peer.version}`, text: caT('{0} nutzt v{1}, hier läuft v{2}. Alles funktioniert trotzdem.', name, peer.version, ownVersion) };
  }
  return null;
}

/** Small chip next to a name; empty when the versions fit. */
function caVersionChip(compat) {
  if (!compat) return '';
  const icon = compat.level === 'critical' ? 'mdi:alert-octagon-outline' : (compat.level === 'warn' ? 'mdi:alert-outline' : 'mdi:information-outline');
  return ` <span class="ca-ver-chip ${compat.level}" title="${caEscape(compat.text)}" aria-label="${caEscape(compat.text)}"><ha-icon class="ca-i" icon="${icon}"></ha-icon>${caEscape(compat.short)}</span>`;
}

// ---- Chat extras: reactions, typed/spoken, live status (v2.50.0) ----------
const CA_REACTIONS = ['👍', '❤️', '😂', '😮', '😢', '🙏'];
const CA_EMOJI_PICKER = [
  '😀', '😁', '😂', '🤣', '😊', '😍', '😘', '😎', '🤔', '😅', '😉', '🙃',
  '😮', '😢', '😭', '😡', '🥳', '😴', '🤗', '🙈', '👍', '👎', '👏', '🙏',
  '💪', '👋', '🤝', '✌️', '❤️', '🧡', '💛', '💚', '💙', '💜', '🔥', '⭐',
  '🎉', '🎂', '🎁', '☕', '🍕', '🍺', '🏠', '🚗', '⚽', '🐶', '🐱', '☀️',
  '🌧️', '❄️', '🎄', '✅', '❌', '❓', '💤', '📷',
];
const CA_EMOJI_RE = /^\p{Extended_Pictographic}[\p{Extended_Pictographic}\u200d\ufe0f\u{1F3FB}-\u{1F3FF}]{0,7}$/u;
const CA_CHAT_ACTIVITY_MS = 7000; // a status without refresh disappears after this
const CA_CHAT_ACTIVITY_SEND_MS = 4000; // how often a running status is repeated

function caChatMid() {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  return [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Only the chat extras the card understands, cleaned (they come from the partner). */
function caCleanChatExtra(raw) {
  const out = {};
  if (!raw || typeof raw !== 'object') return out;
  if (typeof raw.mid === 'string' && /^[a-z0-9]{6,32}$/.test(raw.mid)) out.mid = raw.mid;
  if (raw.via === 'typed' || raw.via === 'voice' || raw.via === 'camera') out.via = raw.via;
  if (raw.react && typeof raw.react === 'object'
    && typeof raw.react.mid === 'string' && /^[a-z0-9]{6,32}$/.test(raw.react.mid)
    && (raw.react.emoji === '' || (typeof raw.react.emoji === 'string' && CA_EMOJI_RE.test(raw.react.emoji)))) {
    out.react = { mid: raw.react.mid, emoji: raw.react.emoji };
  }
  if (raw.act === 'typing' || raw.act === 'speaking' || raw.act === 'idle') out.act = raw.act;
  // Context menu (v2.51.0): quoted reply and "forwarded"
  if (raw.reply && typeof raw.reply === 'object') {
    const reply = {
      mid: typeof raw.reply.mid === 'string' && /^[a-z0-9]{6,32}$/.test(raw.reply.mid) ? raw.reply.mid : null,
      name: typeof raw.reply.name === 'string' ? raw.reply.name.slice(0, 60) : '',
      text: typeof raw.reply.text === 'string' ? raw.reply.text.slice(0, CA_REPLY_PREVIEW) : '',
    };
    if (reply.text || reply.name) out.reply = reply;
  }
  if (raw.fwd === true) out.fwd = true;
  // Stage 2 (v2.52.0): edit, delete for everyone, pin
  const okMid = (v) => typeof v === 'string' && /^[a-z0-9]{6,32}$/.test(v);
  if (raw.edit && typeof raw.edit === 'object' && okMid(raw.edit.mid)
    && typeof raw.edit.text === 'string' && raw.edit.text.trim()) {
    out.edit = { mid: raw.edit.mid, text: raw.edit.text.slice(0, CA_EDIT_MAX) };
  }
  if (raw.del && typeof raw.del === 'object' && okMid(raw.del.mid)) out.del = { mid: raw.del.mid };
  if (raw.pin && typeof raw.pin === 'object' && (raw.pin.mid === '' || okMid(raw.pin.mid))) out.pin = { mid: raw.pin.mid };
  return out;
}

const CA_EDIT_MAX = 4000;
const CA_EDIT_WINDOW_MS = 15 * 60 * 1000;
const CA_UNSEND_WINDOW_MS = 24 * 60 * 60 * 1000;

const CA_REPLY_PREVIEW = 140;
const CA_LONG_PRESS_MS = 450;

/** Short text of a message for quotes and the info dialog. */
function caMessagePreview(m) {
  if (!m) return '';
  if (m.deleted) return caT('Nachricht gelöscht');
  if (m.text) return String(m.text).replace(/\s+/g, ' ').slice(0, CA_REPLY_PREVIEW);
  if (m.image) return caT('📷 Foto');
  if (m.media) return m.media.kind === 'video' ? '🎬 Video' : (m.media.kind === 'voice' ? caT('🎤 Sprachnachricht') : '🎵 Audio');
  return '';
}

/** Copy text; falls back to a hidden textarea where the Clipboard API is blocked (http, old WebViews). */
async function caCopyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (_err) { /* fall back below */ }
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (_err) { ok = false; }
  area.remove();
  return ok;
}

function caDownload(href, name) {
  const a = document.createElement('a');
  a.href = href;
  a.download = name;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

/** Live camera picture: preview, switch front/back, take the photo; resolves a JPEG data URL or null. */
function caCaptureCameraPhoto(root) {
  return new Promise((resolve) => {
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) {
      caToast(root, caT('Dieser Browser gibt die Kamera nicht frei.'), 'error');
      resolve(null);
      return;
    }
    const host = root.host && root.host._uiRoot ? (root.host._uiRoot() || root) : root;
    const wrap = document.createElement('div');
    wrap.className = 'ca-cam-overlay';
    wrap.setAttribute('role', 'dialog');
    wrap.setAttribute('aria-label', caT('Live-Kamera'));
    wrap.innerHTML = `
      <style>
        .ca-cam-overlay { position: fixed; inset: 0; z-index: 10050; background: rgba(0,0,0,.92); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; padding: 16px; }
        .ca-cam-overlay video { max-width: 100%; max-height: 70vh; border-radius: 14px; background: #000; }
        .ca-cam-bar { display: flex; gap: 18px; align-items: center; }
        .ca-cam-bar button { min-width: 48px; min-height: 48px; border-radius: 999px; border: none; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; background: rgba(255,255,255,.14); color: #fff; }
        .ca-cam-bar .shoot { width: 72px; height: 72px; background: #fff; color: #111; box-shadow: 0 0 0 4px rgba(255,255,255,.35); }
        .ca-cam-note { color: #ddd; font-size: .85rem; text-align: center; }
      </style>
      <video autoplay playsinline muted></video>
      <div class="ca-cam-note">${caT('Live-Kamera · Bild wird verschlüsselt gesendet')}</div>
      <div class="ca-cam-bar">
        <button type="button" data-cam="cancel" title="${caT('Abbrechen')}" aria-label="${caT('Abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>
        <button type="button" class="shoot" data-cam="shoot" title="${caT('Foto aufnehmen')}" aria-label="${caT('Foto aufnehmen')}"><ha-icon icon="mdi:camera-iris"></ha-icon></button>
        <button type="button" data-cam="flip" title="${caT('Kamera wechseln')}" aria-label="${caT('Kamera wechseln')}"><ha-icon icon="mdi:camera-flip-outline"></ha-icon></button>
      </div>`;
    host.appendChild(wrap);
    const video = wrap.querySelector('video');
    let stream = null;
    let facing = 'user';
    const stop = () => { if (stream) stream.getTracks().forEach((t) => t.stop()); stream = null; };
    const finish = (value) => { stop(); wrap.remove(); resolve(value); };
    const open = async () => {
      stop();
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: facing, width: { ideal: 1280 }, height: { ideal: 960 } }, audio: false });
        video.srcObject = stream;
      } catch (err) {
        caToast(root, caT('Kein Zugriff auf die Kamera.'), 'error');
        finish(null);
      }
    };
    wrap.addEventListener('click', (ev) => {
      const btn = ev.target.closest && ev.target.closest('[data-cam]');
      if (!btn) return;
      const what = btn.dataset.cam;
      if (what === 'cancel') finish(null);
      else if (what === 'flip') { facing = facing === 'user' ? 'environment' : 'user'; open(); }
      else if (what === 'shoot') {
        if (!video.videoWidth) return;
        const scale = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight));
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(video.videoWidth * scale);
        canvas.height = Math.round(video.videoHeight * scale);
        canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
        finish(canvas.toDataURL('image/jpeg', 0.82));
      }
    });
    wrap.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') finish(null); });
    open();
  });
}

/** -1, 0 or 1 for two versions like 2.48.0 and 2.49.0 (pre-releases count lower). */
function caCompareVersions(a, b) {
  const parse = (v) => {
    const [main, pre] = String(v || '').split('-');
    return { nums: main.split('.').map((n) => parseInt(n, 10) || 0), pre: pre || '' };
  };
  const x = parse(a);
  const y = parse(b);
  for (let i = 0; i < 3; i++) {
    if ((x.nums[i] || 0) !== (y.nums[i] || 0)) return (x.nums[i] || 0) < (y.nums[i] || 0) ? -1 : 1;
  }
  if (x.pre === y.pre) return 0;
  if (!x.pre) return 1;
  if (!y.pre) return -1;
  return x.pre < y.pre ? -1 : 1;
}

// HTML escaping for text and attribute values (escapes quotes too)
const CA_ESCAPE_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const CA_AUTOMATION_GROUPS = caTable({
  calls: { label: caK('Anrufe & Stationen'), icon: 'mdi:phone' },
  phone: { label: caK('Festnetz'), icon: 'mdi:phone-classic' },
  doorbell: { label: caK('Türklingel & Tür'), icon: 'mdi:doorbell-video' },
  ai: { label: caK('KI & Protokolle'), icon: 'mdi:text-box-search-outline' },
  other: { label: caK('Weitere ChatAssistant-Regeln'), icon: 'mdi:robot-outline' },
});
const CA_AUTOMATION_STARTERS = caTable([
  { id: 'call_incoming', name: caK('Eingehender ChatAssistant-Anruf'), description: caK('Reagiert auf Einzel- und Rundrufe in deinem Zuhause.'), icon: 'mdi:phone-incoming-outline' },
  { id: 'call_ended', name: caK('ChatAssistant-Anruf beendet'), description: caK('Startet nach dem Ende eines angenommenen oder abgelehnten Anrufs.'), icon: 'mdi:phone-hangup-outline' },
  { id: 'phone_incoming', name: caK('Festnetz klingelt'), description: caK('Reagiert auf eingehende FRITZ!Box- oder SIP-Telefonate.'), icon: 'mdi:phone-classic' },
  { id: 'phone_missed', name: caK('Festnetz-Anruf verpasst'), description: caK('Reagiert nur auf tatsächlich verpasste Festnetz-Anrufe.'), icon: 'mdi:phone-missed-outline' },
  { id: 'phone_connection', name: caK('Festnetz-Verbindung gestört'), description: caK('Reagiert beim Verlust und Wiederherstellen der Telefonleitung.'), icon: 'mdi:phone-alert-outline' },
  { id: 'ai_summary', name: caK('KI-Zusammenfassung bereit'), description: caK('Nutzt eine neue, fertige ChatAssistant-Zusammenfassung.'), icon: 'mdi:text-box-search-outline' },
  { id: 'transcript_saved', name: caK('Gesprächsprotokoll gespeichert'), description: caK('Startet nach dem sicheren Speichern eines Protokolls.'), icon: 'mdi:file-document-check-outline' },
  { id: 'doorbell_ring', name: caK('ChatAssistant-Türklingel klingelt'), description: caK('Reagiert auf jedes konfigurierte Türklingelprofil oder ein Profil.'), icon: 'mdi:doorbell-video' },
  { id: 'door_unlock', name: caK('Telegram-Türöffnung angefordert'), description: caK('Reagiert auf den bereits absendergeprüften /ca_door-Impuls.'), icon: 'mdi:door-open' },
  { id: 'blank', name: caK('Leere ChatAssistant-Automation'), description: caK('Öffnet eine leere native Automation im ChatAssistant-Kontext.'), icon: 'mdi:robot-outline' },
]);
// Room codes are the only secret of a room: ~59 random bits from the
// browser's crypto source, without look-alike characters
function caRoomCode() {
  const abc = 'abcdefghjkmnpqrstuvwxyz23456789';
  const bytes = new Uint8Array(12);
  crypto.getRandomValues(bytes);
  const chars = [...bytes].map((b) => abc[b % abc.length]).join('');
  return `ca-${chars.slice(0, 4)}-${chars.slice(4, 8)}-${chars.slice(8)}`;
}

// QR scanning with the camera where the browser has BarcodeDetector (v2.16.0)
function caCanScanQr() {
  return typeof window.BarcodeDetector === 'function' && !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) && window.isSecureContext;
}

function caScanQr(root) {
  return new Promise((resolve) => {
    caUiStyle(root);
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog" role="dialog" aria-modal="true">
      <h3>${caT('QR-Code scannen')}</h3>
      <p>${caT('Halte die Kamera auf den Einladungs-QR-Code deines Freundes.')}</p>
      <video class="ca-dialog-img" autoplay playsinline muted style="background:#000;aspect-ratio:1;object-fit:cover"></video>
      <div class="ca-dialog-actions"><button type="button" class="ca-btn-text" data-act="cancel">${caT('Abbrechen')}</button></div></div>`;
    root.appendChild(back);
    const video = back.querySelector('video');
    let stream = null;
    let timer = null;
    let done = false;
    const finish = (value) => {
      if (done) return;
      done = true;
      clearInterval(timer);
      if (stream) stream.getTracks().forEach((t) => t.stop());
      back.remove();
      resolve(value);
    };
    back.addEventListener('click', (ev) => {
      if (ev.target === back || ev.target.closest('[data-act="cancel"]')) finish(null);
    });
    back.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') finish(null); });
    const detector = new window.BarcodeDetector({ formats: ['qr_code'] });
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false })
      .then((s) => {
        if (done) { s.getTracks().forEach((t) => t.stop()); return; }
        stream = s;
        video.srcObject = s;
        timer = setInterval(async () => {
          if (video.readyState < 2) return;
          try {
            const codes = await detector.detect(video);
            const hit = codes.find((c) => String(c.rawValue || '').startsWith('CAF1.'));
            if (hit) finish(hit.rawValue);
          } catch (err) { /* next frame */ }
        }, 350);
      })
      .catch(() => {
        caToast(root, caT('Kamera nicht verfügbar. Bitte den Code eintippen oder einfügen.'), 'error', 6000);
        finish(null);
      });
  });
}

// Copy text; without a secure context (plain http) show it for copying by hand
async function caCopy(root, text, what = caT('Text')) {
  try {
    if (!navigator.clipboard || !window.isSecureContext) throw new Error('no clipboard');
    await navigator.clipboard.writeText(text);
    caToast(root, caT('{0} kopiert.', what), 'success', 2500);
  } catch (err) {
    await caDialog(root, {
      title: caT('{0} kopieren', what),
      message: caT('Der Browser erlaubt hier kein automatisches Kopieren. Bitte markieren und kopieren:'),
      pre: text,
      confirmText: caT('Fertig'),
      cancelText: null,
    });
  }
}

// Why a call did not happen, in words instead of signaling codes
// Same as CALL_RING_TIMEOUT in Home Assistant (const.py)
const CA_ROOM_RING_TIMEOUT_MS = 45000;

function caRejectText(reason) {
  const texts = {
    declined: caT('Anruf abgelehnt.'),
    busy: caT('Besetzt – die Station telefoniert gerade.'),
    all_declined: caT('Alle Stationen haben abgelehnt.'),
    no_answer: caT('Niemand hat abgenommen.'),
  };
  if (texts[reason]) return texts[reason];
  if (reason.startsWith('Schnellantwort: ') || reason.startsWith('Quick reply: ')) return reason.replace(': ', ':\n');
  return reason ? caT('Anruf abgelehnt ({0}).', reason.slice(0, 80)) : caT('Anruf abgelehnt.');
}

function caEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => CA_ESCAPE_MAP[c]);
}

// Only allow image sources we create ourselves: inline JPEG/PNG/WebP data,
// blob URLs and (signed) snapshot URLs served by the integration.
const CA_SNAPSHOT_PREFIX = '/api/chatassistant/snapshot/';
function caSafeImageSrc(value) {
  if (typeof value !== 'string') return '';
  if (/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(value)) return value;
  if (/^blob:/.test(value)) return value;
  if (value.startsWith(CA_SNAPSHOT_PREFIX) && /^[A-Za-z0-9_./?=&%-]+$/.test(value)) return value;
  return '';
}

// Photos from the file picker: phone pictures are several MB and may be HEIC
// or GIF, which the other side drops; send a JPEG of at most 1280 px instead
function caImageToJpeg(file, maxSide = 1280) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const scale = Math.min(1, maxSide / Math.max(img.naturalWidth || 1, img.naturalHeight || 1));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
      const ctx = canvas.getContext('2d');
      if (!ctx) { reject(new Error('no canvas')); return; }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const data = canvas.toDataURL('image/jpeg', 0.82);
      if (data.startsWith('data:image/jpeg;')) resolve(data); else reject(new Error('no jpeg'));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('unreadable')); };
    img.src = url;
  });
}

// Safe storage utilities
// ---- Shared UI: design tokens, toasts and dialogs (v2.10.0) ----------------
// Replaces alert/confirm/prompt: those block the whole page, look different
// on every device and are suppressed in some kiosk browsers / the Companion app.
const CA_TOKENS_CSS = `
  --ca-r-sm: 8px;
  accent-color: var(--primary-color, #3b82f6);
  --ca-r-md: 12px;
  --ca-r-lg: 18px;
  --ca-r-full: 999px;
  --ca-fs-xs: 0.75rem;
  --ca-fs-sm: 0.85rem;
  --ca-fs-md: 1rem;
  --ca-fs-lg: 1.2rem;
  --ca-green: var(--success-color, #10b981);
  --ca-red: var(--error-color, #ef4444);
  --ca-amber: var(--warning-color, #f59e0b);
  --ca-on-accent: var(--text-primary-color, #ffffff);
  --ca-surface-1: rgba(127, 127, 127, 0.08);
  --ca-surface-2: rgba(127, 127, 127, 0.14);
  --ca-surface-3: rgba(127, 127, 127, 0.22);
  --ca-border: rgba(127, 127, 127, 0.24);
  --ca-focus: 0 0 0 2px var(--ca-bg, #000), 0 0 0 4px var(--ca-primary, #3b82f6);
  /* Accent and status colours as text or filled buttons, readable on light
     and dark themes (WCAG AA, D10) */
  --ca-primary-text: color-mix(in srgb, var(--primary-color, #3b82f6) 60%, var(--primary-text-color, #888));
  --ca-primary-fill: color-mix(in srgb, var(--primary-color, #3b82f6) 70%, #000);
`;
// Surfaces follow the theme's text colour, so they work on light and dark themes
const CA_TOKENS_MIX_CSS = `
  @supports (color: color-mix(in srgb, red 50%, blue)) {
    :host {
      --ca-surface-1: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 6%, transparent);
      --ca-surface-2: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 11%, transparent);
      --ca-surface-3: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 18%, transparent);
      --ca-border: color-mix(in srgb, var(--ca-text, var(--primary-text-color, #888)) 16%, transparent);
    }
  }
`;
// Landline: dial pad and the call overlay (v2.32.0)
const CA_PHONE_CSS = `
  .ph-dial { display: flex; flex-direction: column; align-items: center; gap: 12px; margin: 12px 0 16px; }
  .ph-input-row { display: flex; gap: 6px; width: min(320px, 100%); align-items: center; }
  .ph-line-row { position: relative; box-sizing: border-box; width: min(320px, 100%);
    border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); background: var(--ca-surface-1); }
  .ph-line-row:focus-within { border-color: var(--primary-color); box-shadow: var(--ca-focus); }
  .ph-line-summary { display: flex; align-items: center; gap: 10px; min-height: 46px; padding: 0 12px; cursor: pointer; list-style: none; }
  .ph-line-summary::-webkit-details-marker { display: none; }
  .ph-line-summary:focus-visible { outline: none; }
  .ph-line-lbl { display: inline-flex; align-items: center; gap: 6px; color: var(--secondary-text-color); font-size: 0.82rem; font-weight: 600; white-space: nowrap; }
  .ph-line-lbl ha-icon { color: var(--ca-primary-text, var(--primary-color)); }
  .ph-line-current { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--primary-text-color); font-size: 0.9rem; }
  .ph-line-chevron { color: var(--secondary-text-color); transition: transform 0.15s ease; }
  .ph-line-row[open] .ph-line-chevron { transform: rotate(180deg); }
  .ph-line-menu { position: absolute; z-index: 10; top: calc(100% + 6px); left: 0; right: 0; box-sizing: border-box;
    padding: 6px; border: 1px solid var(--ca-border); border-radius: var(--ca-r-md);
    background: var(--card-background-color, var(--ha-card-background, #1c1c1c)); box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25); }
  .ph-line-option { width: 100%; min-height: 48px; padding: 6px 10px; justify-content: flex-start; gap: 10px;
    border-radius: var(--ca-r-sm); background: transparent; color: var(--primary-text-color); text-align: left; }
  .ph-line-option:hover, .ph-line-option:focus-visible { background: var(--ca-surface-2); }
  .ph-line-option[aria-checked="true"] { background: var(--ca-surface-2); color: var(--ca-primary-text, var(--ca-primary)); }
  .ph-line-option-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; overflow: hidden; }
  .ph-line-option-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ph-line-option-status { color: var(--secondary-text-color); font-size: 0.72rem; font-weight: 500; }
  .ph-line-option-check { visibility: hidden; }
  .ph-line-option[aria-checked="true"] .ph-line-option-check { visibility: visible; }
  .ph-input { box-sizing: border-box; flex: 1; min-width: 0; min-height: 48px; font-size: 1.25rem; text-align: center; letter-spacing: 0.03em; padding: 8px 10px;
    border-radius: var(--ca-r-md); border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--primary-text-color); }
  .ph-input::placeholder { color: var(--secondary-text-color); opacity: 0.8; font-size: 1rem; letter-spacing: 0; }
  .ph-input:focus-visible { outline: none; border-color: var(--primary-color); box-shadow: var(--ca-focus); }
  .ph-keys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; width: min(280px, 100%); }
  .ph-keys.small { width: min(220px, 100%); gap: 6px; margin: 4px auto 0; }
  .ph-key { min-height: 52px; border-radius: var(--ca-r-full); border: 1px solid var(--ca-border); background: var(--ca-surface-1);
    color: var(--primary-text-color); font-size: 1.35rem; font-weight: 500; cursor: pointer; display: flex; flex-direction: column;
    align-items: center; justify-content: center; line-height: 1.1; }
  .ph-keys.small .ph-key { min-height: 44px; font-size: 1.1rem; }
  .ph-key small { font-size: 0.6rem; letter-spacing: 0.12em; color: var(--secondary-text-color); min-height: 0.7rem; }
  .ph-key:hover { background: var(--ca-surface-2); }
  .ph-key:active { background: var(--ca-surface-3); }
  .ph-dial-actions { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; justify-content: center; }
  .ph-suggest { width: min(320px, 100%); display: flex; flex-direction: column; gap: 4px; }
  .ph-suggest:empty { display: none; }
  .ph-sug { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 6px 4px 12px; border-radius: var(--ca-r-md);
    border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--primary-text-color); cursor: pointer; text-align: left; font: inherit; }
  .ph-sug:hover { background: var(--ca-surface-2); }
  .ph-sug-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .ph-sug-name { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ph-sug-num { font-size: 0.8rem; color: var(--secondary-text-color); }
  .ph-input-name { min-height: 1.2em; font-size: 0.9rem; color: var(--secondary-text-color); }
  .ph-call-btn { display: inline-flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 26px; border: none;
    border-radius: var(--ca-r-full); background: var(--ca-green); color: var(--ca-on-accent); font-size: 1rem; font-weight: 600; cursor: pointer; }
  .ph-call-btn:disabled, .ph-dial .chip-btn:disabled { opacity: 0.45; cursor: default; }
  #caPhoneLayer { display: none; }
  #caPhoneLayer.open { display: flex; position: fixed; inset: 0; z-index: 1000; align-items: center; justify-content: center;
    background: rgba(0, 0, 0, 0.55); padding: 16px; }
  #caPhoneLayer audio { display: none; }
  .ph-card { width: min(340px, 100%); background: var(--card-background-color, var(--ha-card-background, #1c1c1c));
    color: var(--primary-text-color); border-radius: var(--ca-r-lg); padding: 24px 18px 20px; text-align: center;
    box-shadow: 0 12px 40px rgba(0, 0, 0, 0.4); }
  .ph-icon { width: 64px; height: 64px; margin: 0 auto 10px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    background: var(--ca-surface-2); color: var(--ca-primary-text, var(--primary-color)); --mdc-icon-size: 32px; }
  .ph-icon.ring { animation: ca-ph-ring 1.2s ease-in-out infinite; color: var(--ca-green); }
  @keyframes ca-ph-ring { 0%, 100% { transform: rotate(0); } 10%, 30% { transform: rotate(-14deg); } 20%, 40% { transform: rotate(14deg); } 50% { transform: rotate(0); } }
  @media (prefers-reduced-motion: reduce) { .ph-icon.ring { animation: none; } }
  .ph-name { font-size: 1.3rem; font-weight: 600; word-break: break-word; }
  .ph-sub { color: var(--secondary-text-color); font-size: 0.9rem; margin-top: 2px; }
  .ph-state { color: var(--secondary-text-color); margin: 8px 0 14px; font-variant-numeric: tabular-nums; min-height: 1.2em; }
  .ph-actions { display: flex; gap: 14px; justify-content: center; flex-wrap: wrap; margin-top: 12px; }
  .ph-btn { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 64px; min-height: 64px; padding: 10px 8px;
    border-radius: var(--ca-r-md); border: 1px solid var(--ca-border); background: var(--ca-surface-1); color: var(--primary-text-color);
    cursor: pointer; font-size: 0.75rem; }
  .ph-btn.on { background: var(--ca-surface-3); }
  .ph-btn.accept { background: var(--ca-green); border-color: transparent; color: var(--ca-on-accent); }
  .ph-btn.hangup { background: var(--ca-red); border-color: transparent; color: var(--ca-on-accent); }
  .ph-hold-badge { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: var(--ca-r-full);
    background: var(--ca-amber, #f59e0b); color: #111; font-size: 0.78rem; font-weight: 700; margin-bottom: 6px; }
  .ph-transfer-box { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; text-align: left;
    max-height: 180px; overflow-y: auto; padding: 8px; border-radius: var(--ca-r-md);
    background: var(--ca-surface-1); border: 1px solid var(--ca-border); }
  .ph-transfer-title { font-size: 0.8rem; font-weight: 600; color: var(--secondary-text-color); padding: 0 4px; }
  .ph-transfer-item { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 6px 10px;
    border-radius: var(--ca-r-sm); border: 1px solid var(--ca-border); background: var(--ca-surface-2);
    color: var(--primary-text-color); cursor: pointer; font: inherit; width: 100%; text-align: left; }
  .ph-transfer-item:hover { border-color: var(--primary-color); }
  .ph-transfer-empty { font-size: 0.82rem; color: var(--secondary-text-color); padding: 6px 4px; }
  .ph-key:focus-visible, .ph-btn:focus-visible, .ph-call-btn:focus-visible { outline: none; box-shadow: var(--ca-focus); }
`;
const CA_UI_CSS = `
  .ca-toasts { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%);
    display: flex; flex-direction: column; gap: 8px; z-index: 1000; pointer-events: none;
    width: min(92vw, 420px); }
  .ca-toast { pointer-events: auto; display: flex; align-items: center; gap: 10px;
    padding: 12px 14px; border-radius: var(--ca-r-md); font-size: var(--ca-fs-sm);
    background: var(--ca-toast-bg, #323232); color: #fff; box-shadow: 0 6px 24px rgba(0,0,0,.35);
    animation: ca-toast-in .18s ease-out; line-height: 1.35; white-space: pre-line; }
  .ca-toast.error { --ca-toast-bg: #b3261e; }
  .ca-toast.success { --ca-toast-bg: #1b7a4b; }
  ha-icon.ca-i { --mdc-icon-size: 1.15em; vertical-align: -0.18em; }
  .ca-toast ha-icon { --mdc-icon-size: 20px; flex: none; }
  .ca-toast span { flex: 1; }
  .ca-toast button { background: none; color: inherit; padding: 4px; min-width: 32px; min-height: 32px;
    border-radius: var(--ca-r-full); justify-content: center; opacity: .8; }
  @keyframes ca-toast-in { from { opacity: 0; transform: translateY(8px); } }
  .ca-dialog-backdrop { position: fixed; inset: 0; z-index: 1001; display: flex; align-items: center;
    justify-content: center; background: rgba(0,0,0,.5); padding: 16px; }
  .ca-dialog { width: min(100%, 380px); background: var(--ca-bg, var(--card-background-color, #1c1c1c));
    color: var(--ca-text, var(--primary-text-color, #fff)); border-radius: var(--ca-r-lg);
    padding: 20px; box-shadow: 0 12px 40px rgba(0,0,0,.45); display: flex; flex-direction: column; gap: 14px; }
  .ca-dialog h3 { margin: 0; font-size: var(--ca-fs-md); font-weight: 700; }
  .ca-dialog p { margin: 0; font-size: var(--ca-fs-sm); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-dialog input, .ca-dialog select { width: 100%; box-sizing: border-box; padding: 10px 12px;
    border-radius: var(--ca-r-sm); border: 1px solid var(--ca-border); background: var(--ca-surface-1);
    color: inherit; font-size: var(--ca-fs-md); font-family: inherit; }
  .ca-dialog input:focus, .ca-dialog select:focus { outline: none; box-shadow: var(--ca-focus); }
  .ca-dialog:has(.ca-dialog-pre) { width: min(100%, 560px); }
  .ca-dialog:has(.ca-dialog-img) { width: min(100%, 720px); }
  .ca-dialog-img { display: block; max-width: 100%; max-height: 70vh; margin: 0 auto; border-radius: 8px; object-fit: contain; }
  .ca-dialog-pre { margin: 0; max-height: 50vh; overflow: auto; white-space: pre-wrap; word-break: break-word;
    font-size: var(--ca-fs-sm); line-height: 1.45; font-family: inherit; padding: 12px; border-radius: var(--ca-r-sm);
    background: var(--ca-surface-1); border: 1px solid var(--ca-border); }
  .ca-dialog .ca-dialog-actions { display: flex; justify-content: flex-end; gap: 8px; }
  .ca-dialog .ca-dialog-actions button { min-height: 40px; padding: 0 16px; border-radius: var(--ca-r-full);
    font-weight: 600; font-size: var(--ca-fs-sm); }
  .ca-dialog .ca-btn-text { background: none; color: var(--ca-primary-text, var(--ca-primary)); }
  .ca-dialog .ca-btn-filled { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); }
  .ca-dialog .ca-btn-filled.danger { background: var(--ca-red); }
  .ca-dialog.ca-tx-dialog { width: min(100%, 640px); max-height: 92vh; overflow: auto; }
  .ca-tx-dialog .ca-tx-text { max-height: 38vh; }
  .ca-tx-tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ca-dialog .ca-tx-tools select { flex: 1 1 150px; width: auto; min-height: 40px; }
  .ca-tx-tools button, .ca-dialog .ca-dialog-actions button[hidden] { min-height: 40px; padding: 0 14px;
    border-radius: var(--ca-r-full); font-weight: 600; font-size: var(--ca-fs-sm);
    display: inline-flex; align-items: center; gap: 6px; }
  .ca-dialog [hidden] { display: none !important; }
  .ca-dialog .ca-dialog-actions { flex-wrap: wrap; align-items: center; }
  .ca-dialog .ca-tx-foot { justify-content: space-between; border-top: 1px solid var(--ca-border); padding-top: 12px; }
  .ca-tx-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .ca-dialog .ca-tx-x { background: none; color: var(--ca-subtext, var(--secondary-text-color)); width: 40px; min-height: 40px; padding: 0; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; }
  .ca-tx-dl-group { display: inline-flex; gap: 8px; margin-left: auto; align-items: center; }
  .ca-dialog .ca-tx-dl-group select.ca-tx-format { width: auto; min-height: 40px; padding: 0 10px; }
  .ca-tx-label { font-size: 0.7rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--ca-subtext, var(--secondary-text-color)); margin-bottom: -4px; }
  .ca-tx-tools button:disabled { opacity: 0.6; cursor: wait; }
  .ca-tx-result { display: flex; flex-direction: column; gap: 6px; }
  .ca-tx-result .ca-dialog-pre { max-height: 32vh; }
  .ca-txt-people { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ca-txt-person { display: flex; align-items: center; gap: 4px; flex: 1 1 140px; min-width: 0;
    border: 1px solid var(--ca-border); border-radius: var(--ca-r-full); padding: 2px 10px 2px 2px; }
  .ca-txt-person.active { border-color: var(--who); box-shadow: 0 0 0 1px var(--who) inset; }
  .ca-dialog .ca-txt-person input { border: 0; background: none; padding: 6px 4px; min-width: 0; flex: 1; box-shadow: none; }
  .ca-txt-person button, .ca-txt-add { width: 40px; height: 40px; flex: none; border: 0; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
    background: var(--ca-surface-2, rgba(127,127,127,.15)); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-txt-person.active button { background: var(--who); color: var(--ca-on-accent, #fff); }
  .ca-txt-lines { min-height: 120px; max-height: 38vh; overflow: auto; display: flex; flex-direction: column; gap: 6px;
    padding: 10px; border: 1px solid var(--ca-border); border-radius: 12px; font-size: var(--ca-fs-sm); }
  .ca-txt-line { position: relative; padding: 6px 34px 6px 10px; border-left: 3px solid var(--who); border-radius: 6px;
    background: var(--ca-surface-2, rgba(127,127,127,.08)); word-break: break-word; }
  .ca-txt-line b { color: var(--who); }
  .ca-txt-line.live { opacity: .7; font-style: italic; }
  .ca-txt-line button { position: absolute; top: 2px; right: 2px; width: 30px; height: 30px; border: 0; background: none;
    color: var(--ca-subtext, var(--secondary-text-color)); cursor: pointer; --mdc-icon-size: 16px; }
  .ca-txt-empty { color: var(--ca-subtext, var(--secondary-text-color)); text-align: center; margin: auto; }
  .ca-txt-status { font-size: var(--ca-fs-xs, .8rem); color: var(--ca-subtext, var(--secondary-text-color)); min-height: 1em; }
  .ca-dialog .ca-tx-tools .ca-txt-input { flex: 1 1 180px; width: auto; min-height: 40px; }
  .ca-dialog .ca-tx-tools .ca-btn-filled { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); border: 0; cursor: pointer; }
  .ca-dialog .ca-tx-tools .ca-btn-filled.danger { background: var(--ca-red); }
  .ca-bs-body { display: flex; flex-direction: column; gap: 12px; max-height: 62vh; overflow: auto; }
  .ca-bs-wait { display: flex; align-items: center; gap: 8px; }
  .ca-bs-note { margin: 0; font-size: var(--ca-fs-sm); color: var(--ca-subtext, var(--secondary-text-color)); }
  .ca-bs-group { display: flex; flex-direction: column; gap: 6px; }
  .ca-bs-head { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: var(--ca-fs-sm); cursor: pointer; }
  .ca-bs-head small { color: var(--ca-subtext, var(--secondary-text-color)); font-weight: 400; }
  .ca-bs-item { display: flex; gap: 8px; align-items: flex-start; padding: 8px; border: 1px solid var(--ca-border); border-radius: 10px; }
  .ca-bs-item.dup { opacity: .65; }
  .ca-dialog.ca-bs input[type="checkbox"] { width: 22px; height: 22px; min-height: 0; margin: 9px 2px 0; flex: none; padding: 0; accent-color: var(--ca-primary-text, var(--ca-primary)); }
  .ca-dialog.ca-bs .ca-bs-head input[type="checkbox"] { margin-top: 0; }
  .ca-bs-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .ca-dialog .ca-bs-text { padding: 6px 8px; }
  .ca-bs-row { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; }
  .ca-dialog .ca-bs-row select { width: auto; max-width: 100%; padding: 4px 8px; min-height: 34px; }
  .ca-bs-row small, .ca-bs-quote { color: var(--ca-subtext, var(--secondary-text-color)); font-size: .75rem; }
  .ca-bs-quote { font-style: italic; }
  .ca-bs-item.unsure select { outline: 2px solid var(--ca-orange, #f59e0b); outline-offset: 1px; }
  .ca-bs-row .ca-bs-unsure { color: var(--ca-orange, #f59e0b); }
`;

function caUiStyle(root) {
  if (!root.querySelector('style[data-ca-ui]')) {
    const style = document.createElement('style');
    style.dataset.caUi = '1';
    style.textContent = `:host { ${CA_TOKENS_CSS} } ${CA_TOKENS_MIX_CSS} ${CA_UI_CSS} ${CA_PHONE_CSS}`;
    root.appendChild(style);
  }
}

const CA_TOAST_ICONS = { info: 'mdi:information-outline', error: 'mdi:alert-circle-outline', success: 'mdi:check-circle-outline' };

/** Short, non-blocking notice at the bottom of the card. */
// ---- call chat media (v2.12.0) ----------------------------------------
const CA_CALL_MEDIA_TYPES = ['video/mp4', 'video/webm', 'video/quicktime', 'audio/ogg', 'audio/webm', 'audio/mp4', 'audio/x-m4a', 'audio/aac', 'audio/mpeg', 'audio/wav', 'audio/x-wav'];
// Room: the public relay takes about 3 MB per minute; paired HA: 16 MB per request
const CA_CALL_MEDIA_MAX = { local: 20 * 1024 * 1024, remote: 8 * 1024 * 1024, room: 1.5 * 1024 * 1024 };
const CA_CALL_VOICE_MAX_S = 180;

function caBlobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

function caBase64ToBlob(data, mime) {
  const bin = atob(data);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}

function caBytesToBase64(bytes) {
  let binary = '';
  const chunk = 0x8000;
  for (let offset = 0; offset < bytes.length; offset += chunk) {
    binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + chunk, bytes.length)));
  }
  return btoa(binary);
}

class CaChatE2ee {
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

/** Media a room partner sent: only playable types, sane size, base64 data. */
function caCleanRoomMedia(media) {
  if (!media || typeof media !== 'object') return null;
  const mime = String(media.mime || '').toLowerCase();
  if (!CA_CALL_MEDIA_TYPES.includes(mime) || !['video', 'voice', 'audio'].includes(media.kind)) return null;
  if (typeof media.data !== 'string' || media.data.length > CA_CALL_MEDIA_MAX.room * 1.4 || !/^[A-Za-z0-9+/=]+$/.test(media.data)) return null;
  const duration = Number(media.duration);
  return {
    kind: media.kind,
    mime,
    name: String(media.name || '').slice(0, 100),
    size: Math.round(media.data.length * 0.75),
    duration: duration > 0 && duration < 36000 ? duration : null,
    data: media.data,
  };
}

function caToast(root, message, kind = 'info', timeout = 4500) {
  if (root && root.host && typeof root.host._uiRoot === 'function') {
    root = root.host._uiRoot() || root;
  }
  if (!root) return;
  caUiStyle(root);
  let box = root.querySelector('.ca-toasts');
  if (!box) {
    box = document.createElement('div');
    box.className = 'ca-toasts';
    box.setAttribute('role', 'status');
    box.setAttribute('aria-live', 'polite');
    root.appendChild(box);
  }
  const toast = document.createElement('div');
  toast.className = `ca-toast ${kind}`;
  toast.innerHTML = `<ha-icon icon="${CA_TOAST_ICONS[kind] || CA_TOAST_ICONS.info}"></ha-icon>
    <span></span><button type="button" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
  toast.querySelector('span').textContent = message;
  const close = () => toast.remove();
  toast.querySelector('button').addEventListener('click', close);
  box.appendChild(toast);
  while (box.children.length > 3) box.firstElementChild.remove();
  if (timeout) setTimeout(close, timeout);
  return toast;
}

/**
 * Modal dialog. Resolves with true/false (confirm), the entered text or the
 * chosen value (prompt with input/options), or null when cancelled.
 */
function caDialog(root, { title = '', message = '', confirmText = 'OK', cancelText = caT('Abbrechen'),
  danger = false, input = null, options = null, pre = null, image = null } = {}) {
  return new Promise((resolve) => {
    if (root && root.host && typeof root.host._uiRoot === 'function') {
      root = root.host._uiRoot() || root;
    }
    if (!root) { resolve(null); return; }
    caUiStyle(root);
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog" role="dialog" aria-modal="true" aria-label="${caEscape(title || caT('Dialog'))}" tabindex="-1">
      ${title ? `<h3>${caEscape(title)}</h3>` : ''}
      ${message ? `<p>${caEscape(message)}</p>` : ''}
      ${pre !== null ? `<pre class="ca-dialog-pre" tabindex="0">${caEscape(pre)}</pre>` : ''}
      ${image ? `<img class="ca-dialog-img" src="${caEscape(image)}" alt="${caEscape(title || caT('Bild'))}" />` : ''}
      ${options ? `<select>${options.map((o) => `<option value="${caEscape(o.value)}">${caEscape(o.label)}</option>`).join('')}</select>` : ''}
      ${input ? `<input type="${caEscape(input.type || 'text')}" placeholder="${caEscape(input.placeholder || '')}" value="${caEscape(input.value || '')}" />` : ''}
      <div class="ca-dialog-actions">
        ${cancelText ? `<button type="button" class="ca-btn-text" data-act="cancel">${caEscape(cancelText)}</button>` : ''}
        <button type="button" class="ca-btn-filled ${danger ? 'danger' : ''}" data-act="ok">${caEscape(confirmText)}</button>
      </div></div>`;
    const field = back.querySelector('input') || back.querySelector('select');
    const finish = (ok) => {
      back.remove();
      if (!ok) resolve(input || options ? null : false);
      else if (field) resolve(field.value.trim());
      else resolve(true);
    };
    back.addEventListener('click', (ev) => {
      if (ev.target === back) finish(false);
      const act = ev.target.closest('[data-act]');
      if (act) finish(act.dataset.act === 'ok');
    });
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') finish(false);
      if (ev.key === 'Enter' && !ev.isComposing && ev.target.tagName !== 'BUTTON') finish(true);
    });
    root.appendChild(back);
    (input ? field : options ? back.querySelector('.ca-dialog') : back.querySelector('[data-act="ok"]')).focus();
  });
}

// A readable default name per device instead of "Wandstation" on every
// one of them (v2.11.47)
function caDeviceName() {
  const ua = (typeof navigator !== 'undefined' && navigator.userAgent) || '';
  const touchMac = /Macintosh/.test(ua) && typeof navigator !== 'undefined' && navigator.maxTouchPoints > 1;
  if (/iPhone/.test(ua)) return 'iPhone';
  if (/iPad/.test(ua) || touchMac) return 'iPad';
  if (/AmazonWebAppPlatform|Silk|KF[A-Z]{2,4}\b/.test(ua)) return /Echo|AEO/.test(ua) ? caT('Echo Show') : caT('Fire Tablet');
  if (/Android/.test(ua)) return /Mobile/.test(ua) ? caT('Android-Handy') : caT('Android-Tablet');
  if (/Windows/.test(ua)) return caT('Windows-PC');
  if (/Macintosh|Mac OS X/.test(ua)) return 'Mac';
  if (/CrOS/.test(ua)) return caT('Chromebook');
  if (/Linux/.test(ua)) return caT('Linux-PC');
  return caT('Station');
}

function caIsPreviewCard(el) {
  if (!el) return false;
  if (el._config && el._config.preview) return true;
  try {
    return Boolean(el.closest && el.closest('hui-card-preview'));
  } catch (_err) {
    return false;
  }
}

// Quiet mode and do not disturb with a duration (v2.31.0)
const CA_QUIET_CHOICES = caTable([
  { value: '1h', label: caK('1 Stunde') },
  { value: '8h', label: caK('8 Stunden') },
  { value: 'morning', label: caK('Bis 7 Uhr') },
  { value: 'always', label: caK('Bis zum Ausschalten') },
]);

// End of a chosen duration in ms, null for "until switched off"
function caQuietUntil(choice, now = new Date()) {
  if (choice === '1h') return now.getTime() + 3600000;
  if (choice === '8h') return now.getTime() + 8 * 3600000;
  if (choice === 'morning') {
    const end = new Date(now);
    end.setHours(7, 0, 0, 0);
    if (end <= now) end.setDate(end.getDate() + 1);
    return end.getTime();
  }
  return null;
}

// "bis 14:30 Uhr", "bis morgen 07:00 Uhr", "bis zum Ausschalten"
function caUntilLabel(ms, now = new Date()) {
  if (!ms) return caT('bis zum Ausschalten');
  const end = new Date(ms);
  const time = caFmt({ hour: '2-digit', minute: '2-digit' }).format(end);
  const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diff = Math.round((day(end) - day(now)) / 86400000);
  if (diff === 0) return caT('bis {0} Uhr', time);
  if (diff === 1) return caT('bis morgen {0} Uhr', time);
  return caT('bis {0} {1} Uhr', caFmt({ weekday: 'short', day: '2-digit', month: '2-digit' }).format(end), time);
}

function safeGetStorage(key, fallback) {
  try {
    return (typeof window !== 'undefined' && window.localStorage && window.localStorage.getItem(key)) || fallback;
  } catch (e) {
    return fallback;
  }
}

function safeSetStorage(key, val) {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(key, val);
    }
  } catch (e) {}
}

function caExistingStationId() {
  return safeGetStorage('chatassistant_station_id', '');
}

function caGlobalDoorbellEnabled(stationId = caExistingStationId()) {
  return Boolean(stationId && safeGetStorage(`${CA_GLOBAL_DOORBELL_KEY}${stationId}`, '') === '1');
}

// G3: how an incoming call rings on a page without a ChatAssistant card,
// per device: small card top right (default) or full screen
const CA_RING_STYLE_KEY = 'chatassistant_ring_style';

function caRingStyle() {
  return safeGetStorage(CA_RING_STYLE_KEY, 'card') === 'full' ? 'full' : 'card';
}

// Caller's HA profile picture as avatar in the ring card, per device (G3)
const CA_RING_PHOTO_KEY = 'chatassistant_ring_photo';

function caRingPhotoEnabled() {
  return safeGetStorage(CA_RING_PHOTO_KEY, '1') !== '0';
}

function caSetRingStyle(style) {
  safeSetStorage(CA_RING_STYLE_KEY, style === 'full' ? 'full' : 'card');
}

function caSetGlobalDoorbellEnabled(enabled, stationId = caExistingStationId()) {
  if (!stationId) return false;
  safeSetStorage(`${CA_GLOBAL_DOORBELL_KEY}${stationId}`, enabled ? '1' : '');
  return true;
}

// Built-in ringtones, synthesised (v2.34.0)
function caNote(ctx, out, freq, start, dur, { type = 'sine', vol = 0.18, attack = 0.01 } = {}) {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(vol, start + attack);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);
  osc.connect(gain);
  gain.connect(out);
  osc.start(start);
  osc.stop(start + dur + 0.05);
}

const CA_RING_PATTERNS = caTable({
  classic: {
    name: caK('Klassisch'), every: 2200,
    play(ctx, out, t) {
      caNote(ctx, out, 440, t, 0.9);
      caNote(ctx, out, 480, t + 0.18, 0.72);
    },
  },
  bell: {
    name: caK('Telefonklingel'), every: 3000,
    play(ctx, out, t) {
      // Hammer between two bells: 25 strikes a second
      for (let i = 0; i < 25; i++) {
        caNote(ctx, out, i % 2 ? 1180 : 940, t + i * 0.04, 0.05, { type: 'triangle', vol: 0.12, attack: 0.003 });
      }
    },
  },
  dingdong: {
    name: caK('Ding-Dong'), every: 2600,
    play(ctx, out, t) {
      caNote(ctx, out, 659, t, 1.1, { type: 'triangle', vol: 0.22 });
      caNote(ctx, out, 523, t + 0.55, 1.4, { type: 'triangle', vol: 0.22 });
    },
  },
  marimba: {
    name: caK('Marimba'), every: 2000,
    play(ctx, out, t) {
      [523, 659, 784, 1047, 784, 1047].forEach((f, i) => caNote(ctx, out, f, t + i * 0.12, 0.35, { vol: 0.2, attack: 0.004 }));
    },
  },
  digital: {
    name: caK('Digital'), every: 1600,
    play(ctx, out, t) {
      for (let i = 0; i < 3; i++) caNote(ctx, out, 1400, t + i * 0.16, 0.09, { type: 'square', vol: 0.06, attack: 0.003 });
    },
  },
  harp: {
    name: caK('Harfe'), every: 3200,
    play(ctx, out, t) {
      [262, 330, 392, 523, 659, 784, 1047].forEach((f, i) => caNote(ctx, out, f, t + i * 0.09, 1.6, { vol: 0.13, attack: 0.005 }));
    },
  },
  soft: {
    name: caK('Sanft'), every: 3400,
    play(ctx, out, t) {
      caNote(ctx, out, 392, t, 1.4, { vol: 0.14, attack: 0.25 });
      caNote(ctx, out, 523, t + 0.6, 1.6, { vol: 0.14, attack: 0.25 });
    },
  },
  retro: {
    name: caK('Retro'), every: 2400,
    play(ctx, out, t) {
      [659, 784, 1319, 1047, 1175, 1568].forEach((f, i) => caNote(ctx, out, f, t + i * 0.1, 0.09, { type: 'square', vol: 0.05, attack: 0.003 }));
    },
  },
});

const CA_RING_KEYS = { call: 'ca_ringtone_call', phone: 'ca_ringtone_phone' };

function caRingtonePref(kind) {
  return safeGetStorage(CA_RING_KEYS[kind], '') || 'classic';
}

// ==========================================
// 1. AudioSynthesizer Module
// ==========================================
class AudioSynthesizer {
  constructor() {
    this._audioCtx = null;
    this._ringInterval = null;
    this._ringNodes = [];
    this._ringToken = 0;
    this._toneCache = new Map();
    this.loadTone = null;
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

  // Ringtone: a built-in id or 'custom:<id>' (uploaded in Home Assistant, v2.34.0)
  playRingChime(tone = 'classic', once = false) {
    this.stop();
    const ctx = this._getAudioContext();
    const token = ++this._ringToken;
    if (String(tone).startsWith('custom:')) {
      this._playCustom(ctx, tone.slice(7), token, once).catch((err) => {
        console.warn('[ChatAssistant] Eigener Klingelton nicht abspielbar:', err);
        if (token === this._ringToken) this.playRingChime('classic', once);
      });
      return;
    }
    const def = CA_RING_PATTERNS[tone] || CA_RING_PATTERNS.classic;
    const ring = () => {
      try {
        const out = ctx.createGain();
        out.gain.value = 1;
        out.connect(ctx.destination);
        this._ringNodes.push(out);
        def.play(ctx, out, ctx.currentTime + 0.02);
      } catch (err) {
        console.warn('[ChatAssistant] Audio error:', err);
      }
    };
    ring();
    if (!once) this._ringInterval = setInterval(ring, def.every);
  }

  async _playCustom(ctx, id, token, once) {
    let buffer = this._toneCache.get(id);
    if (!buffer) {
      if (!this.loadTone) throw new Error(caT('kein Zugriff'));
      const resp = await this.loadTone(id);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const bytes = await resp.arrayBuffer();
      buffer = await new Promise((resolve, reject) => {
        const p = ctx.decodeAudioData(bytes, resolve, reject);
        if (p && p.then) p.then(resolve, reject);
      });
      this._toneCache.set(id, buffer);
    }
    if (token !== this._ringToken) return;
    const src = ctx.createBufferSource();
    const gain = ctx.createGain();
    gain.gain.value = 0.8;
    src.buffer = buffer;
    src.loop = !once;
    src.connect(gain);
    gain.connect(ctx.destination);
    src.start();
    if (once) src.stop(ctx.currentTime + Math.min(buffer.duration, 6));
    this._ringNodes.push(src, gain);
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
    this._ringToken++;
    if (this._ringInterval) {
      clearInterval(this._ringInterval);
      this._ringInterval = null;
    }
    for (const node of this._ringNodes.splice(0)) {
      try {
        if (node.stop) node.stop();
        node.disconnect();
      } catch (e) {}
    }
  }
}

// ==========================================
// 2. SignalingClient Module
// ==========================================
class SignalingClient {
  constructor(hass, stationId, stationName, onEvent, dnd = false, hasActiveSession = null, publicKey = null) {
    this._hass = hass;
    this._stationId = stationId;
    this._stationName = stationName;
    this._onEvent = onEvent;
    this._dnd = dnd;
    this._hasActiveSession = hasActiveSession;
    this._publicKey = publicKey;
    this._subscribed = false;
  }

  async init() {
    if (this._subscribed || !this._hass || !this._hass.connection) return;

    try {
      const publicKey = this._publicKey ? await this._publicKey : null;
      const reg = await this._hass.connection.sendMessagePromise({
        type: 'chatassistant/register',
        station_id: this._stationId,
        name: this._stationName,
        dnd: !!this._dnd,
        resume: Boolean(this._hasActiveSession && this._hasActiveSession()),
        ...(publicKey ? { public_key: publicKey } : {}),
        version: CA_VERSION,
        protocol: CA_PROTOCOL,
      });

      this._onEvent({
        event_type: 'init_info',
        my_nabu_url: reg.my_nabu_url,
        remote_enabled: reg.remote_enabled,
        remote_name: reg.remote_name,
        remote_provider: reg.remote_provider,
        ice_servers: reg.ice_servers,
      auto_snapshot_on_call: reg.auto_snapshot_on_call,
      ice_privacy_mode: reg.ice_privacy_mode,
      mutes: reg.mutes,
        room_id: reg.room_id,
        room_name: reg.room_name,
        hub_presence: reg.hub_presence,
        hub_presence_until: reg.hub_presence_until,
        stations: reg.stations,
        my_label: reg.my_label,
        integration: reg.integration,
      });

      // No automatic resubscribe: after a reconnect the station must
      // register again first, which the 'ready' listener below does.
      this._unsubscribe = await this._hass.connection.subscribeMessage(
        (msg) => this._onEvent(msg),
        { type: 'chatassistant/subscribe_events', station_id: this._stationId },
        { resubscribe: false }
      );

      this._subscribed = true;
      this._retryDelay = 0;
      if (this._registeredOnce && this._hasActiveSession && this._hasActiveSession()) {
        // Back after a lost connection mid-call: the network probably
        // changed, so the media path is negotiated again (v2.59.0)
        this._onEvent({ event_type: 'signaling_resumed' });
      }
      this._registeredOnce = true;
      if (!this._onReady) {
        this._connection = this._hass.connection;
        this._onReady = () => {
          this._subscribed = false;
          this._unsubscribe = null;
          this.init().catch((err) => console.error('[ChatAssistant] Re-register failed:', err));
        };
        this._connection.addEventListener('ready', this._onReady);
      }
      console.log('[ChatAssistant] Station verbunden.');

      try {
        const confs = await this.getConferences();
        const house = ((confs && confs.conferences) || []).find((c) => c.conference_id === 'hauskonferenz');
        if (house) {
          this._onEvent({
            event_type: 'conference_state_updated',
            conference_id: 'hauskonferenz',
            participants: house.participants,
          });
        }
      } catch (e) {
        console.debug('[ChatAssistant] Could not load conference state:', e);
      }
    } catch (err) {
      console.error('[ChatAssistant] Signaling-Fehler:', err);
      this._scheduleRetry(err);
      throw err;
    }
  }

  // Registering can fail while Home Assistant is still starting after a
  // restart (the socket is up, the integration not yet): try again with a
  // growing pause of up to a minute instead of staying offline
  _scheduleRetry(err) {
    if (this._destroyed || this._retryTimer || (err && err.code === 'invalid_station')) return;
    this._retryDelay = Math.min((this._retryDelay || 2500) * 2, 60000);
    this._retryTimer = setTimeout(() => {
      this._retryTimer = null;
      if (!this._destroyed) this.init().catch(() => {});
    }, this._retryDelay);
  }

  destroy() {
    this._destroyed = true;
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    if (this._connection && this._onReady) {
      this._connection.removeEventListener('ready', this._onReady);
    }
    this._onReady = null;
    if (this._unsubscribe) {
      this._unsubscribe().catch((err) => console.debug('[ChatAssistant] Unsubscribe failed:', err));
    }
    this._unsubscribe = null;
    this._subscribed = false;
  }

  async rename(name) {
    this._stationName = name;
    if (this._hass && this._hass.connection) {
      return this._hass.connection.sendMessagePromise({
        type: 'chatassistant/rename',
        station_id: this._stationId,
        name,
      });
    }
  }

  async setDnd(enabled) {
    this._dnd = !!enabled;
    if (this._hass && this._hass.connection) {
      return this._hass.connection.sendMessagePromise({
        type: 'chatassistant/set_dnd',
        station_id: this._stationId,
        dnd: this._dnd,
      });
    }
  }

  async joinConference(conferenceId = 'hauskonferenz') {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/conference_join',
      station_id: this._stationId,
      conference_id: conferenceId,
    });
  }

  async leaveConference() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/conference_leave',
      station_id: this._stationId,
    });
  }

  async getConferences() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/get_conferences',
    });
  }

  async sendOffer(targetId, callMode, sdp) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_offer',
      caller_id: this._stationId,
      target_id: targetId,
      call_mode: callMode,
      sdp,
    });
  }

  async sendAnswer(callerId, acceptedMode, sdp) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_answer',
      callee_id: this._stationId,
      target_id: callerId,
      accepted_mode: acceptedMode,
      sdp,
    });
  }

  async sendReject(callerId, reason = 'declined') {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_reject',
      callee_id: this._stationId,
      target_id: callerId,
      reason,
    });
  }

  async sendIceCandidate(targetId, candidate) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/ice_candidate',
      sender_id: this._stationId,
      target_id: targetId,
      candidate,
    });
  }

  async sendRenegotiate(targetId, sdp) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/renegotiate',
      sender_id: this._stationId,
      target_id: targetId,
      sdp,
    });
  }

  async sendCallEnd(targetId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_end',
      sender_id: this._stationId,
      target_id: targetId,
    });
  }

  async sendChatMessage(targetId, text, imageBase64, media = null, direct = false, encrypted = null, meta = null) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/chat_message',
      sender_id: this._stationId,
      target_id: targetId,
      text: text || null,
      image: imageBase64 || null,
      ...(media ? { media } : {}),
      ...(encrypted ? { encrypted } : {}),
      ...(meta ? { meta } : {}),
      direct,
      timestamp: Date.now(),
    });
  }

  async getChatKeys(targetId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/chat_keys',
      sender_id: this._stationId,
      target_id: targetId,
    });
  }

  /** Upload a video or voice message for the call chat; returns {id, kind, mime, size}. */
  async uploadCallMedia(blob, voice, directTarget = null, encryptedMime = null) {
    const form = new FormData();
    form.append('station_id', this._stationId);
    if (directTarget) {
      form.append('target_id', directTarget);
      form.append('direct', '1');
    }
    if (encryptedMime) {
      form.append('encrypted', '1');
      form.append('original_mime', encryptedMime);
    }
    if (voice) form.append('voice', '1');
    form.append('file', blob, blob.name || (voice ? 'voice' : 'video'));
    const resp = await this._hass.fetchWithAuth('/api/chatassistant/call_media', { method: 'POST', body: form });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.json();
  }

  async sendTranscriptConsent(action) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript_consent',
      station_id: this._stationId,
      action,
    });
  }

  async listTranscripts() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript/list',
      station_id: this._stationId,
    });
  }

  async currentTranscript() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript/current',
      station_id: this._stationId,
    });
  }

  async sendMuteState(targetId, muted) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/mute_state',
      sender_id: this._stationId,
      target_id: targetId,
      muted,
    });
  }

  async sendTranscription(targetId, text, isFinal = true) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcription',
      sender_id: this._stationId,
      target_id: targetId,
      text,
      is_final: isFinal,
    });
  }
}

// ==========================================
// 2b. RoomSignalingClient (Anonymous P2P Broker via WSS)
// ==========================================
class RoomSignalingClient {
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
      if (publicKey) this.sendSignal('CHATKEY', { public_key });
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

// ==========================================
// ==========================================
// 2c. AudioLoopbackTester (Microphone Quality Test)
// ==========================================
// ---------- Device choice (v2.29.0) ----------
// Microphone, camera and speaker are remembered per device (browser storage).
// Device ids are stable per site; the name is kept to find a device again
// when the browser handed out a new id.
const CA_DEV_KEYS = { audioinput: 'ca_dev_mic', videoinput: 'ca_dev_cam', audiooutput: 'ca_dev_out' };
const CA_DEV_NAMES = caTable({ audioinput: caK('Mikrofon'), videoinput: caK('Kamera'), audiooutput: caK('Lautsprecher') });

function caDevicePref(kind) {
  return safeGetStorage(CA_DEV_KEYS[kind], '') || '';
}

function caSetDevicePref(kind, id, label) {
  safeSetStorage(CA_DEV_KEYS[kind], id || '');
  safeSetStorage(`${CA_DEV_KEYS[kind]}_label`, id ? (label || '') : '');
}

async function caListDevices(kind) {
  const media = navigator.mediaDevices;
  if (!media || !media.enumerateDevices) return [];
  try {
    const all = await media.enumerateDevices();
    // "default"/"communications" are only aliases of a real device
    return all.filter((d) => d.kind === kind && d.deviceId && d.deviceId !== 'default' && d.deviceId !== 'communications');
  } catch (err) {
    return [];
  }
}

/** The saved device for kind: {id, missing}; missing when it is not plugged in. */
async function caResolveDevice(kind) {
  const id = caDevicePref(kind);
  if (!id) return { id: '', missing: false };
  const list = await caListDevices(kind);
  if (list.some((d) => d.deviceId === id)) return { id, missing: false };
  const label = safeGetStorage(`${CA_DEV_KEYS[kind]}_label`, '');
  const byName = label && list.find((d) => d.label === label);
  if (byName) return { id: byName.deviceId, missing: false };
  // Without permission the browser hides names and ids: just try it
  if (!list.some((d) => d.label)) return { id, missing: false };
  return { id: '', missing: true };
}

function caDeviceLabel(device, index) {
  return (device && device.label) || `${CA_DEV_NAMES[device.kind] || caT('Gerät')} ${index + 1}`;
}

class AudioLoopbackTester {
  constructor() {
    this._recorder = null;
    this._chunks = [];
    this._audioEl = null;
  }

  async record(seconds = 4, onTick = () => {}, deviceId = '') {
    this.stop();
    this._chunks = [];
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error(window.isSecureContext === false
        ? caT('Ohne HTTPS gibt der Browser das Mikrofon nicht frei.')
        : caT('Dieser Browser unterstützt keinen Mikrofonzugriff.'));
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: deviceId ? { deviceId: { exact: deviceId } } : true });
    this._recorder = new MediaRecorder(stream);
    this._recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) this._chunks.push(e.data);
    };

    return new Promise((resolve, reject) => {
      let remaining = seconds;
      onTick(remaining);
      const timer = setInterval(() => {
        remaining -= 1;
        onTick(remaining);
        if (remaining <= 0) {
          clearInterval(timer);
          try {
            if (this._recorder && this._recorder.state !== 'inactive') {
              this._recorder.stop();
            }
            stream.getTracks().forEach((t) => t.stop());
          } catch (e) {}
        }
      }, 1000);

      this._recorder.onstop = () => {
        const blob = new Blob(this._chunks, { type: 'audio/webm' });
        resolve(blob);
      };
      this._recorder.onerror = (e) => reject(e);
      this._recorder.start();
    });
  }

  play(blob, onEnd = () => {}, sinkId = '') {
    this.stop();
    const url = URL.createObjectURL(blob);
    this._audioEl = new Audio(url);
    if (sinkId && this._audioEl.setSinkId) this._audioEl.setSinkId(sinkId).catch(() => {});
    this._audioEl.onended = () => {
      URL.revokeObjectURL(url);
      onEnd();
    };
    this._audioEl.play();
  }

  stop() {
    if (this._recorder && this._recorder.state !== 'inactive') {
      try { this._recorder.stop(); } catch (e) {}
    }
    this._recorder = null;
    if (this._audioEl) {
      try { this._audioEl.pause(); } catch (e) {}
      this._audioEl = null;
    }
  }
}

// Local-only MediaPipe Face Landmarker assets (zero cloud requests, v2.38.0)
const CA_MEDIAPIPE_BASE = '/chatassistant_card/mediapipe';
const CA_FACE_EFFECTS = caTable([
  { id: 'none', icon: '🙂', label: caK('Aus') },
  { id: 'reindeer', icon: '🦌', label: caK('Rentier') },
  { id: 'cat', icon: '🐱', label: caK('Katze') },
  { id: 'dog', icon: '🐶', label: caK('Welpe') },
  { id: 'glasses', icon: '🕶️', label: caK('Brille') },
  { id: 'crown', icon: '👑', label: caK('Krone') },
  { id: 'pirate', icon: '🏴‍☠️', label: caK('Pirat') },
  { id: 'wizard', icon: '🧙', label: caK('Zauberer') },
  { id: 'butterfly', icon: '🦋', label: caK('Falter') },
]);

/**
 * Local in-browser video face effects using MediaPipe Face Landmarker.
 * Runs 100% locally via vendored WASM + float16 .task model (no cloud calls).
 */
class CaFaceFxEngine {
  constructor(onState = null) {
    this._onState = onState;
    this.effect = 'none';
    this.loading = false;
    this.error = '';
    this._landmarker = null;
    this._loadPromise = null;
    this._video = null;
    this._canvas = null;
    this._ctx = null;
    this._outputStream = null;
    this._sourceTrack = null;
    this._raf = null;
    this._timer = null;
    this._lastTs = -1;
    this._smooth = [];
    this._paused = false;
  }

  async _ensureLandmarker() {
    if (this._landmarker) return this._landmarker;
    if (this._loadPromise) return this._loadPromise;
    this.loading = true;
    this.error = '';
    if (this._onState) this._onState('loading');
    this._loadPromise = (async () => {
      const mod = await import(`${CA_MEDIAPIPE_BASE}/vision_bundle.mjs`);
      const vision = await mod.FilesetResolver.forVisionTasks(`${CA_MEDIAPIPE_BASE}/wasm`);
      const modelAssetPath = `${CA_MEDIAPIPE_BASE}/face_landmarker.task`;
      try {
        this._landmarker = await mod.FaceLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath, delegate: 'GPU' },
          runningMode: 'VIDEO',
          numFaces: 2,
          minFaceDetectionConfidence: 0.45,
          minFacePresenceConfidence: 0.45,
          minTrackingConfidence: 0.45,
        });
      } catch (_gpuErr) {
        this._landmarker = await mod.FaceLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath, delegate: 'CPU' },
          runningMode: 'VIDEO',
          numFaces: 2,
          minFaceDetectionConfidence: 0.45,
          minFacePresenceConfidence: 0.45,
          minTrackingConfidence: 0.45,
        });
      }
      return this._landmarker;
    })().catch((err) => {
      this._loadPromise = null;
      this.error = (err && err.message) || 'FaceLandmarker error';
      throw err;
    }).finally(() => {
      this.loading = false;
      if (this._onState) this._onState(this.error ? 'error' : 'ready');
    });
    return this._loadPromise;
  }

  _ensureElements() {
    if (!this._video && typeof document !== 'undefined') {
      const v = document.createElement('video');
      v.muted = true;
      v.playsInline = true;
      v.autoplay = true;
      this._video = v;
    }
    if (!this._canvas && typeof document !== 'undefined') {
      const c = document.createElement('canvas');
      c.width = 640;
      c.height = 480;
      this._canvas = c;
      this._ctx = c.getContext('2d', { alpha: false });
    }
  }

  updateSourceTrack(track) {
    if (!track) return;
    this._sourceTrack = track;
    this._smooth = [];
    this._ensureElements();
    if (this._video) {
      this._video.srcObject = new MediaStream([track]);
      this._video.play().catch(() => {});
    }
  }

  setPaused(paused) {
    this._paused = Boolean(paused);
    if (!this._paused && this.effect !== 'none' && !this._raf && !this._timer) {
      this._scheduleTick();
    }
  }

  async start(rawVideoTrack, effectId) {
    if (!rawVideoTrack || !effectId || effectId === 'none') {
      this.stop();
      return null;
    }
    this.effect = effectId;
    this._paused = false;
    this.updateSourceTrack(rawVideoTrack);
    await this._ensureLandmarker();
    if (this.effect === 'none') return null;
    this._ensureElements();
    if (!this._outputStream && this._canvas && this._canvas.captureStream) {
      this._outputStream = this._canvas.captureStream(25);
    }
    this._renderFrame();
    this._scheduleTick();
    const tracks = this._outputStream ? this._outputStream.getVideoTracks() : [];
    return tracks[0] || null;
  }

  stop() {
    this.effect = 'none';
    this._paused = false;
    if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
    if (this._timer) {
      clearTimeout(this._timer);
      this._timer = null;
    }
    if (this._outputStream) {
      this._outputStream.getTracks().forEach((t) => t.stop());
      this._outputStream = null;
    }
    if (this._video) {
      this._video.pause();
      this._video.srcObject = null;
    }
    this._sourceTrack = null;
    this._smooth = [];
    this._lastTs = -1;
  }

  _scheduleTick() {
    if (this.effect === 'none' || this._paused) return;
    if (typeof document !== 'undefined' && document.visibilityState === 'visible' && typeof requestAnimationFrame === 'function') {
      this._raf = requestAnimationFrame(() => {
        this._raf = null;
        this._renderFrame();
        this._scheduleTick();
      });
    } else {
      this._timer = setTimeout(() => {
        this._timer = null;
        this._renderFrame();
        this._scheduleTick();
      }, 40);
    }
  }

  _poseFromLandmarks(lm, w, h) {
    const pt = (idx) => {
      const p = lm[idx];
      return p ? { x: p.x * w, y: p.y * h, z: (p.z || 0) * w } : { x: w / 2, y: h / 2, z: 0 };
    };
    const avg = (idxs) => {
      let sx = 0; let sy = 0; let sz = 0;
      for (const i of idxs) { const p = pt(i); sx += p.x; sy += p.y; sz += p.z; }
      const n = idxs.length || 1;
      return { x: sx / n, y: sy / n, z: sz / n };
    };
    const leftEye = avg([33, 133, 159, 145]);
    const rightEye = avg([362, 263, 386, 374]);
    const forehead = pt(10);
    const chin = pt(152);
    const nose = pt(1);
    const noseBridge = pt(6);
    const cheekL = pt(234);
    const cheekR = pt(454);
    const topLip = pt(13);
    const botLip = pt(14);
    const eyeDist = Math.max(18, Math.hypot(rightEye.x - leftEye.x, rightEye.y - leftEye.y));
    const faceH = Math.max(eyeDist * 1.4, Math.hypot(chin.x - forehead.x, chin.y - forehead.y));
    return {
      leftEye,
      rightEye,
      eyeMid: { x: (leftEye.x + rightEye.x) / 2, y: (leftEye.y + rightEye.y) / 2 },
      forehead,
      chin,
      nose,
      noseBridge,
      cheekL,
      cheekR,
      mouth: { x: (topLip.x + botLip.x) / 2, y: (topLip.y + botLip.y) / 2 },
      mouthOpen: Math.hypot(botLip.x - topLip.x, botLip.y - topLip.y) / eyeDist,
      eyeDist,
      faceH,
      angle: Math.atan2(rightEye.y - leftEye.y, rightEye.x - leftEye.x),
    };
  }

  _smoothPose(idx, raw) {
    const prev = this._smooth[idx];
    if (!prev) {
      this._smooth[idx] = { pose: raw, ttl: 8 };
      return raw;
    }
    const a = 0.58;
    const lerp = (u, v) => u + (v - u) * a;
    const lerpPt = (p, q) => ({ x: lerp(p.x, q.x), y: lerp(p.y, q.y), z: lerp(p.z || 0, q.z || 0) });
    // Shortest angular interpolation
    let da = raw.angle - prev.pose.angle;
    while (da > Math.PI) da -= Math.PI * 2;
    while (da < -Math.PI) da += Math.PI * 2;
    const sm = {
      leftEye: lerpPt(prev.pose.leftEye, raw.leftEye),
      rightEye: lerpPt(prev.pose.rightEye, raw.rightEye),
      eyeMid: lerpPt(prev.pose.eyeMid, raw.eyeMid),
      forehead: lerpPt(prev.pose.forehead, raw.forehead),
      chin: lerpPt(prev.pose.chin, raw.chin),
      nose: lerpPt(prev.pose.nose, raw.nose),
      noseBridge: lerpPt(prev.pose.noseBridge, raw.noseBridge),
      cheekL: lerpPt(prev.pose.cheekL, raw.cheekL),
      cheekR: lerpPt(prev.pose.cheekR, raw.cheekR),
      mouth: lerpPt(prev.pose.mouth, raw.mouth),
      mouthOpen: lerp(prev.pose.mouthOpen, raw.mouthOpen),
      eyeDist: lerp(prev.pose.eyeDist, raw.eyeDist),
      faceH: lerp(prev.pose.faceH, raw.faceH),
      angle: prev.pose.angle + da * a,
    };
    this._smooth[idx] = { pose: sm, ttl: 8 };
    return sm;
  }

  _renderFrame() {
    const v = this._video;
    const c = this._canvas;
    const ctx = this._ctx;
    if (!v || !c || !ctx || v.readyState < 2 || !v.videoWidth || !v.videoHeight) return;

    const maxSide = 720;
    const scale = Math.min(1, maxSide / Math.max(v.videoWidth, v.videoHeight));
    const w = Math.max(160, Math.round(v.videoWidth * scale) & ~1);
    const h = Math.max(120, Math.round(v.videoHeight * scale) & ~1);
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }

    ctx.drawImage(v, 0, 0, w, h);

    if (this._landmarker && this.effect !== 'none' && !this._paused) {
      const now = performance.now();
      const ts = now > this._lastTs ? now : this._lastTs + 1;
      if (v.currentTime !== this._lastVideoTime) {
        this._lastVideoTime = v.currentTime;
        this._lastTs = ts;
        try {
          const res = this._landmarker.detectForVideo(v, ts);
          const faces = (res && res.faceLandmarks) || [];
          const next = [];
          faces.forEach((lm, idx) => {
            next[idx] = this._smoothPose(idx, this._poseFromLandmarks(lm, w, h));
          });
          if (!faces.length) {
            for (let i = 0; i < this._smooth.length; i++) {
              if (this._smooth[i] && this._smooth[i].ttl > 0) this._smooth[i].ttl -= 1;
              else this._smooth[i] = null;
            }
          } else {
            this._smooth.length = faces.length;
          }
        } catch (_err) { /* skip transient video frame */ }
      }
      for (const item of this._smooth) {
        if (item && item.pose) this._drawEffect(ctx, item.pose, this.effect);
      }
    }
  }

  _drawEffect(ctx, p, fx) {
    const d = p.eyeDist;
    const fh = p.faceH;
    const crownPt = {
      x: p.forehead.x + (p.forehead.x - p.nose.x) * 0.28,
      y: p.forehead.y + (p.forehead.y - p.nose.y) * 0.28,
    };

    if (fx === 'reindeer') {
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      // Warm furry ears
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(side * d * 0.92, d * 0.05);
        ctx.rotate(side * 0.45);
        ctx.fillStyle = '#7c4a26';
        ctx.beginPath();
        ctx.ellipse(0, 0, d * 0.34, d * 0.17, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#f4b5b0';
        ctx.beginPath();
        ctx.ellipse(0, 0, d * 0.2, d * 0.09, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      // Antlers
      ctx.strokeStyle = '#6b3e1b';
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      for (const side of [-1, 1]) {
        ctx.lineWidth = Math.max(4, d * 0.13);
        ctx.beginPath();
        ctx.moveTo(side * d * 0.42, 0);
        ctx.quadraticCurveTo(side * d * 0.85, -d * 0.72, side * d * 1.15, -d * 1.45);
        ctx.stroke();
        ctx.lineWidth = Math.max(3, d * 0.095);
        ctx.beginPath();
        ctx.moveTo(side * d * 0.68, -d * 0.56);
        ctx.lineTo(side * d * 0.46, -d * 1.1);
        ctx.moveTo(side * d * 0.94, -d * 0.98);
        ctx.lineTo(side * d * 1.28, -d * 0.92);
        ctx.moveTo(side * d * 1.02, -d * 1.18);
        ctx.lineTo(side * d * 0.82, -d * 1.56);
        ctx.stroke();
      }
      ctx.restore();

      // Shiny Rudolf nose
      ctx.save();
      ctx.translate(p.nose.x, p.nose.y);
      const nr = d * 0.27;
      const g = ctx.createRadialGradient(-nr * 0.3, -nr * 0.3, nr * 0.1, 0, 0, nr);
      g.addColorStop(0, '#ff8080');
      g.addColorStop(0.45, '#e11d48');
      g.addColorStop(1, '#881337');
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(0, 0, nr, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,0.75)';
      ctx.beginPath();
      ctx.arc(-nr * 0.32, -nr * 0.32, nr * 0.22, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    } else if (fx === 'cat') {
      // Cat ears on forehead
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      for (const side of [-1, 1]) {
        ctx.fillStyle = '#334155';
        ctx.beginPath();
        ctx.moveTo(side * d * 0.38, d * 0.08);
        ctx.lineTo(side * d * 0.96, -d * 0.88);
        ctx.lineTo(side * d * 1.14, d * 0.16);
        ctx.closePath();
        ctx.fill();
        ctx.fillStyle = '#f9a8d4';
        ctx.beginPath();
        ctx.moveTo(side * d * 0.52, d * 0.04);
        ctx.lineTo(side * d * 0.91, -d * 0.62);
        ctx.lineTo(side * d * 1.01, d * 0.08);
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();
      // Cute pink nose & whiskers
      ctx.save();
      ctx.translate(p.nose.x, p.nose.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#f472b6';
      ctx.beginPath();
      ctx.moveTo(0, d * 0.14);
      ctx.lineTo(-d * 0.18, -d * 0.08);
      ctx.lineTo(d * 0.18, -d * 0.08);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.9)';
      ctx.lineWidth = Math.max(2, d * 0.045);
      ctx.lineCap = 'round';
      for (const side of [-1, 1]) {
        for (const dy of [-0.08, 0.06, 0.2]) {
          ctx.beginPath();
          ctx.moveTo(side * d * 0.36, d * dy);
          ctx.lineTo(side * d * 1.18, d * (dy * 1.8));
          ctx.stroke();
        }
      }
      ctx.restore();
    } else if (fx === 'dog') {
      // Floppy puppy ears
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(side * d * 1.05, -d * 0.25);
        ctx.rotate(side * 0.28);
        ctx.fillStyle = '#854d0e';
        ctx.beginPath();
        ctx.ellipse(0, fh * 0.22, d * 0.28, fh * 0.34, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#a16207';
        ctx.beginPath();
        ctx.ellipse(0, fh * 0.2, d * 0.16, fh * 0.22, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      ctx.restore();
      // Puppy nose
      ctx.save();
      ctx.translate(p.nose.x, p.nose.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#1e293b';
      ctx.beginPath();
      ctx.ellipse(0, 0, d * 0.23, d * 0.16, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,0.55)';
      ctx.beginPath();
      ctx.arc(-d * 0.07, -d * 0.05, d * 0.05, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      // Fun pink tongue when mouth opens
      if (p.mouthOpen > 0.22) {
        ctx.save();
        ctx.translate(p.mouth.x, p.mouth.y + d * 0.08);
        ctx.rotate(p.angle);
        ctx.fillStyle = '#fb7185';
        ctx.beginPath();
        ctx.roundRect(-d * 0.19, 0, d * 0.38, d * 0.44, [4, 4, d * 0.19, d * 0.19]);
        ctx.fill();
        ctx.strokeStyle = '#e11d48';
        ctx.lineWidth = Math.max(1.5, d * 0.03);
        ctx.beginPath();
        ctx.moveTo(0, d * 0.05);
        ctx.lineTo(0, d * 0.34);
        ctx.stroke();
        ctx.restore();
      }
    } else if (fx === 'glasses') {
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      const lw = d * 0.46;
      const lh = d * 0.32;
      ctx.lineWidth = Math.max(3, d * 0.07);
      ctx.strokeStyle = '#facc15';
      for (const side of [-1, 1]) {
        const lx = side * d * 0.5;
        ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
        ctx.beginPath();
        ctx.roundRect(lx - lw / 2, -lh / 2, lw, lh, d * 0.12);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = 'rgba(56, 189, 248, 0.35)';
        ctx.beginPath();
        ctx.moveTo(lx - lw * 0.25, -lh * 0.35);
        ctx.lineTo(lx + lw * 0.05, -lh * 0.35);
        ctx.lineTo(lx - lw * 0.15, lh * 0.35);
        ctx.lineTo(lx - lw * 0.35, lh * 0.35);
        ctx.closePath();
        ctx.fill();
      }
      ctx.beginPath();
      ctx.moveTo(-d * 0.27, -d * 0.05);
      ctx.lineTo(d * 0.27, -d * 0.05);
      ctx.moveTo(-d * 0.73, -d * 0.05);
      ctx.lineTo(-d * 0.98, -d * 0.12);
      ctx.moveTo(d * 0.73, -d * 0.05);
      ctx.lineTo(d * 0.98, -d * 0.12);
      ctx.stroke();
      ctx.restore();
    } else if (fx === 'crown') {
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      const cw = d * 1.55;
      const ch = d * 0.95;
      const grad = ctx.createLinearGradient(-cw / 2, -ch, cw / 2, 0);
      grad.addColorStop(0, '#fde047');
      grad.addColorStop(0.5, '#f59e0b');
      grad.addColorStop(1, '#fef08a');
      ctx.fillStyle = grad;
      ctx.strokeStyle = '#b45309';
      ctx.lineWidth = Math.max(2, d * 0.05);
      ctx.beginPath();
      ctx.moveTo(-cw * 0.5, 0);
      ctx.lineTo(-cw * 0.56, -ch * 0.82);
      ctx.lineTo(-cw * 0.26, -ch * 0.44);
      ctx.lineTo(0, -ch);
      ctx.lineTo(cw * 0.26, -ch * 0.44);
      ctx.lineTo(cw * 0.56, -ch * 0.82);
      ctx.lineTo(cw * 0.5, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      const gems = [[-cw * 0.28, '#ef4444'], [0, '#3b82f6'], [cw * 0.28, '#10b981']];
      for (const [gx, col] of gems) {
        ctx.fillStyle = col;
        ctx.beginPath();
        ctx.arc(gx, -ch * 0.2, d * 0.09, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    } else if (fx === 'pirate') {
      // Eye patch over one eye + diagonal strap
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = Math.max(3, d * 0.075);
      ctx.beginPath();
      ctx.moveTo(-d * 0.98, -d * 0.55);
      ctx.lineTo(d * 0.98, d * 0.25);
      ctx.stroke();
      ctx.fillStyle = '#0f172a';
      ctx.beginPath();
      ctx.ellipse(d * 0.5, 0, d * 0.34, d * 0.27, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      // Pirate tricorn hat
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#1e293b';
      ctx.strokeStyle = '#eab308';
      ctx.lineWidth = Math.max(2.5, d * 0.055);
      ctx.beginPath();
      ctx.moveTo(-d * 1.25, 0);
      ctx.quadraticCurveTo(-d * 0.65, -d * 1.15, 0, -d * 0.88);
      ctx.quadraticCurveTo(d * 0.65, -d * 1.15, d * 1.25, 0);
      ctx.quadraticCurveTo(0, d * 0.22, -d * 1.25, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#f8fafc';
      ctx.beginPath();
      ctx.arc(0, -d * 0.45, d * 0.16, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    } else if (fx === 'wizard') {
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#1d4ed8';
      ctx.strokeStyle = '#fbbf24';
      ctx.lineWidth = Math.max(2, d * 0.045);
      // Cone
      ctx.beginPath();
      ctx.moveTo(-d * 0.95, 0);
      ctx.quadraticCurveTo(-d * 0.15, -d * 1.45, d * 0.22, -d * 1.85);
      ctx.quadraticCurveTo(d * 0.55, -d * 1.1, d * 0.95, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      // Brim
      ctx.fillStyle = '#1e40af';
      ctx.beginPath();
      ctx.ellipse(0, d * 0.02, d * 1.38, d * 0.24, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Gold stars
      ctx.fillStyle = '#fde047';
      ctx.font = `bold ${Math.round(d * 0.34)}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.fillText('★', -d * 0.18, -d * 0.55);
      ctx.font = `bold ${Math.round(d * 0.24)}px sans-serif`;
      ctx.fillText('✦', d * 0.28, -d * 0.95);
      ctx.restore();
    } else if (fx === 'butterfly') {
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      for (const side of [-1, 1]) {
        const g = ctx.createLinearGradient(0, -d * 0.5, side * d * 1.1, d * 0.45);
        g.addColorStop(0, '#ec4899');
        g.addColorStop(0.5, '#a855f7');
        g.addColorStop(1, '#38bdf8');
        ctx.fillStyle = g;
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.lineWidth = Math.max(2, d * 0.04);
        // Upper wing around eye
        ctx.beginPath();
        ctx.moveTo(side * d * 0.12, -d * 0.02);
        ctx.bezierCurveTo(side * d * 0.45, -d * 0.72, side * d * 1.28, -d * 0.62, side * d * 1.05, d * 0.05);
        ctx.bezierCurveTo(side * d * 1.12, d * 0.42, side * d * 0.5, d * 0.48, side * d * 0.14, d * 0.14);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        // Cut out eye opening softly
        ctx.fillStyle = 'rgba(255,255,255,0.22)';
        ctx.beginPath();
        ctx.ellipse(side * d * 0.52, 0, d * 0.22, d * 0.14, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
  }
}

// 3. WebRTCManager Module (Multi-Peer Mesh & P2P)
// ==========================================
class WebRTCManager {
  constructor(onRemoteStream, onIceCandidate, onRemoteStreamEnded = () => {}, iceServers = null) {
    this._onRemoteStream = onRemoteStream;
    this._onIceCandidate = onIceCandidate;
    this._onRemoteStreamEnded = onRemoteStreamEnded;
    this._peers = new Map(); // peerId -> { pc, peerName, stream }
    this._localStream = null;
    this._rawVideoTrack = null;
    this._filteredVideoTrack = null;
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
    this._widenIce(pc);
    await pc.setRemoteDescription(new RTCSessionDescription(desc));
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
    const constraints = {
      audio: {
        echoCancellation: dspConfig.echoCancellation !== false,
        noiseSuppression: dspConfig.noiseSuppression !== false,
        autoGainControl: dspConfig.autoGainControl !== false,
      },
      video: callMode === 'video' ? {
        width: { ideal: 1280 },
        height: { ideal: 720 },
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
        this._localStream = await media.getUserMedia(constraints);
      } catch (devErr) {
        const pinned = constraints.audio.deviceId || (constraints.video && constraints.video.deviceId);
        if (!pinned || (devErr && (devErr.name === 'NotAllowedError' || devErr.name === 'SecurityError'))) throw devErr;
        // Chosen device busy or gone: take the default one instead
        console.warn('[ChatAssistant] Chosen device failed, using default:', devErr);
        if (constraints.audio.deviceId) { delete constraints.audio.deviceId; this.deviceFallback.push(caT('Mikrofon')); }
        if (constraints.video && constraints.video.deviceId) { delete constraints.video.deviceId; this.deviceFallback.push(caT('Kamera')); }
        this.deviceFallback = [...new Set(this.deviceFallback)];
        this._localStream = await media.getUserMedia(constraints);
      }
      this.mediaIssue = null;
      this._rawVideoTrack = this._localStream ? (this._localStream.getVideoTracks()[0] || null) : null;
      return this._localStream;
    } catch (err) {
      console.warn('[ChatAssistant] getUserMedia failed:', err);
      if (constraints.video && err && err.name !== 'NotAllowedError' && err.name !== 'SecurityError') {
        // No or busy camera: talk without picture
        try {
          this._localStream = await media.getUserMedia({ audio: constraints.audio, video: false });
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
    const peerInfo = { pc, peerName: peerName || peerId, stream: null };
    this._peers.set(peerId, peerInfo);

    pc.ontrack = (event) => {
      // Without a stream id (some Safari/iOS offers) build our own stream
      // instead of dropping the track: the picture stayed missing (v2.11.43)
      let stream = event.streams && event.streams[0];
      if (!stream) {
        stream = peerInfo.stream || new MediaStream();
        if (!stream.getTracks().includes(event.track)) stream.addTrack(event.track);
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
        pc.addTrack(track, this._localStream);
      });
    }

    return pc;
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
    if (peer.offerer === undefined) peer.offerer = true;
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
      : { video: { width: { ideal: 1280 }, height: { ideal: 720 }, ...(videoPick || (deviceId ? pick : { facingMode: 'user' })) } };
    let fresh;
    try {
      fresh = (await navigator.mediaDevices.getUserMedia(constraints)).getTracks()[0];
    } catch (err) {
      // Some cameras and headsets open only once: free the old one and retry
      if (!old || (err && err.name !== 'NotReadableError' && err.name !== 'AbortError')) throw err;
      old.stop();
      fresh = (await navigator.mediaDevices.getUserMedia(constraints)).getTracks()[0];
    }
    if (old) fresh.enabled = old.enabled;
    if (!isAudio) {
      this._rawVideoTrack = fresh;
      if (this._filteredVideoTrack) {
        if (old && old !== fresh) old.stop();
        if (this._onRawVideoChange) this._onRawVideoChange(fresh);
        return true;
      }
    }
    for (const peer of this._peers.values()) {
      const sender = peer.pc.getSenders().find((x) => x.track && x.track.kind === fresh.kind);
      if (sender) await sender.replaceTrack(fresh);
    }
    const streamOld = isAudio ? stream.getAudioTracks()[0] : stream.getVideoTracks()[0];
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
    for (const peer of this._peers.values()) {
      const sender = peer.pc.getSenders().find((x) => x.track && x.track.kind === 'video');
      if (sender) await sender.replaceTrack(active);
    }
    const current = stream.getVideoTracks()[0];
    if (current && current !== active) {
      stream.removeTrack(current);
    }
    if (!stream.getVideoTracks().includes(active)) {
      stream.addTrack(active);
    }
    return true;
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
      this._onRemoteStreamEnded(peerId);
    }
  }

  closePeers() {
    this._peers.forEach((peer, peerId) => {
      try { peer.pc.close(); } catch (e) {}
      this._onRemoteStreamEnded(peerId);
    });
    this._peers.clear();
  }

  close() {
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

// ==========================================
// 4. ConsentDialog Module
// ==========================================
class ConsentDialog {
  static renderIncomingCall(callerName, callMode) {
    const isVideo = callMode === 'video';
    return `
      <div class="call-modal" role="alertdialog" aria-labelledby="callModalTitle" aria-describedby="callModalCaller">
        <div class="pulse-ring ring-active" aria-hidden="true"><ha-icon icon="mdi:bell-ring"></ha-icon></div>
        <div class="call-modal-title" id="callModalTitle">
          ${caT('Eingehender {0}!', isVideo ? caT('Videoanruf') : caT('Sprachanruf'))}
        </div>
        <div class="call-modal-caller" id="callModalCaller">
          von <strong>${callerName}</strong>
        </div>
        <div class="consent-buttons">
          ${isVideo ? `
            <button id="btnAcceptVideo" class="btn-success">
              <ha-icon icon="mdi:video"></ha-icon> ${caT('Mit Video annehmen')}
            </button>
          ` : ''}
          <button id="btnAcceptAudio" class="btn-audio">
            <ha-icon icon="mdi:microphone"></ha-icon> ${caT('Nur Audio annehmen')}
          </button>
          <button id="btnReject" class="btn-danger">
            <ha-icon icon="mdi:phone-hangup"></ha-icon> ${caT('Ablehnen')}
          </button>
        </div>

        <div class="quick-replies-container" style="margin-top: 18px; border-top: 1px dashed var(--divider-color, rgba(127,127,127,0.3)); padding-top: 12px;">
          <div style="font-size: 0.75rem; color: var(--ca-subtext); margin-bottom: 6px;">
            ${caT('⚡ Schnellantwort an Besucher senden:')}
          </div>
          <div style="display: flex; gap: 6px; justify-content: center; flex-wrap: wrap;">
            <button class="chip-btn" data-reply="Bitte legen Sie das Paket vor die Haustür. Danke!">
              <ha-icon icon="mdi:package-variant-closed"></ha-icon> ${caT('Paket ablegen')}
            </button>
            <button class="chip-btn" data-reply="Einen Moment bitte, ich komme gleich zur Tür!">
              <ha-icon icon="mdi:timer-sand"></ha-icon> ${caT('Komme gleich')}
            </button>
            <button class="chip-btn" data-reply="Wir haben gerade keine Zeit, bitte versuchen Sie es später.">
              <ha-icon icon="mdi:cancel"></ha-icon> ${caT('Später')}
            </button>
          </div>
        </div>
      </div>
    `;
  }

  static renderCalling(peerName) {
    return `
      <div class="call-modal">
        <div class="pulse-ring"><ha-icon icon="mdi:phone-outgoing"></ha-icon></div>
        <div class="call-modal-title">
          ${caT('Anruf an {0} …', peerName)}
        </div>
        <div class="call-modal-caller">
          ${caT('Es klingelt – warte, bis jemand abnimmt.')}
        </div>
        <div style="margin-top: 20px;">
          <button id="btnCancelCall" class="btn-danger">
            <ha-icon icon="mdi:close"></ha-icon> ${caT('Abbrechen')}
          </button>
        </div>
      </div>
    `;
  }
}

// ==========================================
// 5. TranscriptionEngine Module
// ==========================================
// Live captions in calls. Two ways to recognise speech:
//  * 'ha'      – the card finds sentences in its own microphone stream (voice
//                activity detection) and streams each one as 16 kHz PCM to
//                the speech-to-text engine of Home Assistant (Cloud, Whisper …)
//  * 'browser' – the Web Speech API of Chrome/Edge/Safari
// Both stop listening while the microphone is muted.

const CA_STT_RATE = 16000;
const CA_STT_FRAME = 320; // 20 ms at 16 kHz

// Streaming downsampler (box filter + fractional step): good enough for speech
class CaResampler {
  constructor(inRate, outRate = CA_STT_RATE) {
    this.ratio = inRate / outRate;
    this._rest = new Float32Array(0);
    this._pos = 0;
  }

  process(input) {
    const data = new Float32Array(this._rest.length + input.length);
    data.set(this._rest, 0);
    data.set(input, this._rest.length);
    const r = this.ratio;
    if (r <= 1) {
      this._rest = new Float32Array(0);
      return data;
    }
    const out = new Float32Array(Math.floor((data.length - this._pos) / r) + 1);
    let n = 0;
    let pos = this._pos;
    while (pos + r <= data.length) {
      const s = Math.floor(pos);
      const e = Math.min(data.length, Math.floor(pos + r));
      let sum = 0;
      for (let i = s; i < e; i++) sum += data[i];
      out[n++] = sum / Math.max(1, e - s);
      pos += r;
    }
    const keep = Math.floor(pos);
    this._rest = data.slice(keep);
    this._pos = pos - keep;
    return out.subarray(0, n);
  }
}

// Voice activity detection on 20 ms frames. The noise floor is the quietest
// level of the last 3 s ("minimum statistics"): words always have short gaps,
// so it follows a fan or TV switched on mid-call, yet stays put while talking.
// feed() returns events: {type:'start', frames:[…pre-roll]}, {type:'frame',
// frame}, {type:'end', reason:'silence'|'max'}.
class CaVad {
  constructor(opts = {}) {
    this.startFrames = opts.startFrames || 4; // 80 ms of speech to start
    this.hangFrames = opts.hangFrames || 40; // 800 ms of silence to end
    this.maxFrames = opts.maxFrames || 750; // 15 s per sentence at most
    this.prerollFrames = opts.prerollFrames || 15; // 300 ms before the start
    this.minLevel = opts.minLevel ?? -52; // dBFS, never treat quieter as speech
    this.margin = opts.margin ?? 11; // dB above the noise floor
    this.window = opts.window || 150; // frames for the noise floor (3 s)
    this.warmup = opts.warmup || 10; // frames before the first decision
    this.floor = -100;
    this.speaking = false;
    this._levels = [];
    this._loud = 0;
    this._quiet = 0;
    this._count = 0;
    this._preroll = [];
  }

  static level(frame) {
    let sum = 0;
    for (let i = 0; i < frame.length; i++) sum += frame[i] * frame[i];
    const rms = Math.sqrt(sum / Math.max(1, frame.length));
    return rms > 0 ? 20 * Math.log10(rms) : -100;
  }

  feed(frame) {
    const db = CaVad.level(frame);
    const events = [];
    this._levels.push(db);
    if (this._levels.length > this.window) this._levels.shift();
    let floor = 0;
    for (const l of this._levels) floor = Math.min(floor, l);
    this.floor = floor;
    if (this._levels.length < this.warmup) return events;
    const startLevel = Math.max(this.minLevel, floor + this.margin);
    const keepLevel = Math.max(this.minLevel - 3, floor + this.margin - 4);
    if (!this.speaking) {
      this._preroll.push(frame);
      if (this._preroll.length > this.prerollFrames + this.startFrames) this._preroll.shift();
      this._loud = db > startLevel ? this._loud + 1 : 0;
      if (this._loud >= this.startFrames) {
        this.speaking = true;
        this._quiet = 0;
        this._count = this._preroll.length;
        events.push({ type: 'start', frames: this._preroll.slice() });
        this._preroll = [];
      }
      return events;
    }
    this._count += 1;
    events.push({ type: 'frame', frame });
    this._quiet = db > keepLevel ? 0 : this._quiet + 1;
    if (this._quiet >= this.hangFrames) {
      events.push({ type: 'end', reason: 'silence' });
      this._reset();
    } else if (this._count >= this.maxFrames) {
      events.push({ type: 'end', reason: 'max' });
      this._reset();
      // Still talking: the next sentence starts right away
      this._loud = this.startFrames - 1;
    }
    return events;
  }

  _reset() {
    this.speaking = false;
    this._loud = 0;
    this._quiet = 0;
    this._count = 0;
    this._preroll = [];
  }
}

function caFloatToPcm16(frames) {
  let len = 0;
  for (const f of frames) len += f.length;
  const out = new Int16Array(len);
  let o = 0;
  for (const f of frames) {
    for (let i = 0; i < f.length; i++) {
      const v = Math.max(-1, Math.min(1, f[i]));
      out[o++] = v < 0 ? v * 0x8000 : v * 0x7fff;
    }
  }
  return out;
}

const CA_STT_WORKLET = `
class CaSttTap extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buf = new Float32Array(1024);
    this.fill = 0;
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) {
      let i = 0;
      while (i < ch.length) {
        const n = Math.min(this.buf.length - this.fill, ch.length - i);
        this.buf.set(ch.subarray(i, i + n), this.fill);
        this.fill += n;
        i += n;
        if (this.fill === this.buf.length) {
          this.port.postMessage(this.buf.slice(0));
          this.fill = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor('ca-stt-tap', CaSttTap);
`;

// One sentence = one websocket subscription; audio goes as binary messages
class CaSttSegment {
  constructor(engine, seq) {
    this.engine = engine;
    this.seq = seq;
    this.handlerId = null;
    this.pending = [];
    this.ended = false;
    this.done = false;
    this.unsub = null;
    this._batch = [];
    this._batchLen = 0;
  }

  async open(hass, language) {
    try {
      this.unsub = await hass.connection.subscribeMessage(
        (ev) => this._onEvent(ev),
        language ? { type: 'chatassistant/stt/stream', language } : { type: 'chatassistant/stt/stream' },
        { resubscribe: false }
      );
    } catch (err) {
      this.done = true;
      this.engine._segmentFailed(this, (err && err.code) || 'open_failed');
    }
  }

  _onEvent(ev) {
    if (ev.type === 'ready') {
      this.handlerId = ev.handler_id;
      for (const chunk of this.pending) this._send(chunk);
      this.pending = [];
      if (this.ended) this._send(null);
      return;
    }
    if (ev.type === 'result' || ev.type === 'error') {
      this.done = true;
      this._close();
      if (ev.type === 'result') this.engine._segmentResult(this, ev.text || '');
      else this.engine._segmentFailed(this, ev.code || 'error');
    }
  }

  push(pcm16) {
    if (this.ended || this.done) return;
    this._batch.push(pcm16);
    this._batchLen += pcm16.length;
    if (this._batchLen >= CA_STT_FRAME * 5) this._flush(); // 100 ms per message
  }

  _flush() {
    if (!this._batchLen) return;
    const merged = new Int16Array(this._batchLen);
    let o = 0;
    for (const b of this._batch) { merged.set(b, o); o += b.length; }
    this._batch = [];
    this._batchLen = 0;
    if (this.handlerId === null) this.pending.push(merged);
    else this._send(merged);
  }

  end() {
    if (this.ended) return;
    this._flush();
    this.ended = true;
    if (this.handlerId !== null) this._send(null);
  }

  _send(pcm16) {
    const socket = this.engine._socket();
    if (!socket || socket.readyState !== 1) return;
    const bytes = pcm16 ? new Uint8Array(pcm16.buffer, pcm16.byteOffset, pcm16.byteLength) : null;
    const msg = new Uint8Array(1 + (bytes ? bytes.length : 0));
    msg[0] = this.handlerId;
    if (bytes) msg.set(bytes, 1);
    try { socket.send(msg); } catch (err) { /* connection lost */ }
  }

  _close() {
    const unsub = this.unsub;
    this.unsub = null;
    if (unsub) Promise.resolve().then(() => unsub()).catch(() => {});
  }

  abort() {
    this.end();
    this.done = true;
    this._close();
  }
}

class TranscriptionEngine {
  constructor({ onLocal, onChange, getHass } = {}) {
    this._onLocal = onLocal || (() => {});
    this._onChange = onChange || (() => {});
    this._getHass = getHass || (() => null);
    this._lines = [];
    this._log = []; // every finished line of the call, for the history (v2.11.50)
    this.mode = 'off'; // active way: 'ha' | 'browser' | 'off'
    this.status = 'idle'; // idle | listening | speaking | muted | error | unavailable
    this.statusText = '';
    this._wanted = 'auto';
    this._info = null;
    this._infoAt = 0;
    this._muted = false;
    this._running = false;
    this._seq = 0;
    this._segments = new Set();
    this._results = new Map();
    this._nextOut = 1;
    this._failures = 0;
    this._ctx = null;
    this._recognition = null;
    this._lastInterimSent = 0;
    this._interimTimer = null;
    this._sweep = null;
    this._speaker = 'Ich';
    this._hideOutput = false;
    this._requireHa = false;
    this._haOnly = false;
  }

  // 'auto' | 'ha' | 'browser' | 'off' (card option overrides the integration)
  configure(mode) {
    this._wanted = mode || 'auto';
  }

  async _loadInfo() {
    const hass = this._getHass();
    if (!hass || !hass.connection) return null;
    if (this._info && Date.now() - this._infoAt < 60000) return this._info;
    try {
      this._info = await hass.connection.sendMessagePromise({ type: 'chatassistant/stt/info' });
    } catch (err) {
      this._info = { available: false, error: 'old_backend', call_mode: 'auto' };
    }
    this._infoAt = Date.now();
    return this._info;
  }

  _language() {
    const info = this._info || {};
    if (info.language) return info.language;
    const hass = this._getHass();
    const lang = (hass && (hass.locale && hass.locale.language || hass.language)) || navigator.language || 'de';
    return lang.includes('-') ? lang : `${lang}-${lang.toUpperCase()}`;
  }

  // iOS only runs an AudioContext created or resumed inside a tap. start()
  // waits for the backend first, so the tap handler calls this beforehand
  // (v2.11.49)
  prime() {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    try {
      if (!this._primedCtx || this._primedCtx.state === 'closed') this._primedCtx = new Ctx();
      if (this._primedCtx.state === 'suspended') this._primedCtx.resume().catch(() => {});
    } catch (err) {
      this._primedCtx = null;
    }
  }

  async start(stream, muted = false, options = {}) {
    this.stop();
    this._running = true;
    this._muted = !!muted;
    this._speaker = options.speaker || 'Ich';
    this._hideOutput = Boolean(options.hideOutput);
    this._requireHa = Boolean(options.requireHa);
    const runId = ++this._runId;
    const info = await this._loadInfo();
    if (!this._running || runId !== this._runId) return;
    let wanted = this._wanted;
    if (wanted === 'auto') wanted = (info && info.call_mode) || 'auto';
    const hasBrowser = !!(window.SpeechRecognition || window.webkitSpeechRecognition);
    const hasHa = !!(info && info.available) && !!stream && stream.getAudioTracks().length > 0
      && !!(window.AudioContext || window.webkitAudioContext);
    let mode = 'off';
    if (this._requireHa) mode = hasHa ? 'ha' : 'off';
    // 'ha' never falls back to the browser: Chrome sends the audio to Google (D8)
    else if (wanted === 'ha') mode = hasHa ? 'ha' : 'off';
    else if (wanted === 'browser') mode = hasBrowser ? 'browser' : (hasHa ? 'ha' : 'off');
    else if (wanted !== 'off') mode = hasHa ? 'ha' : (hasBrowser ? 'browser' : 'off');
    this.mode = mode;
    this._haOnly = this._requireHa || wanted === 'ha';
    this._sweep = setInterval(() => this._expire(), 2000);
    if (mode === 'ha') {
      this._setStatus('listening', caT('Untertitel: {0}', info.engine_name || 'Home Assistant'));
      await this._startHa(stream, runId);
    } else if (mode === 'browser') {
      this._setStatus('listening', caT('Untertitel: Browser-Spracherkennung'));
      this._startBrowser();
    } else {
      this._setStatus(wanted === 'off' ? 'idle' : 'unavailable',
        wanted === 'off' ? '' : caT('Untertitel nicht verfügbar'));
    }
  }

  stop() {
    this._running = false;
    this._runId = (this._runId || 0) + 1;
    if (this._sweep) { clearInterval(this._sweep); this._sweep = null; }
    if (this._interimTimer) { clearTimeout(this._interimTimer); this._interimTimer = null; }
    for (const seg of this._segments) seg.abort();
    this._segments.clear();
    this._results.clear();
    this._current = null;
    if (this._ctx) {
      try { this._ctx.close(); } catch (err) { /* already closed */ }
      this._ctx = null;
    }
    if (this._recognition) {
      const rec = this._recognition;
      this._recognition = null;
      try { rec.abort(); } catch (err) { /* not started */ }
    }
    this._lines = [];
    this.mode = 'off';
    this.status = 'idle';
    this.statusText = '';
    this._failures = 0;
  }

  setMuted(muted) {
    this._muted = !!muted;
    if (!this._running) return;
    if (this._muted) {
      if (this._current) { this._current.end(); this._current = null; }
      if (this._vad) this._vad._reset();
      if (!this._hideOutput) this._dropLive(this._speaker);
      if (this._recognition) {
        const rec = this._recognition;
        this._recognition = null;
        try { rec.abort(); } catch (err) { /* ignore */ }
      }
      this._setStatus('muted', caT('Stumm – keine Untertitel'));
    } else {
      if (this.mode === 'browser' && !this._recognition) this._startBrowser();
      this._setStatus('listening', this.mode === 'ha' ? caT('Untertitel aktiv') : caT('Untertitel: Browser-Spracherkennung'));
    }
  }

  // ---- Home Assistant speech-to-text ------------------------------------

  _socket() {
    const hass = this._getHass();
    return hass && hass.connection && hass.connection.socket;
  }

  async _startHa(stream, runId) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    let ctx;
    try {
      ctx = (this._primedCtx && this._primedCtx.state !== 'closed') ? this._primedCtx : new Ctx();
      this._primedCtx = null;
    } catch (err) {
      this._fallbackToBrowser('audio');
      return;
    }
    this._ctx = ctx;
    if (ctx.state === 'suspended') {
      try { await ctx.resume(); } catch (err) { /* checked below */ }
    }
    if (ctx.state !== 'running') {
      // Audio blocked (no tap): rather browser recognition than silence
      console.warn('[ChatAssistant] AudioContext state', ctx.state, '– using browser recognition');
      this._fallbackToBrowser('audio_suspended');
      return;
    }
    const source = ctx.createMediaStreamSource(new MediaStream(stream.getAudioTracks()));
    this._resampler = new CaResampler(ctx.sampleRate);
    this._vad = new CaVad({ maxFrames: Math.min(750, ((this._info && this._info.max_seconds) || 30) * 50 - 50) });
    this._frameBuf = new Float32Array(CA_STT_FRAME);
    this._frameFill = 0;
    const onAudio = (samples) => {
      if (!this._running || runId !== this._runId) return;
      this._onSamples(samples);
    };
    let tapped = false;
    if (ctx.audioWorklet && window.AudioWorkletNode) {
      let url = null;
      try {
        url = URL.createObjectURL(new Blob([CA_STT_WORKLET], { type: 'application/javascript' }));
        await ctx.audioWorklet.addModule(url);
        if (runId !== this._runId) return;
        const node = new AudioWorkletNode(ctx, 'ca-stt-tap');
        node.port.onmessage = (e) => onAudio(e.data);
        source.connect(node);
        // A silent sink keeps the graph running without echoing the microphone
        const sink = ctx.createGain();
        sink.gain.value = 0;
        node.connect(sink).connect(ctx.destination);
        tapped = true;
      } catch (err) {
        console.debug('[ChatAssistant] AudioWorklet not usable, using ScriptProcessor', err);
      } finally {
        if (url) URL.revokeObjectURL(url);
      }
    }
    if (!tapped && ctx.createScriptProcessor) {
      const proc = ctx.createScriptProcessor(4096, 1, 1);
      proc.onaudioprocess = (e) => onAudio(new Float32Array(e.inputBuffer.getChannelData(0)));
      const sink = ctx.createGain();
      sink.gain.value = 0;
      source.connect(proc);
      proc.connect(sink).connect(ctx.destination);
      tapped = true;
    }
    if (!tapped) {
      this._fallbackToBrowser('audio');
      return;
    }
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});
  }

  _onSamples(samples) {
    const out = this._resampler.process(samples);
    let i = 0;
    while (i < out.length) {
      const take = Math.min(CA_STT_FRAME - this._frameFill, out.length - i);
      this._frameBuf.set(out.subarray(i, i + take), this._frameFill);
      this._frameFill += take;
      i += take;
      if (this._frameFill === CA_STT_FRAME) {
        this._onFrame(this._frameBuf.slice(0));
        this._frameFill = 0;
      }
    }
  }

  _onFrame(frame) {
    if (this._muted) return;
    for (const ev of this._vad.feed(frame)) {
      if (ev.type === 'start') {
        const seg = new CaSttSegment(this, ++this._seq);
        this._segments.add(seg);
        this._current = seg;
        seg.open(this._getHass(), this._info && this._info.language);
        for (const f of ev.frames) seg.push(caFloatToPcm16([f]));
        if (!this._hideOutput) this._setLive(this._speaker, '🎙️ …');
        this._setStatus('speaking', caT('Hört zu …'));
      } else if (ev.type === 'frame') {
        if (this._current) this._current.push(caFloatToPcm16([ev.frame]));
      } else if (ev.type === 'end') {
        if (this._current) this._current.end();
        this._current = null;
        this._setStatus('listening', caT('Untertitel aktiv'));
      }
    }
  }

  // Results arrive per sentence; show them in the order they were spoken
  _segmentResult(seg, text) {
    this._failures = 0;
    this._results.set(seg.seq, text);
    this._drainResults();
  }

  _segmentFailed(seg, code) {
    this._results.set(seg.seq, '');
    this._drainResults();
    if (code === 'too_many_streams') return;
    this._failures += 1;
    console.warn('[ChatAssistant] Speech-to-text error:', code);
    if (code === 'no_engine' || code === 'unsupported_language' || code === 'unsupported_format'
        || code === 'unknown_command' || this._failures >= 3) {
      this._info = null;
      this._fallbackToBrowser(code);
    } else {
      this._setStatus('error', caT('Spracherkennung hakt …'));
    }
  }

  _drainResults() {
    while (this._results.has(this._nextOut)) {
      const text = (this._results.get(this._nextOut) || '').trim();
      this._results.delete(this._nextOut);
      for (const seg of this._segments) if (seg.seq === this._nextOut) this._segments.delete(seg);
      this._nextOut += 1;
      if (text) {
        this._commit(this._speaker, text);
        this._onLocal(text, true);
      }
    }
    const stillOpen = [...this._segments].some((s) => !s.done && s !== this._current);
    if (!stillOpen && !this._current && !this._hideOutput) this._dropLive(this._speaker);
    this._onChange();
  }

  _fallbackToBrowser(reason) {
    if (!this._running) return;
    for (const seg of this._segments) seg.abort();
    this._segments.clear();
    this._results.clear();
    this._current = null;
    if (this._ctx) {
      try { this._ctx.close(); } catch (err) { /* ignore */ }
      this._ctx = null;
    }
    if (!this._hideOutput) this._dropLive(this._speaker);
    if (!this._requireHa && !this._haOnly && (window.SpeechRecognition || window.webkitSpeechRecognition)) {
      this.mode = 'browser';
      this._setStatus('listening', caT('Untertitel: Browser-Spracherkennung'));
      if (!this._muted) this._startBrowser();
    } else {
      this.mode = 'off';
      this._setStatus('unavailable', caT('Untertitel nicht verfügbar ({0})', reason));
    }
  }

  // ---- Browser speech recognition ----------------------------------------

  _startBrowser() {
    const SpeechRecClass = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecClass || this._muted || this._recognition) return;
    let rec;
    try {
      rec = new SpeechRecClass();
    } catch (err) {
      this._setStatus('unavailable', caT('Untertitel nicht verfügbar'));
      return;
    }
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = this._language();
    let errors = 0;
    rec.onresult = (event) => {
      errors = 0;
      let finalText = '';
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        const r = event.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interim += r[0].transcript;
      }
      finalText = finalText.trim();
      interim = interim.trim();
      if (finalText) {
        this._commit(this._speaker, finalText);
        this._onLocal(finalText, true);
        if (this._interimTimer) { clearTimeout(this._interimTimer); this._interimTimer = null; }
      }
      if (interim) {
        if (!this._hideOutput) this._setLive(this._speaker, interim);
        this._sendInterim(interim);
      }
      this._onChange();
    };
    rec.onerror = (e) => {
      errors += 1;
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed' || e.error === 'language-not-supported') {
        this._recognition = null;
        this._setStatus('unavailable', e.error === 'language-not-supported'
          ? caT('Sprache vom Browser nicht unterstützt') : caT('Browser erlaubt keine Spracherkennung'));
      } else if (e.error !== 'no-speech' && e.error !== 'aborted') {
        console.warn('[ChatAssistant] Speech event:', e.error);
      }
    };
    rec.onend = () => {
      if (this._recognition !== rec || !this._running || this._muted) return;
      // Chrome ends after silence or network hiccups: restart, slower after errors
      setTimeout(() => {
        if (this._recognition !== rec) return;
        try { rec.start(); } catch (err) { /* already running */ }
      }, Math.min(5000, 250 * 2 ** Math.min(errors, 4)));
    };
    this._recognition = rec;
    try {
      rec.start();
    } catch (err) {
      this._recognition = null;
      console.warn('[ChatAssistant] Speech error:', err);
    }
  }

  // Interim words reach the partner at most every 400 ms
  _sendInterim(text) {
    this._pendingInterim = text;
    if (this._interimTimer) return;
    const wait = Math.max(0, 400 - (Date.now() - this._lastInterimSent));
    this._interimTimer = setTimeout(() => {
      this._interimTimer = null;
      if (!this._running || !this._pendingInterim) return;
      this._lastInterimSent = Date.now();
      this._onLocal(this._pendingInterim, false);
      this._pendingInterim = '';
    }, wait);
  }

  // ---- subtitle lines ----------------------------------------------------

  // Peer text: interim updates replace the live line of that speaker
  addSubtitle(sender, text, isFinal = true) {
    const clean = String(text || '').trim();
    if (!clean) return;
    if (isFinal) this._commit(sender, clean);
    else this._setLive(sender, clean);
  }

  _setLive(sender, text) {
    const line = this._lines.find((l) => l.sender === sender && !l.final);
    if (line) {
      line.text = text;
      line.ts = Date.now();
    } else {
      this._lines.push({ sender, text, final: false, ts: Date.now() });
    }
    this._trim();
  }

  _dropLive(sender) {
    this._lines = this._lines.filter((l) => l.final || l.sender !== sender);
  }

  _commit(sender, text) {
    this._log.push({ sender, text, time: Date.now() / 1000 });
    if (this._log.length > 2000) this._log.shift();
    const line = this._lines.find((l) => l.sender === sender && !l.final);
    if (line) {
      line.text = text;
      line.final = true;
      line.ts = Date.now();
      // Keep the order of speaking: move the finished line behind older ones
      this._lines = this._lines.filter((l) => l !== line);
      const firstLive = this._lines.findIndex((l) => !l.final);
      if (firstLive === -1) this._lines.push(line);
      else this._lines.splice(firstLive, 0, line);
    } else {
      const firstLive = this._lines.findIndex((l) => !l.final);
      const entry = { sender, text, final: true, ts: Date.now() };
      if (firstLive === -1) this._lines.push(entry);
      else this._lines.splice(firstLive, 0, entry);
    }
    this._trim();
  }

  clearLog() {
    this._log = [];
  }

  get log() {
    return this._log.slice();
  }

  _trim() {
    const live = this._lines.filter((l) => !l.final);
    const finals = this._lines.filter((l) => l.final).slice(-Math.max(1, 4 - live.length));
    this._lines = this._lines.filter((l) => !l.final || finals.includes(l));
  }

  // Finished lines fade out after 15 s of quiet; live lines after 8 s
  _expire() {
    const now = Date.now();
    const before = this._lines.length;
    this._lines = this._lines.filter((l) => now - l.ts < (l.final ? 15000 : 8000));
    if (this._lines.length !== before) this._onChange();
  }

  _setStatus(status, text) {
    this.status = status;
    this.statusText = text || '';
    this._statusAt = Date.now();
    this._onChange();
  }

  renderSubtitles(container) {
    if (!container) return;
    const showStatus = this.statusText && (
      ['error', 'unavailable', 'muted'].includes(this.status) || Date.now() - (this._statusAt || 0) < 4000);
    const status = showStatus
      ? `<div class="transcript-status ${this.status}"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${this._escape(this.statusText)}</div>` : '';
    container.innerHTML = status + this._lines.map((t) => `
      <div class="transcript-line ${t.sender === 'Ich' ? 'me' : 'peer'}${t.final ? '' : ' live'}">
        <span class="transcript-sender">${this._escape(t.sender)}:</span>
        <span class="transcript-text">${this._escape(t.text)}</span>
      </div>
    `).join('');
    if (showStatus && !['error', 'unavailable', 'muted'].includes(this.status)) {
      clearTimeout(this._statusTimer);
      this._statusTimer = setTimeout(() => this._onChange(), 4100);
    }
  }

  _escape(str) {
    return caEscape(str);
  }
}

// Festnetz phone calls have a client-side WebRTC leg with separate local and
// remote audio tracks. This coordinator records only STT text; no audio is
// persisted and no subtitles are rendered.
class CaPhoneTranscriber {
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

// ==========================================
// 6. ChatOverlay Module
// ==========================================
class ChatOverlay {
  constructor() {
    this._threads = new Map();
    this._activeThread = 'default';
    this._unread = new Map();
    this._messages = [];
  }

  _threadMessages(threadId = this._activeThread) {
    const key = String(threadId || 'default');
    if (!this._threads.has(key)) this._threads.set(key, []);
    return this._threads.get(key);
  }

  activate(threadId) {
    const key = String(threadId || 'default');
    this._activeThread = key;
    this._messages = this._threadMessages(key);
    this._unread.set(key, 0);
    return this._messages;
  }

  unread(threadId = this._activeThread) {
    return Number(this._unread.get(String(threadId || 'default')) || 0);
  }

  unreadTotal() {
    return [...this._unread.values()].reduce((sum, value) => sum + Number(value || 0), 0);
  }

  markUnread(threadId) {
    const key = String(threadId || 'default');
    this._unread.set(key, this.unread(key) + 1);
  }

  addMessage(senderName, text, image, isMe, platform = 'intercom', media = null, threadId = this._activeThread, extra = {}) {
    this._seq = (this._seq || 0) + 1;
    const message = {
      key: this._seq,
      senderName,
      text,
      image,
      media,
      isMe,
      platform,
      // Chat extras (v2.50.0): id for reactions, how it was written
      mid: extra.mid || null,
      via: extra.via || null,
      reactions: {},
      // Context menu (v2.51.0)
      reply: extra.reply || null,
      fwd: Boolean(extra.fwd),
      secure: Boolean(extra.secure),
      // Who sent it (station id) – only they may edit or delete it (v2.52.0)
      from: extra.from || null,
      edited: false,
      deleted: false,
      ts: Date.now(),
      failed: false,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    const key = String(threadId || 'default');
    const messages = this._threadMessages(key);
    messages.push(message);
    if (!isMe && key !== this._activeThread) {
      this._unread.set(key, this.unread(key) + 1);
    }
    if (key === this._activeThread) this._messages = messages;
    return message;
  }

  /** Set or remove (emoji '') the reaction of one person; true if the message is known. */
  applyReaction(threadId, mid, who, emoji) {
    const message = this._threadMessages(threadId).find((m) => m.mid === mid);
    if (!message) return false;
    if (emoji) message.reactions[who] = emoji;
    else delete message.reactions[who];
    return true;
  }

  /** Edit by the original sender ('me' for our own); true if applied. */
  applyEdit(threadId, mid, who, text) {
    const m = this._threadMessages(threadId).find((x) => x.mid === mid);
    if (!m || m.deleted || !m.text) return false;
    if (who === 'me' ? !m.isMe : (m.isMe || m.from !== who)) return false;
    m.text = text;
    m.edited = true;
    return true;
  }

  /** "Für alle löschen" by the original sender. */
  applyDelete(threadId, mid, who) {
    const m = this._threadMessages(threadId).find((x) => x.mid === mid);
    if (!m || m.deleted) return false;
    if (who === 'me' ? !m.isMe : (m.isMe || m.from !== who)) return false;
    if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    Object.assign(m, { deleted: true, text: null, image: null, media: null, reply: null, reactions: {} });
    const key = String(threadId || 'default');
    if (this._pins && this._pins.get(key) === mid) this._pins.delete(key);
    return true;
  }

  setPin(threadId, mid) {
    if (!this._pins) this._pins = new Map();
    const key = String(threadId || 'default');
    if (mid) this._pins.set(key, mid);
    else this._pins.delete(key);
  }

  pinned(threadId = this._activeThread) {
    return this._pins ? this._pins.get(String(threadId || 'default')) || null : null;
  }

  /** "Löschen für mich": removes the message from this device only. */
  deleteMessage(threadId, key) {
    const messages = this._threadMessages(threadId);
    const i = messages.findIndex((m) => m.key === key);
    if (i < 0) return false;
    const [m] = messages.splice(i, 1);
    if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    return true;
  }

  _menuHtml(m) {
    const canReact = Boolean(m.mid && !m.failed && !m.deleted && this.onReact);
    const mine = m.reactions ? m.reactions.me : '';
    const src = m.media && m.media.src && (m.media.src.startsWith('blob:') || m.media.src.startsWith('/api/chatassistant/call_media/')) ? m.media.src : '';
    const img = caSafeImageSrc(m.image);
    const acts = [];
    const age = Date.now() - (m.ts || 0);
    const live = Boolean(m.mid && !m.deleted && !m.failed);
    if (!m.deleted && this.canReply && this.canReply()) acts.push(['reply', 'mdi:reply-outline', caT('Antworten')]);
    if (m.text) acts.push(['copy', 'mdi:content-copy', caT('Kopieren')]);
    if (m.text || img || src) acts.push(['forward', 'mdi:share-outline', caT('Weiterleiten')]);
    if (img || src) acts.push(['save', 'mdi:download-outline', caT('Speichern')]);
    if (live && m.isMe && m.text && age < CA_EDIT_WINDOW_MS) acts.push(['edit', 'mdi:pencil-outline', caT('Bearbeiten')]);
    if (live) {
      const isPinned = this.pinned() === m.mid;
      acts.push([isPinned ? 'unpin' : 'pin', isPinned ? 'mdi:pin-off-outline' : 'mdi:pin-outline', isPinned ? caT('Loslösen') : caT('Anheften')]);
    }
    if (!m.deleted && this.extraActs) acts.push(...this.extraActs(m));
    acts.push(['info', 'mdi:information-outline', caT('Info')]);
    if (live && m.isMe && age < CA_UNSEND_WINDOW_MS) acts.push(['unsend', 'mdi:delete-forever-outline', caT('Für alle löschen')]);
    acts.push(['delete', 'mdi:delete-outline', caT('Löschen für mich')]);
    return `${canReact ? `<div class="chat-menu-reacts" role="toolbar" aria-label="${caT('Reaktion wählen')}">${CA_REACTIONS.map((e) => `<button type="button" data-react-mid="${this._escape(m.mid)}" data-emoji="${e}" class="${e === mine ? 'mine' : ''}" aria-label="${e}">${e}</button>`).join('')}</div>` : ''}
      <div class="chat-menu-acts" role="menu">${acts.map(([act, icon, label]) => `<button type="button" role="menuitem" data-menu-act="${act}" class="${act === 'delete' || act === 'unsend' ? 'danger' : ''}"><ha-icon icon="${icon}"></ha-icon><span>${label}</span></button>`).join('')}</div>`;
  }

  _openMenu(listElement, bubble) {
    const old = listElement.querySelector('.chat-menu');
    const key = Number(bubble.dataset.key);
    if (old) {
      old.remove();
      if (Number(old.dataset.key) === key) return;
    }
    const message = this._messages.find((m) => m.key === key);
    if (!message) return;
    const menu = document.createElement('div');
    menu.className = `chat-menu ${bubble.classList.contains('outgoing') ? 'outgoing' : 'incoming'}`;
    menu.dataset.key = String(key);
    menu.innerHTML = this._menuHtml(message);
    bubble.insertAdjacentElement('afterend', menu);
    const rect = menu.getBoundingClientRect();
    const box = listElement.getBoundingClientRect();
    if (rect.bottom > box.bottom) listElement.scrollTop += rect.bottom - box.bottom + 8;
    const first = menu.querySelector('button');
    if (first) first.focus({ preventScroll: true });
  }

  _reactionsHtml(m) {
    const counts = new Map();
    Object.values(m.reactions || {}).forEach((e) => counts.set(e, (counts.get(e) || 0) + 1));
    if (!counts.size) return '';
    const mine = (m.reactions || {}).me;
    return `<div class="chat-reactions">${[...counts.entries()].map(([e, n]) => `<button type="button" class="chat-reaction${e === mine ? ' mine' : ''}" data-react-mid="${this._escape(m.mid)}" data-emoji="${this._escape(e)}" title="${e === mine ? caT('Deine Reaktion – antippen zum Entfernen') : caT('Reaktion')}" aria-label="${this._escape(e)} ${n}">${this._escape(e)}${n > 1 ? ` <span>${n}</span>` : ''}</button>`).join('')}</div>`;
  }

  _viaHtml(m) {
    if (m.via === 'voice' && m.text) return ` <ha-icon class="ca-i chat-via" icon="mdi:microphone" title="${caT('Gesprochen (diktiert)')}"></ha-icon>`;
    if (m.via === 'typed' && m.text) return ` <ha-icon class="ca-i chat-via" icon="mdi:keyboard-outline" title="${caT('Geschrieben')}"></ha-icon>`;
    if (m.via === 'camera') return ` <ha-icon class="ca-i chat-via" icon="mdi:camera" title="${caT('Live-Kamerabild')}"></ha-icon>`;
    return '';
  }

  clear(threadId = this._activeThread) {
    const key = String(threadId || 'default');
    const messages = this._threadMessages(key);
    messages.forEach((m) => {
      if (m.media && m.media.src && m.media.src.startsWith('blob:')) URL.revokeObjectURL(m.media.src);
    });
    messages.length = 0;
    this._unread.set(key, 0);
    if (key === this._activeThread) this._messages = messages;
  }

  // Video / voice message bubble (v2.12.0). Only our own blob: URLs and
  // signed call-media paths are ever used as a source.
  _mediaHtml(m) {
    const md = m.media;
    const src = md.src && (md.src.startsWith('blob:') || md.src.startsWith('/api/chatassistant/call_media/')) ? md.src : '';
    const label = md.kind === 'video' ? '🎬 Video' : (md.kind === 'voice' ? caT('🎤 Sprachnachricht') : '🎵 Audio');
    const dur = md.duration ? ` · ${Math.floor(md.duration / 60)}:${String(Math.round(md.duration % 60)).padStart(2, '0')}` : '';
    const meta = `<div class="chat-media-meta">${label}${dur}${md.size ? ` · ${caMsgSize(md.size)}` : ''}</div>`;
    if (md.error) return `${meta}<div class="chat-media-note">${caT('Nicht mehr verfügbar')}</div>`;
    if (!src) return `${meta}<div class="chat-media-note">${m.isMe ? caT('Wird gesendet …') : caT('Wird geladen …')}</div>`;
    const name = md.name || (md.kind === 'video' ? 'video' : 'sprachnachricht');
    const player = md.kind === 'video'
      ? `<video class="chat-video" data-key="${m.key}" controls playsinline preload="metadata" src="${this._escape(src)}"></video>`
      : `<audio class="chat-audio" data-key="${m.key}" controls preload="metadata" src="${this._escape(src)}"></audio>`;
    return `${meta}${player}<a class="chat-dl" href="${this._escape(src)}" download="${this._escape(name)}">${caT('Herunterladen')}</a>`;
  }

  renderMessages(listElement) {
    if (!listElement) return;
    // Re-rendering replaces the players: keep a running one going (v2.12.0)
    const playing = new Map();
    listElement.querySelectorAll('audio[data-key], video[data-key]').forEach((el) => {
      if (el.currentTime > 0) playing.set(el.dataset.key, { t: el.currentTime, on: !el.paused });
    });
    if (!this._messages.length) {
      listElement.innerHTML = `<div class="chat-empty">${caT('Noch keine Nachrichten. Schreib etwas oder schick ein Foto, Video oder eine Sprachnachricht.')}</div>`;
      return;
    }
    const pinMid = this.pinned();
    const pinMsg = pinMid ? this._messages.find((x) => x.mid === pinMid && !x.deleted) : null;
    const pinBar = pinMsg
      ? `<div class="chat-pinned" data-jump="${this._escape(pinMid)}" role="button" tabindex="0" title="${caT('Zur angehefteten Nachricht')}"><ha-icon class="ca-i" icon="mdi:pin"></ha-icon><span><b>${this._escape(pinMsg.isMe ? 'Du' : pinMsg.senderName)}</b> ${this._escape(caMessagePreview(pinMsg))}</span></div>`
      : '';
    listElement.innerHTML = pinBar + this._messages.map((m) => {
      let badge = '';
      if (m.platform === 'telegram') {
        badge = '<span class="ca-msg-badge ca-badge-telegram"><ha-icon class="ca-i" icon="mdi:send-circle-outline"></ha-icon> Telegram</span>';
      } else if (m.platform === 'whatsapp') {
        badge = `<span class="ca-msg-badge ca-badge-whatsapp"><ha-icon class="ca-i" icon="mdi:whatsapp"></ha-icon> WhatsApp</span>`;
      } else if (m.platform === 'signal') {
        badge = '<span class="ca-msg-badge ca-badge-signal"><ha-icon class="ca-i" icon="mdi:message-lock-outline"></ha-icon> Signal</span>';
      } else if (m.platform === 'system') {
        badge = '<span class="ca-msg-badge ca-badge-system"><ha-icon class="ca-i" icon="mdi:home-assistant"></ha-icon> System</span>';
      }
      const hasMenu = Boolean(this.onAction);
      const quote = m.reply
        ? `<div class="chat-quote"${m.reply.mid ? ` data-jump="${this._escape(m.reply.mid)}" role="button" tabindex="0" title="Zur Nachricht springen"` : ''}><b>${this._escape(m.reply.name || '')}</b><span>${this._escape(m.reply.text || '')}</span></div>`
        : '';
      return `
        <div class="chat-bubble ${m.isMe ? 'outgoing' : 'incoming'}${hasMenu ? ' can-react' : ''}" data-key="${m.key}"${m.mid ? ` data-mid="${this._escape(m.mid)}"` : ''}>
          ${hasMenu ? `<button type="button" class="chat-react-btn" data-menu-open="${m.key}" title="${caT('Reagieren, antworten, kopieren …')}" aria-label="${caT('Nachrichtenmenü')}" aria-haspopup="menu"><ha-icon icon="mdi:chevron-down"></ha-icon></button>` : ''}
          ${m.fwd ? `<div class="chat-fwd"><ha-icon class="ca-i" icon="mdi:share"></ha-icon> ${caT('Weitergeleitet')}</div>` : ''}
          <div class="chat-sender">
            ${badge}
            ${this._escape(m.senderName)} • ${m.time}${this._viaHtml(m)}${m.edited && !m.deleted ? ' · <i>bearbeitet</i>' : ''}
          </div>
          ${m.deleted ? `<div class="chat-text chat-deleted"><ha-icon class="ca-i" icon="mdi:cancel"></ha-icon> ${m.isMe ? caT('Du hast diese Nachricht gelöscht') : caT('Diese Nachricht wurde gelöscht')}</div>` : ''}
          ${quote}
          ${m.text ? `<div class="chat-text">${this._escape(m.text)}</div>` : ''}
          ${caSafeImageSrc(m.image) ? `<img class="chat-img" src="${caSafeImageSrc(m.image)}" alt="${caT('Foto von {0} – antippen zum Vergrößern', this._escape(m.senderName))}" role="button" tabindex="0" />` : ''}
          ${m.media ? this._mediaHtml(m) : ''}
          ${m.failed ? `<div class="chat-failed">${caT('Nicht zugestellt')}</div>` : ''}
          ${this._reactionsHtml(m)}
        </div>
      `;
    }).join('');
    playing.forEach((state, key) => {
      const el = listElement.querySelector(`[data-key="${key}"]`);
      if (!el) return;
      el.currentTime = state.t;
      if (state.on) el.play().catch(() => {});
    });
    listElement.scrollTop = listElement.scrollHeight;
    // Photos get their height only once loaded: scroll again then (v2.11.42)
    listElement.querySelectorAll('img.chat-img').forEach((img) => {
      if (!img.complete) {
        img.addEventListener('load', () => { listElement.scrollTop = listElement.scrollHeight; }, { once: true });
      }
    });
    if (!listElement._caReactBound) {
      // Message menu like WhatsApp (v2.51.0): long press, right click or the
      // small arrow; reactions on top, actions below
      listElement._caReactBound = true;
      let press = null;
      const cancelPress = () => { if (press) { clearTimeout(press.timer); press = null; } };
      listElement.addEventListener('pointerdown', (ev) => {
        if (ev.pointerType === 'mouse' || !this.onAction) return;
        const bubble = ev.target.closest && ev.target.closest('.chat-bubble[data-key]');
        if (!bubble || ev.target.closest('audio, video, a, button')) return;
        cancelPress();
        press = {
          x: ev.clientX,
          y: ev.clientY,
          timer: setTimeout(() => {
            press = null;
            listElement._caSuppressClick = Date.now();
            if (navigator.vibrate) navigator.vibrate(15);
            this._openMenu(listElement, bubble);
          }, CA_LONG_PRESS_MS),
        };
      });
      listElement.addEventListener('pointermove', (ev) => {
        if (press && Math.hypot(ev.clientX - press.x, ev.clientY - press.y) > 10) cancelPress();
      });
      ['pointerup', 'pointercancel', 'pointerleave'].forEach((type) => listElement.addEventListener(type, cancelPress));
      listElement.addEventListener('contextmenu', (ev) => {
        const bubble = ev.target.closest && ev.target.closest('.chat-bubble[data-key]');
        if (!bubble || !this.onAction || ev.target.closest('audio, video, a')) return;
        ev.preventDefault();
        cancelPress();
        // iOS fires contextmenu after our own long press: do not toggle it shut
        if (listElement._caSuppressClick && Date.now() - listElement._caSuppressClick < 800) return;
        this._openMenu(listElement, bubble);
      });
      listElement.addEventListener('click', (ev) => {
        const t = ev.target;
        if (listElement._caSuppressClick && Date.now() - listElement._caSuppressClick < 600 && !(t.closest && t.closest('.chat-menu'))) {
          ev.stopPropagation();
          ev.preventDefault();
          return;
        }
        const old = listElement.querySelector('.chat-menu');
        const openBtn = t.closest && t.closest('[data-menu-open]');
        if (openBtn) {
          ev.stopPropagation();
          this._openMenu(listElement, openBtn.closest('.chat-bubble'));
          return;
        }
        const jump = t.closest && t.closest('[data-jump]');
        if (jump) {
          const target = listElement.querySelector(`.chat-bubble[data-mid="${CSS.escape(jump.dataset.jump)}"]`);
          if (target) {
            target.scrollIntoView({ block: 'center', behavior: 'smooth' });
            target.classList.add('flash');
            setTimeout(() => target.classList.remove('flash'), 1200);
          }
          return;
        }
        const pick = t.closest && t.closest('[data-react-mid]');
        if (pick && this.onReact) {
          ev.stopPropagation();
          const mid = pick.dataset.reactMid;
          const message = this._messages.find((m) => m.mid === mid);
          const mine = message && message.reactions ? message.reactions.me : '';
          const emoji = pick.dataset.emoji === mine ? '' : pick.dataset.emoji;
          if (old) old.remove();
          this.onReact(mid, emoji);
          return;
        }
        const act = t.closest && t.closest('[data-menu-act]');
        if (act && old) {
          ev.stopPropagation();
          const message = this._messages.find((m) => m.key === Number(old.dataset.key));
          old.remove();
          if (message && this.onAction) this.onAction(act.dataset.menuAct, message);
          return;
        }
        if (old && !(t.closest && t.closest('.chat-menu'))) old.remove();
      });
      listElement.addEventListener('keydown', (ev) => {
        if (ev.key === 'Escape') {
          const old = listElement.querySelector('.chat-menu');
          if (old) old.remove();
        }
      });
    }
    if (!listElement._caZoomBound) {
      listElement._caZoomBound = true;
      const zoom = (ev) => {
        const img = ev.target.closest && ev.target.closest('img.chat-img');
        if (!img) return;
        if (ev.type === 'keydown' && ev.key !== 'Enter' && ev.key !== ' ') return;
        ev.preventDefault();
        caDialog(listElement.getRootNode(), { title: caT('Foto'), image: img.getAttribute('src'), confirmText: caT('Schließen'), cancelText: '' });
      };
      listElement.addEventListener('click', zoom);
      listElement.addEventListener('keydown', zoom);
    }
  }

  captureSnapshot(videoElement) {
    if (!videoElement) return null;
    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth || 640;
    canvas.height = videoElement.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.85);
  }

  _escape(str) {
    return caEscape(str);
  }
}

// ==========================================
// 7. ChatAssistantCard (Main Lovelace Element)
// ==========================================
// ==========================================
// Landline through the app "Telefon (ChatAssistant)" (v2.32.0)
// ==========================================
const CA_JSSIP_URL = '/chatassistant_card/jssip.min.js';
const CA_PHONE_NUMBER_RE = /^[0-9+*#]{1,32}$/;
const CA_PHONE_ICE_WAIT_MS = 1500;
const CA_PHONE_RETRY_MS = [3000, 10000, 30000, 60000];

function caLoadJsSip(version) {
  if (window.JsSIP) return Promise.resolve(window.JsSIP);
  if (!window.__caJsSipLoading) {
    window.__caJsSipLoading = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = `${CA_JSSIP_URL}?v=${encodeURIComponent(version || '')}`;
      script.async = true;
      script.onload = () => (window.JsSIP ? resolve(window.JsSIP) : reject(new Error('JsSIP missing')));
      script.onerror = () => { window.__caJsSipLoading = null; reject(new Error('JsSIP not loaded')); };
      document.head.appendChild(script);
    });
  }
  return window.__caJsSipLoading;
}

function caLoadWebRtcCamera() {
  if (customElements.get('webrtc-camera')) return Promise.resolve();
  if (window.__caWebRtcLoading) return window.__caWebRtcLoading;
  window.__caWebRtcLoading = new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-ca-webrtc]');
    if (existing) {
      existing.addEventListener('load', resolve, { once: true });
      existing.addEventListener('error', reject, { once: true });
      return;
    }
    const script = document.createElement('script');
    script.type = 'module';
    script.dataset.caWebrtc = '1';
    script.src = '/webrtc/webrtc-camera.js';
    script.onload = () => (customElements.get('webrtc-camera') ? resolve() : reject(new Error('WebRTC player missing')));
    script.onerror = () => {
      window.__caWebRtcLoading = null;
      script.remove();
      reject(new Error('WebRTC player not loaded'));
    };
    document.head.appendChild(script);
  });
  return window.__caWebRtcLoading;
}

/** Clean what the user typed: digits, +, *, #; spaces, dashes, slashes go. */
function caPhoneNumber(value) {
  return String(value || '').replace(/[\s\-/().]/g, '');
}

/** Number in national digits for phone book matching, as phonebook.py does (v2.33.0). */
function caPhoneKey(value, country = '49') {
  const text = String(value || '').trim();
  let digits = text.replace(/\D/g, '');
  if (text.startsWith('+')) digits = `00${digits}`;
  if (digits.startsWith(`00${country}`)) digits = `0${digits.slice(2 + country.length)}`;
  return digits;
}

/**
 * One SIP registration of this card at the Asterisk app, tunnelled through
 * Home Assistant. Holds at most one call. Events go to the callbacks:
 * onState(status) and onCall(call | null), call = { direction, number, name,
 * state: 'ringing' | 'calling' | 'active', started, answered, muted }.
 */
class CaPhoneClient {
  constructor(hass, { onState, onCall, onRemoteStream, shouldAcceptTransfer }) {
    this._hass = hass;
    this._onState = onState;
    this._onCall = onCall;
    this._onRemoteStream = onRemoteStream;
    this._shouldAcceptTransfer = shouldAcceptTransfer || null;
    this._ua = null;
    this._session = null;
    this._remoteStream = null;
    this.call = null;
    this.config = null;
    this.registered = false;
    this._stopped = false;
    this._retry = 0;
    this._retryTimer = null;
  }

  set hass(hass) { this._hass = hass; }

  async start(version) {
    this._version = version;
    this._stopped = false;
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    this._watch();
    let config;
    this._starting = true;
    try {
      config = await this._hass.callWS({ type: 'chatassistant/phone/config' });
    } catch (err) {
      // Older backend: no landline, stop asking. No connection: _watch() tries again
      if (err && err.code === 'unknown_command') this.config = { enabled: false };
      return;
    } finally {
      this._starting = false;
    }
    this.config = config;
    this._onState();
    if (!config || !config.enabled || !config.ws_path || this._stopped) return;
    let JsSIP;
    try {
      JsSIP = await caLoadJsSip(version);
    } catch (err) {
      console.warn('[ChatAssistant] Telefon:', err);
      return;
    }
    if (this._stopped) return;
    const base = new URL(config.ws_path, window.location.href);
    base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new JsSIP.WebSocketInterface(base.href);
    // The signed path is short-lived: JsSIP must not reconnect with it
    socket.via_transport = 'WSS';
    const ua = new JsSIP.UA({
      sockets: [socket],
      uri: config.uri,
      authorization_user: config.user,
      password: config.password,
      register: true,
      register_expires: 300,
      session_timers: false,
      // JsSIP must never reconnect on its own: it would reuse the expired
      // signed path (401 in a loop, v2.33.1). _restartLater() fetches a new one.
      connection_recovery_min_interval: 86400,
      connection_recovery_max_interval: 86400,
      user_agent: 'ChatAssistant',
    });
    this._ua = ua;
    ua.on('registered', () => { this._retry = 0; this.registered = true; this._onState(); });
    ua.on('unregistered', () => { this.registered = false; this._onState(); });
    ua.on('registrationFailed', () => { this.registered = false; this._onState(); this._restartLater(); });
    ua.on('disconnected', () => { this.registered = false; this._onState(); this._restartLater(); });
    ua.on('newRTCSession', (ev) => this._newSession(ev));
    ua.start();
  }

  /**
   * Back in the foreground (iOS app, sleeping tablet) or every minute: not
   * registered and nothing pending -> log in again with a fresh path (v2.33.1).
   */
  _watch() {
    if (this._watchTimer) return;
    const check = () => {
      if (this._stopped || this._session || this.registered || this._starting) return;
      if (this._retryTimer && document.visibilityState !== 'visible') return;
      if (this.config && !this.config.enabled) return;
      clearTimeout(this._retryTimer);
      this._retryTimer = null;
      this._retry = 0;
      const ua = this._ua;
      this._ua = null;
      if (ua) { try { ua.stop(); } catch (_err) { /* gone */ } try { if (ua._transport) ua._transport.disconnect(); } catch (_err) { /* gone */ } }
      this.start(this._version);
    };
    this._onVisible = () => { if (document.visibilityState === 'visible') setTimeout(check, 1500); };
    document.addEventListener('visibilitychange', this._onVisible);
    window.addEventListener('online', this._onVisible);
    this._watchTimer = setInterval(check, 60000);
  }

  stop() {
    this._stopped = true;
    clearInterval(this._watchTimer);
    this._watchTimer = null;
    if (this._onVisible) {
      document.removeEventListener('visibilitychange', this._onVisible);
      window.removeEventListener('online', this._onVisible);
      this._onVisible = null;
    }
    clearTimeout(this._retryTimer);
    this.hangup();
    if (this._ua) {
      try { this._ua.stop(); } catch (_err) { /* already down */ }
      this._ua = null;
    }
    this.registered = false;
  }

  /** Signed path expired or the app restarted: new config, new UA. */
  _restartLater() {
    if (this._stopped || this._retryTimer) return;
    if (this._session) return; // never during a call; _watch() picks it up afterwards
    const ua = this._ua;
    this._ua = null;
    if (ua) {
      try { ua.stop(); } catch (_err) { /* gone */ }
      // stop() waits for the un-REGISTER, which cannot leave anymore: close now
      try { if (ua._transport) ua._transport.disconnect(); } catch (_err) { /* gone */ }
    }
    const wait = CA_PHONE_RETRY_MS[Math.min(this._retry, CA_PHONE_RETRY_MS.length - 1)];
    this._retry += 1;
    this._retryTimer = setTimeout(() => { this._retryTimer = null; this.start(this._version); }, wait);
  }

  _pcConfig() {
    const servers = (this.config && Array.isArray(this.config.ice_servers)) ? this.config.ice_servers : [];
    return { iceServers: servers, rtcpMuxPolicy: 'require' };
  }

  _options() {
    return {
      mediaConstraints: { audio: true, video: false },
      pcConfig: this._pcConfig(),
      rtcOfferConstraints: { offerToReceiveAudio: true, offerToReceiveVideo: false },
    };
  }

  _newSession(ev) {
    const session = ev.session;
    const remote = ev.originator === 'remote';
    if (remote && this._shouldAcceptTransfer && !this._shouldAcceptTransfer(ev)) {
      // Targeted transfer meant for another station: do not ring or reject Asterisk Dial
      return;
    }
    if (this._session) {
      // Already on the phone: busy
      if (remote) session.terminate({ status_code: 486, reason_phrase: 'Busy Here' });
      return;
    }
    this._session = session;
    const identity = session.remote_identity || {};
    const uri = identity.uri || {};
    const raw = remote ? String(uri.user || '') : this._dialing || '';
    const number = ['anonymous', 'unknown', 's'].includes(raw.toLowerCase()) ? '' : raw;
    const display = String(identity.display_name || '');
    const incomingLine = remote && ev.request && typeof ev.request.getHeader === 'function'
      ? (ev.request.getHeader('X-CA-Line') || '')
      : '';
    this.call = {
      direction: remote ? 'in' : 'out',
      number,
      name: remote && display && display !== number && !['anonymous', 'unknown'].includes(display.toLowerCase()) ? display : '',
      line: remote ? incomingLine : (this._dialingLine || ''),
      state: remote ? 'ringing' : 'calling',
      started: Date.now(),
      answered: null,
      muted: false,
      held: false,
      remoteHeld: false,
    };
    // Wait for srflx/relay candidates briefly, or timeout to keep local calls snappy (v2.42.0)
    const hasTurn = Boolean(this.config && Array.isArray(this.config.ice_servers) && this.config.ice_servers.some((s) => JSON.stringify(s.urls || '').includes('turn')));
    session.on('icecandidate', (e) => {
      if (!this._iceTimer) this._iceTimer = setTimeout(() => { this._iceTimer = null; e.ready(); }, hasTurn ? Math.max(CA_PHONE_ICE_WAIT_MS, 900) : CA_PHONE_ICE_WAIT_MS);
      const t = e.candidate && e.candidate.type;
      if (t === 'relay' || (!hasTurn && t === 'srflx')) { clearTimeout(this._iceTimer); this._iceTimer = null; e.ready(); }
    });
    session.on('peerconnection', (e) => this._watchTracks(e.peerconnection));
    if (session.connection) this._watchTracks(session.connection);
    session.on('accepted', () => { this.call.state = 'active'; this.call.answered = Date.now(); this._onCall(this.call); });
    session.on('confirmed', () => { if (this.call && this.call.state !== 'active') { this.call.state = 'active'; this.call.answered = Date.now(); this._onCall(this.call); } });
    session.on('hold', (e) => {
      if (this._session !== session || !this.call) return;
      if (e && e.originator === 'remote') this.call.remoteHeld = true;
      else this.call.held = true;
      this._onCall(this.call);
    });
    session.on('unhold', (e) => {
      if (this._session !== session || !this.call) return;
      if (e && e.originator === 'remote') this.call.remoteHeld = false;
      else {
        this.call.held = false;
        if (this.call.muted) {
          try { session.mute({ audio: true }); } catch (_err) { /* ignore */ }
        }
      }
      this._onCall(this.call);
    });
    const end = (e) => {
      if (this._session !== session) return;
      const call = this.call;
      this._session = null;
      this.call = null;
      this._remoteStream = null;
      clearTimeout(this._iceTimer);
      this._iceTimer = null;
      this._onCall(null, { ...call, cause: e && e.cause, originator: e && e.originator });
    };
    session.on('ended', end);
    session.on('failed', end);
    this._onCall(this.call);
  }

  _watchTracks(pc) {
    if (!pc || pc.__caWatched) return;
    pc.__caWatched = true;
    pc.addEventListener('track', (e) => {
      const stream = (e.streams && e.streams[0]) || new MediaStream([e.track]);
      if (stream.getAudioTracks().length) this._remoteStream = stream;
      this._onRemoteStream(stream);
    });
  }

  audioStreams() {
    const pc = this._session && this._session.connection;
    const local = new MediaStream();
    if (pc && typeof pc.getSenders === 'function') {
      pc.getSenders().forEach((sender) => {
        if (sender.track && sender.track.kind === 'audio' && !local.getTracks().includes(sender.track)) {
          local.addTrack(sender.track);
        }
      });
    }
    return {
      local: local.getAudioTracks().length ? local : null,
      remote: this._remoteStream,
    };
  }

  dial(number, line = '') {
    const clean = caPhoneNumber(number);
    if (!CA_PHONE_NUMBER_RE.test(clean)) throw new Error('number');
    if (!this._ua || !this.registered) throw new Error('offline');
    if (this._session) throw new Error('busy');
    this._dialing = clean;
    this._dialingLine = line || '';
    try {
      const opts = this._options();
      if (line) opts.extraHeaders = [`X-CA-Line: ${line}`];
      this._ua.call(`sip:${clean}@${(this.config && this.config.uri || 'sip:ca@chatassistant').split('@')[1]}`, opts);
    } finally {
      this._dialing = '';
      this._dialingLine = '';
    }
    return clean;
  }

  answer() {
    if (this._session && this.call && this.call.state === 'ringing') this._session.answer(this._options());
  }

  /** Decline (ringing; busy when dnd) or hang up. */
  hangup(busy = false) {
    const session = this._session;
    if (!session) return;
    try {
      if (this.call && this.call.state === 'ringing' && this.call.direction === 'in') {
        session.terminate(busy ? { status_code: 486, reason_phrase: 'Busy Here' } : { status_code: 603, reason_phrase: 'Decline' });
      } else {
        session.terminate();
      }
    } catch (_err) { /* already over */ }
  }

  toggleMute() {
    if (!this._session || !this.call) return false;
    if (this.call.muted) this._session.unmute({ audio: true });
    else this._session.mute({ audio: true });
    this.call.muted = !this.call.muted;
    this._onCall(this.call);
    return this.call.muted;
  }

  toggleHold() {
    if (!this._session || !this.call || this.call.state !== 'active') return false;
    const next = !this.call.held;
    let started = false;
    try {
      started = Boolean(next ? this._session.hold() : this._session.unhold());
    } catch (_err) {
      started = false;
    }
    this.call.held = next;
    if (!started) {
      this._setHoldTracks(next);
    }
    this._onCall(this.call);
    return this.call.held;
  }

  _setHoldTracks(held) {
    const pc = this._session && this._session.connection;
    if (!pc) return;
    pc.getSenders().forEach((s) => {
      if (s.track && s.track.kind === 'audio') {
        s.track.enabled = held ? false : !this.call.muted;
      }
    });
    pc.getReceivers().forEach((r) => {
      if (r.track && r.track.kind === 'audio') {
        r.track.enabled = !held;
      }
    });
  }

  dtmf(tone) {
    if (this._session && this.call && this.call.state === 'active' && /^[0-9*#]$/.test(tone)) {
      try { this._session.sendDTMF(tone, { transportType: 'RFC2833' }); } catch (_err) { /* ignore */ }
    }
  }
}

// ==========================================
// 3b. Persistent Runtime & Floating Dock (v2.36.0)
// ==========================================
const CA_SHARED_PROPS = [
  '_hass', '_stationId', '_stationName', '_stationNameManual', '_stationNameAuto',
  '_originPath', '_originConfig',
  '_audioSynth', '_signaling', '_webrtc', '_transcription', '_phoneTranscriber', '_chat',
  '_chatCrypto', '_directChat',
  '_roomClient', '_phone', '_messengerEl', '_messengerAvailable',
  '_messengerTabs', '_messengerUnread', '_messengerRetry', '_messengerFocus',
  '_iceTimer', '_dndTimer', '_modulesReady',
  '_stations', '_friends', '_friendsLoaded', '_userMutes',
  '_call', '_pendingOffer', '_remoteStream',
  '_doorbell',
  '_isConference', '_conferenceId', '_confHost', '_isConfHost', '_confPeers',
  '_remoteStreams', '_peerMutes', '_peerMuted', '_peerVolumes', '_peerLocalMuted',
  '_callStartTime', '_callClockTimer', '_activeCallHistoryId',
  '_currentCallSnapshot', '_currentCallSnapshotUrl',
  '_callHistory', '_callLog', '_callLogLoading', '_callLogTimer',
  '_transcripts', '_transcriptsLoaded', '_txState', '_txAskers', '_txLog',
  '_isMuted', '_isVideoDisabled', '_isChatOpen', '_chatUnread', '_moreOpen',
  '_faceFx', '_faceEffect', '_isFaceFxOpen', '_faceFxLoading',
  '_muteWatch', '_callRec', '_videoChecks',
  '_myNabuUrl', '_myAddresses', '_knownDevices', '_remoteEnabled',
  '_remoteName', '_remoteProvider', '_autoSnapshotOnCall', '_icePrivacyMode',
  '_activeConferenceParticipants', '_presence', '_presenceUntil',
  '_hubPresence', '_hubPresenceUntil', '_isDnd', '_dndUntil',
  '_quiet', '_quietUntil',
  '_roomId', '_roomName', '_roomPartnerName', '_roomPartnerOnline',
  '_roomRelayBroken', '_roomRingGuard',
  '_phoneContacts', '_phoneContactsAt', '_phoneBook', '_phoneIndex',
  '_phoneTabShown', '_phoneRinging', '_phoneNumber', '_phoneKeypadOpen', '_phoneTransferOpen', '_phoneTransferHint', '_phonePickedNames', '_phoneTick',
  '_statsPeriod', '_statsScope', '_showStatsTab',
  '_audioEchoCancellation', '_audioNoiseSuppression', '_audioAutoGain',
  '_isAudioModalOpen', '_isPrivacyModalOpen', '_privacyOverview',
  '_isRoomModalOpen', '_activeSnapshotModal', '_txFilter',
  // Version notice (v2.49.0) and chat extras (v2.50.0)
  '_integrationInfo', '_roomPartnerVersion', '_roomPartnerVersionKey', '_versionWarned',
  '_chatActivity', '_chatActivityTimer', '_chatActivitySent', '_chatDictated', '_dictation', '_openRow', '_chatReply', '_chatEdit', '_msgTargets',
];

function caMakeInitialState() {
  const stationId = safeGetStorage('chatassistant_station_id', `station_${Math.random().toString(36).substring(2, 8)}`);
  const storedName = safeGetStorage('chatassistant_station_name', '');
  const manual = safeGetStorage('chatassistant_station_name_manual', '') === '1';
  let stationName;
  let stationAuto;
  if (!storedName || (storedName === 'Wandstation' && !manual)) {
    stationName = caDeviceName();
    stationAuto = true;
  } else {
    stationName = storedName;
    stationAuto = safeGetStorage('chatassistant_station_name_auto', '') === '1';
  }
  let callHistory = [];
  try {
    callHistory = JSON.parse(safeGetStorage('chatassistant_call_history', '[]')) || [];
  } catch (_e) {
    callHistory = [];
  }
  return {
    _hass: null,
    _stationId: stationId,
    _stationName: stationName,
    _stationNameManual: manual,
    _stationNameAuto: stationAuto,
    _originPath: '',
    _originConfig: null,
    _audioSynth: null,
    _signaling: null,
    _webrtc: null,
    _transcription: null,
    _phoneTranscriber: null,
    _chat: null,
    _chatCrypto: null,
    _directChat: null,
    _roomClient: null,
    _phone: null,
    _messengerEl: null,
    _messengerAvailable: false,
    _messengerTabs: [],
    _messengerUnread: {},
    _messengerRetry: null,
    _messengerFocus: null,
    _iceTimer: null,
    _dndTimer: null,
    _modulesReady: false,
    _stations: [],
    _friends: [],
    _friendsLoaded: false,
    _userMutes: { contacts: {}, chats: {} },
    _call: null,
    _doorbell: null,
    _pendingOffer: null,
    _remoteStream: null,
    _isConference: false,
    _conferenceId: 'hauskonferenz',
    _confHost: null,
    _isConfHost: false,
    _confPeers: null,
    _remoteStreams: new Map(),
    _peerMutes: new Map(),
    _peerMuted: false,
    _peerVolumes: new Map(),
    _peerLocalMuted: new Map(),
    _callStartTime: 0,
    _callClockTimer: null,
    _activeCallHistoryId: null,
    _currentCallSnapshot: null,
    _currentCallSnapshotUrl: null,
    _callHistory: callHistory,
    _callLog: null,
    _callLogLoading: false,
    _callLogTimer: null,
    _transcripts: [],
    _transcriptsLoaded: false,
    _txState: 'off',
    _txAskers: new Set(),
    _txLog: [],
    _isMuted: false,
    _isVideoDisabled: false,
    _isChatOpen: false,
    _chatUnread: 0,
    _moreOpen: false,
    _faceFx: null,
    _faceEffect: 'none',
    _isFaceFxOpen: false,
    _faceFxLoading: false,
    _muteWatch: null,
    _callRec: null,
    _videoChecks: new Set(),
    _myNabuUrl: '',
    _myAddresses: null,
    _knownDevices: null,
    _remoteEnabled: false,
    _remoteName: '',
    _remoteProvider: 'nabu_casa',
    _autoSnapshotOnCall: false,
    _icePrivacyMode: 'no_google',
    _activeConferenceParticipants: 0,
    _presence: 'online',
    _presenceUntil: null,
    _hubPresence: 'online',
    _hubPresenceUntil: null,
    _isDnd: safeGetStorage(`chatassistant_dnd_${stationId}`, 'false') === 'true',
    _dndUntil: Number(safeGetStorage(`chatassistant_dnd_until_${stationId}`, '0')) || null,
    _quiet: false,
    _quietUntil: null,
    _roomId: safeGetStorage('chatassistant_room_id', ''),
    _roomName: safeGetStorage('chatassistant_room_name', caT('Kumpel (Raum)')),
    _roomPartnerName: '',
    _roomPartnerOnline: false,
    _roomRelayBroken: false,
    _roomRingGuard: null,
    _phoneContacts: [],
    _phoneContactsAt: 0,
    _phoneBook: null,
    _phoneIndex: null,
    _phoneTabShown: false,
    _phoneRinging: false,
    _phoneNumber: '',
    _phoneKeypadOpen: false,
    _phoneTransferOpen: false,
    _phoneTransferHint: null,
    _phonePickedNames: null,
    _phoneTick: null,
    _statsPeriod: safeGetStorage('chatassistant_stats_period', 'month'),
    _statsScope: 'me',
    _showStatsTab: safeGetStorage('chatassistant_stats_tab', '1') !== '0',
    _audioEchoCancellation: safeGetStorage('ca_dsp_aec', 'true') === 'true',
    _audioNoiseSuppression: safeGetStorage('ca_dsp_ns', 'true') === 'true',
    _audioAutoGain: safeGetStorage('ca_dsp_agc', 'true') === 'true',
    _isAudioModalOpen: false,
    _isPrivacyModalOpen: false,
    _privacyOverview: null,
    _isRoomModalOpen: false,
    _activeSnapshotModal: null,
    _txFilter: '',
    _integrationInfo: null,
    _roomPartnerVersion: null,
    _roomPartnerVersionKey: 'null',
    _versionWarned: null,
    _chatActivity: new Map(),
    _chatActivityTimer: null,
    _chatActivitySent: null,
    _chatDictated: false,
    _dictation: null,
    _openRow: null,
    _chatReply: null,
    _msgTargets: null,
    _chatEdit: null,
  };
}

class ChatAssistantRuntime {
  constructor() {
    this.state = caMakeInitialState();
    this.booted = false;
    this.cards = new Set();
    this.dock = null;
    this.engine = null;
    this._dockTimer = null;
    this._inBroadcast = false;
    this._shuttingDown = false;
  }

  hasActiveSession() {
    return Boolean(this.state._call || this.state._isConference || this.state._directChat || (this.state._phone && this.state._phone.call));
  }

  showDoorbell(event) {
    if (!event || !event.event_id) return;
    // Once the runtime runs (card visited or global opt-in), ring on every
    // page; refresh hass first, a page without card never hands it over (v2.55.1)
    this.refreshGlobalHass();
    if (this.dock) this.dock.showDoorbell({ ...event, received_at: Date.now() });
  }

  // Without a card on the page nobody calls setHass, so states and the
  // signed entity_picture URLs (tokens rotate every few minutes) go stale
  refreshGlobalHass() {
    if (this.uiCards().length) return;
    const hass = caGlobalFrontendHass();
    if (hass && hass !== this.state._hass) this.setHass(hass);
  }

  uiCards() {
    return [...this.cards].filter((c) => c.isConnected && !c._isPreview && !c._isEngineHost);
  }

  visibleCallCards() {
    return this.uiCards().filter((c) => {
      if (c._isDockExpanded) return true;
      if (c._layout !== 'tile') return true;
      if (c._tileCollapsedInCall) return false;
      return Boolean(c._isTileExpanded || this.state._call || this.state._directChat);
    });
  }

  primaryUiCard() {
    const visible = this.visibleCallCards();
    if (visible.length) return visible.find((c) => c._isDockExpanded) || visible[visible.length - 1];
    const all = this.uiCards();
    return all.length ? all[all.length - 1] : null;
  }

  activeUiRoot(fallbackHost = null) {
    if (this.dock && this.dock.mode === 'expanded' && this.dock.expandedCard && this.dock.expandedCard.shadowRoot) {
      return this.dock.expandedCard.shadowRoot;
    }
    const primary = this.primaryUiCard();
    if (primary && primary.shadowRoot) return primary.shadowRoot;
    if (this.dock && this.dock.mode !== 'hidden' && this.dock.shadowRoot) return this.dock.shadowRoot;
    // No card on this page (global runtime): the engine's own root sits in a
    // hidden slot, so dialogs and toasts (conference invite) go to the dock
    if (fallbackHost && typeof fallbackHost._isEngine === 'function' && fallbackHost._isEngine() && this.dock && this.dock.shadowRoot) return this.dock.shadowRoot;
    return (fallbackHost && fallbackHost.shadowRoot) || null;
  }

  _ensureDock() {
    if (!this.dock && typeof document !== 'undefined') {
      const dock = document.createElement('chatassistant-dock');
      dock._rt = this;
      this.dock = dock;
      (document.body || document.documentElement).appendChild(dock);
    }
    if (!this.engine && this.dock) {
      this.engine = this.dock.engineCard;
    }
  }

  boot(hass, config) {
    this._ensureDock();
    if (hass) this.setHass(hass);
    if (config) this.captureConfig(config, false);
    if (!this.booted) {
      this.booted = true;
      if (typeof window !== 'undefined' && !window.__caUnloadWired) {
        window.__caUnloadWired = true;
        window.addEventListener('pagehide', (ev) => {
          if (ev.persisted) return;
          this.shutdownOnTabClose();
        });
        window.addEventListener('beforeunload', () => this.shutdownOnTabClose());
        window.addEventListener('location-changed', () => {
          if (!this.engine) return;
          if (this.state._stations && this.state._stations.length) this.engine._handleCallbackLink();
          this.engine._handleDialLink();
        });
        window.addEventListener('keydown', (ev) => {
          if ((ev.key !== 'm' && ev.key !== 'M') || ev.ctrlKey || ev.metaKey || ev.altKey) return;
          const hasCall = this.state._call && this.state._call.state === 'connected';
          const hasPhone = this.state._phone && this.state._phone.call && this.state._phone.call.state === 'active';
          if (!hasCall && !hasPhone) return;
          const el = ev.composedPath()[0];
          if (el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName || ''))) return;
          ev.preventDefault();
          ev.stopImmediatePropagation();
          if (ev.repeat) return;
          if (hasPhone && !hasCall) {
            this.state._phone.toggleMute();
            this.syncDock(true);
            this.broadcastUi('_renderPhoneOverlay');
          } else if (this.engine) {
            this.engine._toggleMute();
          }
        }, true);
      }
      if (this.engine) {
        this.engine._armDndTimer();
        if (this.state._hass && this.state._hass.connection && !this.state._modulesReady) {
          this.engine._initModules();
        }
      }
    }
  }

  captureConfig(config, fromActiveCall = false) {
    if (!config) return;
    const isRealDashboardCard = !config._dockExpanded && !config._globalRuntime;
    const replacesGlobalBootstrap = Boolean(
      this.state._originConfig && this.state._originConfig._globalRuntime
    );
    if (
      isRealDashboardCard
      && (fromActiveCall || !this.state._originConfig || replacesGlobalBootstrap)
    ) {
      this.state._originConfig = { ...config };
      if (typeof window !== 'undefined') {
        this.state._originPath = `${window.location.pathname}${window.location.search}`;
      }
    }
  }

  setHass(hass) {
    if (!hass) return;
    this.state._hass = hass;
    if (this.state._signaling) this.state._signaling._hass = hass;
    if (this.state._messengerEl) this.state._messengerEl.hass = hass;
    if (this.state._phone) this.state._phone.hass = hass;
    if (this.booted && this.engine && !this.state._modulesReady && hass.connection) {
      this.engine._initModules();
    }
  }

  attachCard(card, hass, config) {
    if (!card || card._isPreview || card._isEngineHost) return;
    this.boot(hass, config);
    this.cards.add(card);
    clearTimeout(this._dockTimer);
    if (this.state._modulesReady && !this.state._iceTimer && this.engine) {
      this.engine._startIceRefresh();
      this.engine._refreshIce();
    }
    this.syncDock(true);
    this.updateMediaSession();
  }

  detachCard(card) {
    this.cards.delete(card);
    clearTimeout(this._dockTimer);
    // Short debounce prevents PiP flicker while HA reparents cards in edit/sections transitions
    this._dockTimer = setTimeout(() => this.syncDock(false), 60);
  }

  broadcastUi(method, ...args) {
    if (this._inBroadcast) return;
    this._inBroadcast = true;
    try {
      for (const card of this.uiCards()) {
        if (typeof card[method] === 'function') {
          card[method](...args);
        }
      }
    } finally {
      this._inBroadcast = false;
    }
  }

  syncDock(immediate = false) {
    if (!this.dock) return;
    if (immediate) clearTimeout(this._dockTimer);
    this.dock.sync();
    this.updateMediaSession();
  }

  updateMediaSession() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
    try {
      const call = this.state._call;
      const phoneCall = this.state._phone && this.state._phone.call;
      if (!call && !phoneCall) {
        navigator.mediaSession.metadata = null;
        navigator.mediaSession.setActionHandler('stop', null);
        return;
      }
      const title = call
        ? (this.state._isConference ? caT('Hauskonferenz') : (call.peerName || 'ChatAssistant'))
        : (this.engine ? this.engine._phoneCallLabel(phoneCall) : caT('Festnetz'));
      if (typeof MediaMetadata !== 'undefined') {
        navigator.mediaSession.metadata = new MediaMetadata({
          title,
          artist: call ? (call.mode === 'video' ? 'ChatAssistant Video' : 'ChatAssistant Audio') : caT('ChatAssistant Festnetz'),
        });
      }
      navigator.mediaSession.setActionHandler('stop', () => {
        if (this.engine) {
          if (this.state._phone && this.state._phone.call) this.state._phone.hangup();
          else this.engine._terminateCall();
        }
      });
    } catch (_e) { /* optional browser API */ }
  }

  navigateToOrigin() {
    if (!this.state._originPath || typeof window === 'undefined') return;
    const current = `${window.location.pathname}${window.location.search}`;
    if (current !== this.state._originPath) {
      window.history.pushState(null, '', this.state._originPath);
      window.dispatchEvent(new Event('location-changed'));
    }
    if (this.dock && this.dock.mode === 'expanded') {
      this.dock.setMode('pip');
    }
  }

  shutdownOnTabClose() {
    if (this._shuttingDown) return;
    this._shuttingDown = true;
    try {
      if (this.state._isConference && typeof sessionStorage !== 'undefined') {
        sessionStorage.setItem(
          'chatassistant_rejoin_conf',
          JSON.stringify({ conferenceId: this.state._conferenceId || 'hauskonferenz', ts: Date.now() })
        );
      }
    } catch (_e) {}
    if (this.engine) {
      try { if (this.state._phone) this.state._phone.stop(); } catch (_e) {}
      try { if (this.state._call) this.engine._terminateCall(); } catch (_e) {}
      try { if (this.state._audioSynth) this.state._audioSynth.stop(); } catch (_e) {}
      try { if (this.state._transcription) this.state._transcription.stop(); } catch (_e) {}
      try { if (this.state._phoneTranscriber) this.state._phoneTranscriber.stop(); } catch (_e) {}
      try { if (this.dock) this.dock.closeDoorbell(true, true); } catch (_e) {}
      try { if (this.state._webrtc) this.state._webrtc.close(); } catch (_e) {}
      try { if (this.state._roomClient) this.state._roomClient.disconnect(); } catch (_e) {}
      try { if (this.state._signaling) this.state._signaling.destroy(); } catch (_e) {}
    }
  }
}

function caGetRuntime() {
  if (typeof window === 'undefined') return null;
  if (!window.__caRuntime) {
    window.__caRuntime = new ChatAssistantRuntime();
  }
  return window.__caRuntime;
}

// Enter and Space press elements that only look like buttons (role="button"
// on a div), as a real button would; own handlers that already acted win (D10)
function caKeyActivate(root) {
  root.addEventListener('keydown', (ev) => {
    if (ev.defaultPrevented || (ev.key !== 'Enter' && ev.key !== ' ')) return;
    const el = ev.target;
    if (!el || !el.getAttribute || el.getAttribute('role') !== 'button') return;
    if (/^(BUTTON|A|INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) return;
    ev.preventDefault();
    el.click();
  });
}

class ChatAssistantDock extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this._rt = null;
    this.mode = 'hidden'; // 'hidden' | 'pip' | 'expanded'
    this.engineCard = null;
    this.expandedCard = null;
    this._corner = safeGetStorage('chatassistant_dock_corner', 'br');
    this._speakerMuted = false;
    this._timer = null;
    this._dragging = false;
    this._dragStart = null;
    this._renderSkeleton();
  }

  _renderSkeleton() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          ${CA_TOKENS_CSS}
          position: fixed;
          inset: 0;
          z-index: 9999;
          pointer-events: none;
          font-family: var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif);
        }
        [hidden] { display: none !important; }
        #dockAudioSlot, #dockEngineSlot { display: none; }
        .ca-dialog-backdrop, .ca-toasts { pointer-events: auto; }
        .dock-pip {
          pointer-events: auto;
          position: fixed;
          z-index: 10000;
          width: min(268px, calc(100vw - 24px));
          border-radius: 16px;
          background: rgba(15, 23, 42, 0.94);
          color: #f8fafc;
          box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45);
          border: 1px solid rgba(255, 255, 255, 0.14);
          backdrop-filter: blur(12px);
          overflow: hidden;
          user-select: none;
          touch-action: none;
        }
        .dock-pip.corner-br { right: 16px; bottom: max(16px, env(safe-area-inset-bottom)); }
        .dock-pip.corner-bl { left: 16px; bottom: max(16px, env(safe-area-inset-bottom)); }
        .dock-pip.corner-tr { right: 16px; top: max(64px, env(safe-area-inset-top)); }
        .dock-pip.corner-tl { left: 16px; top: max(64px, env(safe-area-inset-top)); }
        .dock-head {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px 10px;
          cursor: grab;
          background: rgba(255, 255, 255, 0.06);
        }
        .dock-head:active { cursor: grabbing; }
        .dock-dot {
          width: 8px; height: 8px; border-radius: 50%;
          background: #10b981; flex-shrink: 0;
        }
        .dock-dot.ring { background: #f59e0b; animation: dockPulse 1s infinite; }
        @keyframes dockPulse { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }
        .dock-title {
          flex: 1; min-width: 0; font-size: 0.82rem; font-weight: 600;
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        }
        .dock-clock { font-size: 0.75rem; font-variant-numeric: tabular-nums; color: #cbd5e1; }
        .dock-video-wrap {
          position: relative;
          width: 100%;
          aspect-ratio: 16 / 9;
          background: #020617;
          overflow: hidden;
        }
        .dock-video-wrap video#dockRemoteVideo {
          width: 100%; height: 100%; object-fit: cover; display: block;
        }
        .dock-video-wrap video#dockLocalVideo {
          position: absolute; right: 6px; bottom: 6px;
          width: 64px; aspect-ratio: 4 / 3; object-fit: cover;
          border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.35);
          background: #0f172a;
        }
        .dock-actions {
          display: flex; align-items: center; justify-content: space-around;
          gap: 4px; padding: 8px;
        }
        .dock-btn {
          width: 36px; height: 36px; border: none; border-radius: 50%;
          display: inline-flex; align-items: center; justify-content: center;
          background: rgba(255, 255, 255, 0.12); color: #fff; cursor: pointer;
          --mdc-icon-size: 18px;
        }
        .dock-btn:hover { background: rgba(255, 255, 255, 0.22); }
        .dock-btn.off { background: rgba(239, 68, 68, 0.25); color: #fca5a5; }
        .dock-btn.accept { background: #10b981; color: #fff; }
        .dock-btn.hangup { background: #ef4444; color: #fff; }
        .dock-doorbell-layer {
          pointer-events: auto;
          position: fixed;
          inset: 0;
          z-index: 10002;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 18px;
          box-sizing: border-box;
          background: rgba(2, 6, 23, 0.76);
          backdrop-filter: blur(8px);
        }
        .dock-doorbell-layer.compact {
          pointer-events: none;
          align-items: flex-end;
          justify-content: flex-end;
          padding: 16px;
          background: transparent;
          backdrop-filter: none;
        }
        .doorbell-panel {
          pointer-events: auto;
          width: min(760px, 96vw);
          overflow: hidden;
          border: 1px solid rgba(255, 255, 255, 0.18);
          border-radius: 20px;
          background: #0f172a;
          color: #f8fafc;
          box-shadow: 0 24px 70px rgba(0, 0, 0, 0.55);
        }
        .dock-doorbell-layer.compact .doorbell-panel {
          width: min(360px, calc(100vw - 24px));
          border-radius: 16px;
        }
        .doorbell-head {
          display: flex; align-items: center; gap: 10px;
          padding: 12px 14px;
          background: rgba(255, 255, 255, 0.07);
        }
        .doorbell-head ha-icon { --mdc-icon-size: 24px; color: #60a5fa; }
        .doorbell-title { flex: 1; min-width: 0; font-size: 1rem; font-weight: 700; }
        .doorbell-clock { color: #cbd5e1; font-size: 0.78rem; font-variant-numeric: tabular-nums; }
        .doorbell-tabs {
          display: flex; gap: 6px; padding: 8px 10px;
          overflow-x: auto; background: rgba(255, 255, 255, 0.04);
        }
        .doorbell-tab {
          min-height: 34px; white-space: nowrap; border: 1px solid rgba(255, 255, 255, 0.18);
          border-radius: 999px; padding: 4px 12px; background: rgba(255, 255, 255, 0.08);
          color: #e2e8f0; cursor: pointer; font: inherit; font-size: 0.78rem;
        }
        .doorbell-tab.active { background: #2563eb; border-color: #60a5fa; color: #fff; }
        .doorbell-media {
          position: relative;
          aspect-ratio: 4 / 3;
          overflow: hidden;
          background: #000;
        }
        .doorbell-poster, .doorbell-player {
          position: absolute; inset: 0; width: 100%; height: 100%;
        }
        .doorbell-poster { object-fit: cover; transition: opacity .25s ease; }
        .doorbell-player { z-index: 1; opacity: 0; transition: opacity .25s ease; }
        .doorbell-player webrtc-camera { display: block; width: 100%; height: 100%; }
        .doorbell-media[data-phase="live"] .doorbell-player { opacity: 1; }
        .doorbell-media[data-phase="live"] .doorbell-poster { opacity: 0; }
        .doorbell-status {
          position: absolute; left: 10px; bottom: 10px; z-index: 3;
          max-width: calc(100% - 20px);
          padding: 5px 9px; border-radius: 999px;
          background: rgba(0, 0, 0, 0.68); color: #fff;
          font-size: 0.75rem; font-weight: 600;
        }
        .doorbell-actions {
          display: flex; align-items: center; justify-content: center; gap: 12px;
          padding: 14px;
        }
        .doorbell-btn {
          min-height: 48px; border: none; border-radius: 999px;
          padding: 0 22px; display: inline-flex; align-items: center; justify-content: center;
          gap: 8px; color: #fff; font: inherit; font-weight: 700; cursor: pointer;
          --mdc-icon-size: 22px;
        }
        .doorbell-btn.open { background: #10b981; }
        .doorbell-btn.close { background: #ef4444; }
        .doorbell-btn:disabled { opacity: 0.55; cursor: default; }
        .dock-ring-layer {
          position: fixed;
          z-index: 10001;
          pointer-events: none;
          top: max(64px, env(safe-area-inset-top));
          right: 16px;
          width: min(340px, calc(100vw - 24px));
        }
        .dock-ring-layer.full {
          inset: 0;
          width: auto;
          pointer-events: auto;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 18px;
          box-sizing: border-box;
          background: rgba(2, 6, 23, 0.76);
          backdrop-filter: blur(8px);
        }
        .ring-panel {
          pointer-events: auto;
          border-radius: 18px;
          background: rgba(15, 23, 42, 0.96);
          color: #f8fafc;
          border: 1px solid rgba(255, 255, 255, 0.16);
          box-shadow: 0 18px 48px rgba(0, 0, 0, 0.5);
          backdrop-filter: blur(12px);
          overflow: hidden;
          animation: ringIn .18s ease-out;
        }
        .dock-ring-layer.full .ring-panel { width: min(420px, 96vw); }
        @keyframes ringIn { from { transform: translateY(-8px); opacity: 0; } to { transform: none; opacity: 1; } }
        .ring-top { display: flex; align-items: center; gap: 12px; padding: 14px 12px 6px 14px; }
        .ring-avatar {
          width: 46px; height: 46px; border-radius: 50%; flex-shrink: 0;
          display: inline-flex; align-items: center; justify-content: center;
          color: #fff; font-weight: 700; font-size: 1rem; --mdc-icon-size: 24px;
          box-shadow: 0 0 0 0 rgba(16, 185, 129, .55); animation: ringPulse 1.4s infinite;
        }
        .dock-ring-layer.full .ring-avatar { width: 72px; height: 72px; font-size: 1.5rem; --mdc-icon-size: 36px; }
        @keyframes ringPulse { 0% { box-shadow: 0 0 0 0 rgba(16,185,129,.55); } 70% { box-shadow: 0 0 0 12px rgba(16,185,129,0); } 100% { box-shadow: 0 0 0 0 rgba(16,185,129,0); } }
        .ring-avatar.photo { overflow: hidden; }
        .ring-avatar.photo img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; display: block; }
        .ring-text { flex: 1; min-width: 0; }
        .ring-name { font-size: 1rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .ring-sub { font-size: 0.8rem; color: #cbd5e1; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .ring-min {
          width: 40px; height: 40px; border: none; border-radius: 50%; flex-shrink: 0;
          background: transparent; color: #cbd5e1; cursor: pointer;
          display: inline-flex; align-items: center; justify-content: center; --mdc-icon-size: 20px;
        }
        .ring-min:hover { background: rgba(255, 255, 255, 0.1); }
        .ring-actions { display: flex; justify-content: space-around; gap: 6px; padding: 10px 10px 12px; }
        .ring-act {
          border: none; background: none; color: #e2e8f0; cursor: pointer; font: inherit;
          display: inline-flex; flex-direction: column; align-items: center; gap: 4px;
          font-size: 0.72rem; min-width: 64px;
        }
        .ring-act .ring-round {
          width: 52px; height: 52px; border-radius: 50%;
          display: inline-flex; align-items: center; justify-content: center;
          color: #fff; --mdc-icon-size: 24px;
        }
        .ring-act.accept .ring-round { background: #10b981; }
        .ring-act.hangup .ring-round { background: #ef4444; }
        .ring-act:focus, .ring-act:focus-visible { outline: none; }
        .ring-act:focus-visible .ring-round { outline: 3px solid #93c5fd; outline-offset: 2px; }
        .ring-replies {
          display: flex; gap: 6px; flex-wrap: wrap; justify-content: center;
          padding: 0 10px 12px;
        }
        .ring-reply {
          min-height: 36px; border: 1px solid rgba(255, 255, 255, 0.18); border-radius: 999px;
          padding: 4px 12px; background: rgba(255, 255, 255, 0.08); color: #e2e8f0;
          font: inherit; font-size: 0.75rem; cursor: pointer;
        }
        .ring-reply:hover { background: rgba(255, 255, 255, 0.16); }
        .dock-expanded-backdrop {
          pointer-events: auto;
          position: fixed;
          inset: 0;
          z-index: 10001;
          background: rgba(2, 6, 23, 0.72);
          backdrop-filter: blur(6px);
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 12px;
          box-sizing: border-box;
        }
        .dock-expanded-panel {
          width: min(760px, 100%);
          max-height: 92vh;
          display: flex;
          flex-direction: column;
          border-radius: 18px;
          overflow: hidden;
          background: var(--card-background-color, #111827);
          box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
        }
        .dock-expanded-bar {
          display: flex; align-items: center; justify-content: space-between;
          gap: 8px; padding: 8px 12px;
          background: rgba(15, 23, 42, 0.9); color: #f8fafc;
          font-size: 0.85rem; font-weight: 600;
        }
        .dock-expanded-bar-btns { display: flex; gap: 6px; }
        .dock-bar-chip {
          border: 1px solid rgba(255, 255, 255, 0.2);
          background: rgba(255, 255, 255, 0.1); color: #fff;
          border-radius: 999px; padding: 5px 10px; font-size: 0.75rem;
          cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
          --mdc-icon-size: 16px;
        }
        .dock-expanded-body { overflow: auto; flex: 1; }
      </style>
      <div id="dockEngineSlot"></div>
      <div id="dockAudioSlot"><audio id="caPersistentPhoneAudio" autoplay playsinline></audio><div id="dockCallAudioPool"></div></div>
      <div id="dockDoorbell" class="dock-doorbell-layer" hidden role="alertdialog" aria-modal="true" aria-label="${caT('Türklingel')}"></div>
      <div class="dock-ring-layer" id="dockRing" hidden role="alertdialog" aria-label="${caT('Eingehender Anruf')}"></div>
      <div class="dock-pip corner-${this._corner}" id="dockPip" hidden role="region" aria-label="${caT('Aktives Gespräch')}"></div>
      <div class="dock-expanded-backdrop" id="dockExpanded" hidden role="dialog" aria-modal="true" aria-label="${caT('Gesprächsfenster')}">
        <div class="dock-expanded-panel">
          <div class="dock-expanded-bar">
            <span>${caT('ChatAssistant · Aktives Gespräch')}</span>
            <div class="dock-expanded-bar-btns">
              <button type="button" class="dock-bar-chip" id="btnDockToOrigin"><ha-icon icon="mdi:home-outline"></ha-icon> ${caT('Zur Karte')}</button>
              <button type="button" class="dock-bar-chip" id="btnDockMinimize"><ha-icon icon="mdi:window-minimize"></ha-icon> ${caT('Minimieren')}</button>
            </div>
          </div>
          <div class="dock-expanded-body" id="dockExpandedSlot"></div>
        </div>
      </div>
    `;
    caUiStyle(this.shadowRoot);
    const eng = document.createElement('chatassistant-card');
    eng.dataset.caEngine = '1';
    this.engineCard = eng;
    this.shadowRoot.getElementById('dockEngineSlot').appendChild(eng);

    this.shadowRoot.getElementById('btnDockMinimize').onclick = () => this.setMode('pip');
    this.shadowRoot.getElementById('btnDockToOrigin').onclick = () => this._rt && this._rt.navigateToOrigin();
    this.shadowRoot.getElementById('dockExpanded').addEventListener('click', (ev) => {
      if (ev.target.id === 'dockExpanded') this.setMode('pip');
    });
    if (typeof window !== 'undefined') {
      window.addEventListener('keydown', (ev) => {
        if (ev.key !== 'Escape' || !this._ringKey) return;
        const ring = this.shadowRoot.getElementById('dockRing');
        if (!ring || ring.hidden) return;
        this._ringMinKey = this._ringKey;
        this.sync();
      });
    }
  }

  attachPhoneAudio(stream) {
    const audio = this.shadowRoot.getElementById('caPersistentPhoneAudio');
    if (!audio) return;
    if (stream && audio.srcObject !== stream) audio.srcObject = stream;
    const phoneCall = this._rt && this._rt.state && this._rt.state._phone && this._rt.state._phone.call;
    audio.muted = Boolean((phoneCall && phoneCall.held) || this._speakerMuted);
    const pref = caDevicePref('audiooutput');
    if (pref && pref.id && typeof audio.setSinkId === 'function') audio.setSinkId(pref.id).catch(() => {});
    if (audio.srcObject) audio.play().catch(() => {});
  }

  showDoorbell(event) {
    if (!event || !event.event_id) return;
    if (!this._doorbellEvents) this._doorbellEvents = new Map();
    const profileId = event.profile_id || event.event_id;
    const previous = this._doorbellEvents.get(profileId);
    if (previous && previous.event_id === event.event_id) return;
    this._doorbellEvents.set(profileId, { ...event });
    if (this._doorbell && this._doorbell.profile_id !== profileId
        && !this._doorbell.profile_id && this._doorbellEvents.size > 1) {
      this._renderDoorbellTabs();
      return;
    }
    this._activateDoorbell(profileId);
  }

  _activateDoorbell(profileId) {
    const event = this._doorbellEvents && this._doorbellEvents.get(profileId);
    if (!event) return;
    this._stopDoorbellPlayer();
    this._doorbell = { ...event };
    this._doorbellUnlocking = false;
    this._doorbellLastFrame = 0;
    this._doorbellCameraFallback = false;
    this._renderDoorbell();
    this._syncDoorbellLayout();
    this._doorbellPosterTimer = setInterval(() => this._updateDoorbellPoster(), 1800);
    this._updateDoorbellPoster();
    caLoadWebRtcCamera()
      .then(() => this._mountDoorbellPlayer(false))
      .catch((err) => {
        console.warn('[ChatAssistant] Doorbell live player unavailable:', err);
        this._setDoorbellStatus(caT('Nur Standbild – Livebild nicht verfügbar'));
      });
    const timeout = Math.max(10, Number(event.timeout_seconds) || 45);
    this._doorbellTimer = setTimeout(() => this.closeDoorbell(), timeout * 1000);
    performance.mark?.(`chatassistant-doorbell-overlay-${event.event_id}`);
    if (this._rt) this._rt.state._doorbell = this._doorbell;
  }

  _renderDoorbell() {
    const layer = this.shadowRoot.getElementById('dockDoorbell');
    if (!layer || !this._doorbell) return;
    layer.innerHTML = `
      <div class="doorbell-panel">
        <div class="doorbell-head">
          <ha-icon icon="mdi:doorbell-video"></ha-icon>
          <span class="doorbell-title">${caEscape(this._doorbell.title || this._doorbellName())}</span>
          <span class="doorbell-clock">${caT('Es klingelt')}</span>
        </div>
        <div class="doorbell-tabs" id="doorbellTabs"></div>
        <div class="doorbell-media" data-phase="poster">
          <img class="doorbell-poster" alt="${caT('Türklingel Kamera')}">
          <div class="doorbell-player"></div>
          <span class="doorbell-status">${caT('Standbild – Livebild verbindet …')}</span>
        </div>
        <div class="doorbell-actions">
          <button type="button" class="doorbell-btn open" id="doorbellOpen">
            <ha-icon icon="mdi:door-open"></ha-icon> ${caT('Tür öffnen')}
          </button>
          <button type="button" class="doorbell-btn close" id="doorbellClose">
            <ha-icon icon="mdi:close"></ha-icon> ${caT('Schließen')}
          </button>
        </div>
      </div>`;
    layer.hidden = false;
    layer.querySelector('#doorbellClose').onclick = () => this.closeDoorbell();
    layer.querySelector('#doorbellOpen').onclick = () => this._unlockDoorbell();
    if (!this._doorbell.unlock_script) {
      const open = layer.querySelector('#doorbellOpen');
      if (open) open.hidden = true;
    }
    this._renderDoorbellTabs();
  }

  _renderDoorbellTabs() {
    const host = this.shadowRoot.getElementById('doorbellTabs');
    if (!host || !this._doorbellEvents) return;
    host.replaceChildren();
    if (this._doorbellEvents.size < 2) {
      host.hidden = true;
      return;
    }
    host.hidden = false;
    for (const [profileId, item] of this._doorbellEvents) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `doorbell-tab ${this._doorbell?.profile_id === profileId ? 'active' : ''}`;
      btn.textContent = item.title || item.camera_entity || caT('Türklingel');
      btn.onclick = () => this._activateDoorbell(profileId);
      host.appendChild(btn);
    }
  }

  _syncDoorbellLayout() {
    const layer = this.shadowRoot.getElementById('dockDoorbell');
    if (!layer || !this._doorbell) return;
    layer.classList.toggle('compact', Boolean(this._rt && this._rt.hasActiveSession()));
    layer.setAttribute('aria-modal', this._rt && this._rt.hasActiveSession() ? 'false' : 'true');
  }

  _doorbellName() {
    const hass = this._rt && this._rt.state && this._rt.state._hass;
    const entities = this._doorbell ? [this._doorbell.camera_entity, this._doorbell.image_entity] : [];
    for (const entity of entities) {
      const state = hass && hass.states && hass.states[entity];
      const name = state && state.attributes && state.attributes.friendly_name;
      if (name) return name;
    }
    return caT('Türklingel');
  }

  _doorbellPicture() {
    if (this._rt) this._rt.refreshGlobalHass();
    const hass = this._rt && this._rt.state && this._rt.state._hass;
    if (!hass || !this._doorbell) return '';
    const entities = [this._doorbell.image_entity, this._doorbell.camera_entity];
    for (const entity of entities) {
      const state = hass.states && hass.states[entity];
      if (!state || (
        entity === this._doorbell.image_entity
        && ['unknown', 'unavailable'].includes(state.state)
      )) continue;
      const path = state && state.attributes && state.attributes.entity_picture;
      if (path) return hass.hassUrl ? hass.hassUrl(path) : path;
    }
    return '';
  }

  _updateDoorbellPoster() {
    if (!this._doorbell) return;
    const img = this.shadowRoot.querySelector('.doorbell-poster');
    const url = this._doorbellPicture();
    if (!img || !url) return;
    img.onerror = () => {
      const camera = this._doorbell && this._doorbell.camera_entity;
      const state = camera && this._rt?.state?._hass?.states?.[camera];
      const path = state && state.attributes && state.attributes.entity_picture;
      if (!path || img.dataset.cameraFallback === '1') return;
      img.dataset.cameraFallback = '1';
      img.src = this._rt.state._hass.hassUrl
        ? this._rt.state._hass.hassUrl(path)
        : path;
    };
    const sep = url.includes('?') ? '&' : '?';
    img.src = `${url}${sep}ca=${Date.now()}`;
  }

  async _mountDoorbellPlayer(useCameraFallback = false) {
    if (!this._doorbell) return;
    const host = this.shadowRoot.querySelector('.doorbell-player');
    if (!host) return;
    host.replaceChildren();
    const player = document.createElement('webrtc-camera');
    const streamConfig = this._doorbell.stream && !useCameraFallback
      ? { url: this._doorbell.stream }
      : { entity: this._doorbell.camera_entity };
    player.setConfig({
      ...streamConfig,
      mode: 'webrtc,mse',
      media: 'video',
      muted: true,
      background: true,
      intersection: 0,
      ui: false,
    });
    const hass = this._rt && this._rt.state && this._rt.state._hass;
    if (hass) player.hass = hass;
    this._doorbellPlayer = player;
    host.appendChild(player);
    this._doorbellStarted = Date.now();
    player.addEventListener('playing', () => this._doorbellLive(), true);
    clearInterval(this._doorbellWatch);
    this._doorbellWatch = setInterval(() => this._watchDoorbellPlayer(), 300);
  }

  _watchDoorbellPlayer() {
    if (!this._doorbell || !this._doorbellPlayer) return;
    const player = this._doorbellPlayer;
    const video = player.querySelector('video') || (player.shadowRoot && player.shadowRoot.querySelector('video'));
    const quality = video && video.getVideoPlaybackQuality ? video.getVideoPlaybackQuality() : null;
    const frameCount = quality && quality.totalVideoFrames ? quality.totalVideoFrames : 0;
    const current = video && (video.currentTime || 0);
    if ((frameCount > 0 && frameCount !== this._doorbellLastFrame) || (current > 0.1 && video.readyState >= 2)) {
      this._doorbellLive();
      return;
    }
    if (Date.now() - (this._doorbellStarted || 0) > 8000) {
      if (this._doorbell.stream && !this._doorbellCameraFallback) {
        this._doorbellCameraFallback = true;
        this._setDoorbellStatus(caT('Direkte HA-Kamera wird verbunden …'));
        this._mountDoorbellPlayer(true);
        return;
      }
      this._setDoorbellStatus(caT('Livebild noch nicht verfügbar – Standbild bleibt aktiv'));
    }
  }

  _doorbellLive() {
    const media = this.shadowRoot.querySelector('.doorbell-media');
    if (!media || (media.dataset.phase === 'live')) return;
    const video = this._doorbellPlayer && (
      this._doorbellPlayer.querySelector('video')
      || (this._doorbellPlayer.shadowRoot && this._doorbellPlayer.shadowRoot.querySelector('video'))
    );
    const quality = video && video.getVideoPlaybackQuality ? video.getVideoPlaybackQuality() : null;
    if (quality && quality.totalVideoFrames) this._doorbellLastFrame = quality.totalVideoFrames;
    media.dataset.phase = 'live';
    this._setDoorbellStatus(caT('Live'));
    performance.mark?.(`chatassistant-doorbell-live-${this._doorbell.event_id}`);
  }

  _setDoorbellStatus(text) {
    const status = this.shadowRoot.querySelector('.doorbell-status');
    if (status) status.textContent = text;
  }

  async _unlockDoorbell() {
    if (!this._doorbell || this._doorbellUnlocking) return;
    const confirmed = await caDialog(this.shadowRoot, {
      title: caT('Tür öffnen?'),
      message: caT('Der Türsummer wird jetzt für 5 Sekunden ausgelöst. Öffne nur, wenn die Person am Eingang eindeutig bekannt ist.'),
      confirmText: caT('Tür öffnen'),
      cancelText: caT('Nicht öffnen'),
      danger: true,
    });
    if (!confirmed || !this._doorbell || this._doorbellUnlocking) return;
    const event = this._doorbell;
    const hass = this._rt && this._rt.state && this._rt.state._hass;
    if (!hass || !event.unlock_script) {
      caToast(this.shadowRoot, caT('Türöffner-Skript ist nicht konfiguriert.'), 'error');
      return;
    }
    this._doorbellUnlocking = true;
    const btn = this.shadowRoot.getElementById('doorbellOpen');
    if (btn) btn.disabled = true;
    try {
      await hass.callService('script', 'turn_on', { entity_id: event.unlock_script });
      caToast(this.shadowRoot, caT('Türsummer ausgelöst.'), 'success');
      this._setDoorbellStatus(caT('Türsummer ausgelöst'));
      performance.mark?.(`chatassistant-doorbell-unlock-${event.event_id}`);
      setTimeout(() => this.closeDoorbell(), 3500);
    } catch (err) {
      this._doorbellUnlocking = false;
      if (btn) btn.disabled = false;
      caToast(this.shadowRoot, caT('Türöffner hat nicht reagiert: {0}', err.message || err), 'error', 6500);
    }
  }

  closeDoorbell(clearState = true, closeAll = false) {
    const profileId = this._doorbell && (this._doorbell.profile_id || this._doorbell.event_id);
    if (profileId && this._doorbellEvents) this._doorbellEvents.delete(profileId);
    if (closeAll && this._doorbellEvents) this._doorbellEvents.clear();
    this._stopDoorbellPlayer();
    this._doorbell = null;
    const next = this._doorbellEvents && [...this._doorbellEvents.keys()][0];
    if (next) {
      this._activateDoorbell(next);
      return;
    }
    const layer = this.shadowRoot && this.shadowRoot.getElementById('dockDoorbell');
    if (layer) {
      layer.hidden = true;
      layer.replaceChildren();
    }
    if (clearState && this._rt) this._rt.state._doorbell = null;
  }

  _stopDoorbellPlayer() {
    clearInterval(this._doorbellPosterTimer);
    clearInterval(this._doorbellWatch);
    clearTimeout(this._doorbellTimer);
    this._doorbellPosterTimer = null;
    this._doorbellWatch = null;
    this._doorbellTimer = null;
    this._doorbellCameraFallback = false;
    if (this._doorbellPlayer) {
      this._doorbellPlayer.remove();
      this._doorbellPlayer = null;
    }
  }

  setMode(mode) {
    this.mode = mode;
    this.sync();
  }

  _firstRemoteVideoStream() {
    const st = this._rt && this._rt.state;
    if (!st) return null;
    if (!st._isConference) return st._remoteStream || null;
    for (const info of st._remoteStreams.values()) {
      if (info && info.stream) return info.stream;
    }
    return null;
  }

  _wireDrag(pip) {
    const head = pip.querySelector('.dock-head');
    if (!head) return;
    head.onpointerdown = (ev) => {
      if (ev.target.closest('button')) return;
      this._dragging = true;
      const rect = pip.getBoundingClientRect();
      this._dragStart = { x: ev.clientX - rect.left, y: ev.clientY - rect.top };
      head.setPointerCapture(ev.pointerId);
    };
    head.onpointermove = (ev) => {
      if (!this._dragging || !this._dragStart) return;
      const x = Math.max(8, Math.min(window.innerWidth - pip.offsetWidth - 8, ev.clientX - this._dragStart.x));
      const y = Math.max(8, Math.min(window.innerHeight - pip.offsetHeight - 8, ev.clientY - this._dragStart.y));
      pip.style.left = `${x}px`;
      pip.style.top = `${y}px`;
      pip.style.right = 'auto';
      pip.style.bottom = 'auto';
    };
    const finish = (ev) => {
      if (!this._dragging) return;
      this._dragging = false;
      try { head.releasePointerCapture(ev.pointerId); } catch (_e) {}
      const rect = pip.getBoundingClientRect();
      const midX = rect.left + rect.width / 2;
      const midY = rect.top + rect.height / 2;
      const corner = `${midY < window.innerHeight / 2 ? 't' : 'b'}${midX < window.innerWidth / 2 ? 'l' : 'r'}`;
      this._corner = corner;
      safeSetStorage('chatassistant_dock_corner', corner);
      pip.style.left = '';
      pip.style.top = '';
      pip.style.right = '';
      pip.style.bottom = '';
      pip.className = `dock-pip corner-${corner}`;
    };
    head.onpointerup = finish;
    head.onpointercancel = finish;
  }

  _bindMedia() {
    const pip = this.shadowRoot.getElementById('dockPip');
    const st = this._rt && this._rt.state;
    if (!pip || pip.hidden || !st) return;
    const remoteEl = pip.querySelector('#dockRemoteVideo');
    const localEl = pip.querySelector('#dockLocalVideo');
    const rStream = this._firstRemoteVideoStream();
    if (remoteEl && rStream) {
      if (remoteEl.srcObject !== rStream) remoteEl.srcObject = rStream;
      remoteEl.muted = this._speakerMuted;
      remoteEl.play().catch(() => {});
    }
    if (localEl && st._webrtc && st._webrtc._localStream) {
      if (localEl.srcObject !== st._webrtc._localStream) localEl.srcObject = st._webrtc._localStream;
      localEl.play().catch(() => {});
    }
    // The video element already plays the first remote stream: no extra audio for it
    this._syncCallAudio(rStream, Boolean(remoteEl && rStream));
  }

  _syncCallAudio(primaryVideoStream = null, hasVideo = false) {
    const pool = this.shadowRoot.getElementById('dockCallAudioPool');
    const st = this._rt && this._rt.state;
    if (!pool) return;
    if (this.mode !== 'pip' || !st || !st._call) {
      for (const el of pool.querySelectorAll('audio')) {
        el.pause();
        el.srcObject = null;
      }
      pool.innerHTML = '';
      return;
    }
    const streams = [];
    if (st._isConference) {
      for (const [peerId, info] of st._remoteStreams.entries()) {
        if (!info || !info.stream) continue;
        if (hasVideo && info.stream === primaryVideoStream) continue;
        streams.push({ key: peerId, stream: info.stream });
      }
    } else if (st._remoteStream && (!hasVideo || st._remoteStream !== primaryVideoStream)) {
      streams.push({ key: st._call.peerId || 'peer', stream: st._remoteStream });
    }
    if (!streams.length) {
      for (const el of pool.querySelectorAll('audio')) {
        el.pause();
        el.srcObject = null;
      }
      pool.innerHTML = '';
      return;
    }
    const pref = caDevicePref('audiooutput');
    const keep = new Set(streams.map((s) => s.key));
    for (const el of [...pool.querySelectorAll('audio')]) {
      if (!keep.has(el.dataset.peerKey)) {
        el.pause();
        el.srcObject = null;
        el.remove();
      }
    }
    for (const { key, stream } of streams) {
      let el = [...pool.querySelectorAll('audio')].find((a) => a.dataset.peerKey === key);
      if (!el) {
        el = document.createElement('audio');
        el.dataset.peerKey = key;
        el.autoplay = true;
        el.playsInline = true;
        pool.appendChild(el);
      }
      if (el.srcObject !== stream) el.srcObject = stream;
      const peerMuted = st._peerLocalMuted && st._peerLocalMuted.get(key);
      const peerVol = st._peerVolumes && st._peerVolumes.get(key);
      el.muted = Boolean(this._speakerMuted || peerMuted);
      if (typeof peerVol === 'number') el.volume = Math.max(0, Math.min(1, peerVol));
      if (pref && pref.id && typeof el.setSinkId === 'function') el.setSinkId(pref.id).catch(() => {});
      el.play().catch(() => {});
    }
  }

  _renderRing(layer, { st, eng, call, phoneCall, isPhone }) {
    const full = caRingStyle() === 'full';
    const wasHidden = layer.hidden;
    const name = isPhone ? (eng ? eng._phoneCallLabel(phoneCall) : caT('Festnetz')) : (call.peerName || caT('Anruf'));
    let sub;
    if (isPhone) {
      sub = phoneCall.number && phoneCall.number !== name ? caT('Festnetz · {0}', phoneCall.number) : caT('Festnetz');
    } else if (call.is_room) {
      sub = call.mode === 'video' ? caT('Video-Anruf über den Raum') : caT('Anruf über den Raum');
    } else {
      sub = call.mode === 'video' ? caT('Video-Anruf') : caT('Sprachanruf');
    }
    const caller = !isPhone ? (st._stations || []).find((x) => x.station_id === call.peerId) : null;
    const photo = caller && caRingPhotoEnabled() && typeof caller.picture === 'string' && caller.picture.startsWith('/')
      ? caller.picture : '';
    const initials = `<span class="ring-avatar" style="background:${caMsgAvatarColor(name)}">${caEscape(caMsgInitials(name))}</span>`;
    const avatar = isPhone
      ? `<span class="ring-avatar" style="background:#2563eb"><ha-icon icon="mdi:phone-classic"></ha-icon></span>`
      : (photo
        ? `<span class="ring-avatar photo" style="background:${caMsgAvatarColor(name)}"><img src="${caEscape(photo)}" alt="" data-initials="${caEscape(caMsgInitials(name))}"></span>`
        : initials);
    const act = (id, cls, icon, label) => `<button type="button" class="ring-act ${cls}" id="${id}" aria-label="${caEscape(label)}"><span class="ring-round"><ha-icon icon="${icon}"></ha-icon></span>${caEscape(label)}</button>`;
    const replies = isPhone ? [] : [caT('Ich rufe gleich zurück.'), caT('Bin gerade beschäftigt.'), caT('Schreib mir bitte.')];
    layer.className = `dock-ring-layer${full ? ' full' : ''}`;
    layer.setAttribute('aria-modal', full ? 'true' : 'false');
    layer.innerHTML = `
      <div class="ring-panel">
        <div class="ring-top">
          ${avatar}
          <div class="ring-text">
            <div class="ring-name">${caEscape(name)}</div>
            <div class="ring-sub">${caEscape(sub)} · ${caT('klingelt …')}</div>
          </div>
          <button type="button" class="ring-min" id="ringMin" title="${caT('Verkleinern (Esc)')}" aria-label="${caT('Verkleinern')}"><ha-icon icon="mdi:window-minimize"></ha-icon></button>
        </div>
        <div class="ring-actions">
          ${!isPhone && call.mode === 'video' ? act('ringVideo', 'accept', 'mdi:video', caT('Video')) : ''}
          ${act('ringAudio', 'accept', 'mdi:phone', caT('Annehmen'))}
          ${act('ringReject', 'hangup', 'mdi:phone-hangup', caT('Ablehnen'))}
        </div>
        ${replies.length ? `<div class="ring-replies">${replies.map((r, i) => `<button type="button" class="ring-reply" data-ring-reply="${i}">${caEscape(r)}</button>`).join('')}</div>` : ''}
      </div>`;
    layer.hidden = false;
    const img = layer.querySelector('.ring-avatar.photo img');
    // Broken or deleted picture: fall back to the initials
    if (img) img.onerror = () => { const box = img.parentElement; box.classList.remove('photo'); box.textContent = img.dataset.initials || '?'; };
    const on = (id, fn) => { const el = layer.querySelector(`#${id}`); if (el) el.onclick = fn; };
    on('ringMin', () => { this._ringMinKey = this._ringKey; this.sync(); });
    on('ringVideo', () => eng && eng._acceptCall(true));
    on('ringAudio', () => {
      if (isPhone) {
        if (st._phone) {
          st._phone.answer();
          if (st._hass) st._hass.callWS({ type: 'chatassistant/phone/answered', station_id: st._stationId }).catch(() => {});
        }
      } else if (eng) {
        eng._acceptCall(false);
      }
    });
    on('ringReject', () => {
      if (isPhone) { if (st._phone) st._phone.hangup(); } else if (eng) eng._rejectCall();
    });
    layer.querySelectorAll('[data-ring-reply]').forEach((btn) => {
      btn.onclick = () => { if (eng) eng._sendQuickReply(replies[Number(btn.dataset.ringReply)]); };
    });
    // Full screen takes the focus; the small card must not steal it from
    // whatever the user is typing on the page
    if (full && wasHidden) {
      const first = layer.querySelector('.ring-act.accept');
      if (first) first.focus();
    }
  }

  sync() {
    const rt = this._rt;
    if (!rt) return;
    this._syncDoorbellLayout();
    const pip = this.shadowRoot.getElementById('dockPip');
    const exp = this.shadowRoot.getElementById('dockExpanded');
    const slot = this.shadowRoot.getElementById('dockExpandedSlot');
    const hasSession = rt.hasActiveSession();
    const visibleCards = rt.visibleCallCards().filter((c) => !c._isDockExpanded);
    const ringLayer = this.shadowRoot.getElementById('dockRing');
    if (ringLayer && !ringLayer.hidden) {
      ringLayer.hidden = true;
      ringLayer.innerHTML = '';
    }

    if (!hasSession) {
      this.mode = 'hidden';
      if (this.expandedCard) {
        this.expandedCard.remove();
        this.expandedCard = null;
      }
      pip.hidden = true;
      pip.innerHTML = '';
      exp.hidden = true;
      this._syncCallAudio();
      clearInterval(this._timer);
      this._timer = null;
      return;
    }

    if (visibleCards.length > 0) {
      // A visible dashboard card is already hosting the call stage
      if (this.mode === 'expanded' && this.expandedCard) {
        this.expandedCard.remove();
        this.expandedCard = null;
      }
      this.mode = 'hidden';
      pip.hidden = true;
      exp.hidden = true;
      this._syncCallAudio();
      clearInterval(this._timer);
      this._timer = null;
      return;
    }

    if (this.mode === 'hidden') this.mode = 'pip';

    if (this.mode === 'expanded') {
      pip.hidden = true;
      exp.hidden = false;
      this._syncCallAudio();
      if (!this.expandedCard) {
        const card = document.createElement('chatassistant-card');
        card.dataset.caDockExpanded = '1';
        card._isDockExpanded = true;
        const cfg = { ...(rt.state._originConfig || { title: 'ChatAssistant', layout: 'detail' }), layout: 'detail', _dockExpanded: true };
        card.setConfig(cfg);
        if (rt.state._hass) card.hass = rt.state._hass;
        slot.innerHTML = '';
        slot.appendChild(card);
        this.expandedCard = card;
      } else {
        this.expandedCard._updateView();
      }
      const btnOrigin = this.shadowRoot.getElementById('btnDockToOrigin');
      if (btnOrigin) btnOrigin.hidden = !rt.state._originPath;
      return;
    }

    // Floating PiP mode
    exp.hidden = true;
    if (this.expandedCard) {
      this.expandedCard.remove();
      this.expandedCard = null;
    }
    pip.hidden = false;

    const st = rt.state;
    const eng = rt.engine;
    const call = st._call;
    const phoneCall = st._phone && st._phone.call;
    const isDirectChat = !call && !phoneCall && Boolean(st._directChat);
    const isPhone = !call && Boolean(phoneCall);
    const ringing = (call && call.state === 'ringing') || (phoneCall && phoneCall.state === 'ringing');

    // G3: an incoming call shows the ring card until it is answered,
    // declined or minimised (then the usual small PiP takes over)
    // The call object itself is the key: every new ring is a new object,
    // so minimising one call never hides the next one from the same peer
    this._ringKey = ringing ? (call || phoneCall) : null;
    if (!ringing) this._ringMinKey = null;
    if (ringing && ringLayer && this._ringMinKey !== this._ringKey) {
      pip.hidden = true;
      pip.innerHTML = '';
      this._renderRing(ringLayer, { st, eng, call, phoneCall, isPhone });
      return;
    }
    const hasVideo = Boolean(call && (call.mode === 'video' || st._isConference) && call.state === 'connected');
    const muted = isPhone ? Boolean(phoneCall && phoneCall.muted) : Boolean(st._isMuted);
    const hasSpeakerMute = hasVideo || (!ringing && !isPhone && call);
    const title = call
      ? (st._isConference ? caT('Hauskonferenz ({0})', st._remoteStreams.size + 1) : (call.peerName || caT('Anruf')))
      : (isDirectChat ? `Chat · ${st._directChat.name || caT('Kontakt')}` : (eng ? eng._phoneCallLabel(phoneCall) : caT('Festnetz')));
    const timerText = isDirectChat
      ? 'E2EE'
      : (ringing
      ? caT('Klingelt …')
      : (call ? (call.state === 'calling' ? caT('Ruft …') : (eng ? eng._callClockText() : '0:00'))
        : `${phoneCall && phoneCall.held ? caT('Gehalten · ') : ''}${phoneCall && phoneCall.answered ? caDuration(Math.round((Date.now() - phoneCall.answered) / 1000)) : caT('Wählt …')}`));
    const held = Boolean(isPhone && phoneCall && phoneCall.held);
    const browserPipOk = hasVideo && typeof document !== 'undefined' && document.pictureInPictureEnabled;

    pip.className = `dock-pip corner-${this._corner}`;
    pip.innerHTML = `
      <div class="dock-head" title="${caT('Zum Verschieben ziehen')}">
        <span class="dock-dot ${ringing ? 'ring' : ''}"></span>
        <span class="dock-title">${caEscape(title)}</span>
        <span class="dock-clock" id="dockTimer">${caEscape(timerText)}</span>
      </div>
      ${hasVideo ? `
        <div class="dock-video-wrap">
          <video id="dockRemoteVideo" autoplay playsinline></video>
          <video id="dockLocalVideo" autoplay playsinline muted></video>
        </div>` : ''}
      <div class="dock-actions">
        ${isDirectChat ? `
          <button type="button" class="dock-btn" id="dockExpand" title="${caT('Chat öffnen')}" aria-label="${caT('Chat öffnen')}"><ha-icon icon="mdi:message-lock-outline"></ha-icon></button>
          <button type="button" class="dock-btn hangup" id="dockChatClose" title="${caT('Chat schließen')}" aria-label="${caT('Chat schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
        ` : ringing && !isPhone ? `
          ${call.mode === 'video' ? `<button type="button" class="dock-btn accept" id="dockAcceptVideo" title="${caT('Mit Video annehmen')}" aria-label="${caT('Mit Video annehmen')}"><ha-icon icon="mdi:video"></ha-icon></button>` : ''}
          <button type="button" class="dock-btn accept" id="dockAcceptAudio" title="${caT('Mit Ton annehmen')}" aria-label="${caT('Mit Ton annehmen')}"><ha-icon icon="mdi:phone"></ha-icon></button>
          <button type="button" class="dock-btn hangup" id="dockReject" title="${caT('Ablehnen')}" aria-label="${caT('Ablehnen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
        ` : ringing && isPhone ? `
          <button type="button" class="dock-btn accept" id="dockPhoneAnswer" title="${caT('Festnetz annehmen')}" aria-label="${caT('Annehmen')}"><ha-icon icon="mdi:phone"></ha-icon></button>
          <button type="button" class="dock-btn hangup" id="dockHangup" title="${caT('Ablehnen')}" aria-label="${caT('Ablehnen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
        ` : `
          <button type="button" class="dock-btn ${muted ? 'off' : ''}" id="dockMute" title="${muted ? caT('Mikrofon einschalten') : caT('Stummschalten')}" aria-label="${caT('Stummschalten')}"><ha-icon icon="mdi:${muted ? 'microphone-off' : 'microphone'}"></ha-icon></button>
          ${isPhone && phoneCall.state === 'active' ? `<button type="button" class="dock-btn ${held ? 'off' : ''}" id="dockHold" title="${held ? caT('Gespräch fortsetzen') : caT('Halten')}" aria-label="${caT('Halten')}"><ha-icon icon="mdi:${held ? 'play' : 'pause'}"></ha-icon></button>` : ''}
          ${hasSpeakerMute ? `<button type="button" class="dock-btn ${this._speakerMuted ? 'off' : ''}" id="dockSpeaker" title="${this._speakerMuted ? caT('Ton einschalten') : caT('Ton stumm')}" aria-label="Ton"><ha-icon icon="mdi:${this._speakerMuted ? 'volume-off' : 'volume-high'}"></ha-icon></button>` : ''}
          ${browserPipOk ? `<button type="button" class="dock-btn" id="dockBrowserPip" title="${caT('Browser Picture-in-Picture')}" aria-label="Picture-in-Picture"><ha-icon icon="mdi:picture-in-picture-bottom-right"></ha-icon></button>` : ''}
          <button type="button" class="dock-btn" id="dockExpand" title="${caT('Vergrößern')}" aria-label="${caT('Vergrößern')}"><ha-icon icon="mdi:arrow-expand"></ha-icon></button>
          ${st._originPath ? `<button type="button" class="dock-btn" id="dockOrigin" title="${caT('Zurück zur Karte')}" aria-label="${caT('Zur Karte')}"><ha-icon icon="mdi:home-outline"></ha-icon></button>` : ''}
          <button type="button" class="dock-btn hangup" id="dockHangup" title="${caT('Auflegen')}" aria-label="${caT('Auflegen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
        `}
      </div>
    `;

    this._wireDrag(pip);
    this._bindMedia();

    const on = (id, fn) => { const el = pip.querySelector(`#${id}`); if (el) el.onclick = fn; };
    on('dockAcceptVideo', () => eng && eng._acceptCall(true));
    on('dockAcceptAudio', () => eng && eng._acceptCall(false));
    on('dockReject', () => eng && eng._rejectCall());
    on('dockPhoneAnswer', () => {
      if (st._phone) {
        st._phone.answer();
        if (st._hass) st._hass.callWS({ type: 'chatassistant/phone/answered', station_id: st._stationId }).catch(() => {});
      }
    });
    on('dockMute', () => {
      if (isPhone && st._phone) st._phone.toggleMute();
      else if (eng) eng._toggleMute();
      this.sync();
    });
    on('dockHold', () => {
      if (eng) eng._phoneToggleHold();
      this.sync();
    });
    on('dockSpeaker', () => {
      this._speakerMuted = !this._speakerMuted;
      this.sync();
    });
    on('dockBrowserPip', () => {
      const vid = pip.querySelector('#dockRemoteVideo');
      if (vid && vid.requestPictureInPicture) vid.requestPictureInPicture().catch(() => {});
    });
    on('dockExpand', () => this.setMode('expanded'));
    on('dockOrigin', () => rt.navigateToOrigin());
    on('dockChatClose', () => {
      if (eng) eng._closeDirectChat();
    });
    on('dockHangup', () => {
      if (isPhone && st._phone) st._phone.hangup();
      else if (eng) eng._terminateCall();
    });

    if (!isDirectChat && !this._timer) {
      this._timer = setInterval(() => {
        const t = this.shadowRoot.getElementById('dockTimer');
        if (!t || !this._rt || !this._rt.hasActiveSession()) {
          clearInterval(this._timer);
          this._timer = null;
          return;
        }
        const c = this._rt.state._call;
        const p = this._rt.state._phone && this._rt.state._phone.call;
        if (c && c.state === 'connected' && this._rt.engine) {
          t.textContent = this._rt.engine._callClockText();
        } else if (p && p.answered) {
          t.textContent = caDuration(Math.round((Date.now() - p.answered) / 1000));
        }
      }, 1000);
    }
  }
}

if (!customElements.get('chatassistant-dock')) {
  customElements.define('chatassistant-dock', ChatAssistantDock);
}

class ChatAssistantCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    caKeyActivate(this.shadowRoot);
    // Tooltips do not exist on touch screens: a tap on a version chip
    // shows its explanation instead (v2.49.0)
    this.shadowRoot.addEventListener('click', (ev) => {
      const more = ev.target && ev.target.closest ? ev.target.closest('[data-row-more]') : null;
      if (more) {
        ev.stopPropagation();
        const key = more.getAttribute('data-row-more');
        this._openRow = this._openRow === key ? null : key;
        this.shadowRoot.querySelectorAll('.ca-row-actions.collapsible').forEach((box) => {
          const btn = box.querySelector(':scope > [data-row-more]');
          const open = Boolean(btn) && btn.getAttribute('data-row-more') === this._openRow;
          box.classList.toggle('open', open);
          if (btn) {
            btn.setAttribute('aria-expanded', String(open));
            const icon = btn.querySelector('ha-icon');
            if (icon) icon.setAttribute('icon', open ? 'mdi:close' : 'mdi:dots-vertical');
          }
        });
        return;
      }
      const chip = ev.target && ev.target.closest ? ev.target.closest('.ca-ver-chip') : null;
      if (!chip) return;
      ev.stopPropagation();
      caToast(this.shadowRoot, chip.getAttribute('title') || '', chip.classList.contains('critical') ? 'error' : 'info', 8000);
    });

    this._rt = caGetRuntime();
    this._localState = null;
    this._cardHass = null;
    this._isPreview = false;
    this._isEngineHost = false;
    this._isDockExpanded = false;
    this._config = {};
    this._rendered = false;
    this._currentTab = 'stations';
    this._layout = 'detail';
    this._isTileExpanded = false;
    this._tileCollapsedInCall = false;
    this._loopback = new AudioLoopbackTester();
    this._loopbackStatus = '';
  }

  _isPreviewMode() {
    return Boolean(this._isPreview || caIsPreviewCard(this));
  }

  _isEngine() {
    return Boolean(this._isEngineHost || (this.dataset && this.dataset.caEngine === '1'));
  }

  _stateBag() {
    if (this._isPreviewMode() || !this._rt) {
      if (!this._localState) this._localState = caMakeInitialState();
      return this._localState;
    }
    return this._rt.state;
  }

  _uiRoot() {
    if (this._isPreviewMode()) return this.shadowRoot;
    if (this._rt) return this._rt.activeUiRoot(this);
    return this.shadowRoot;
  }

  _broadcastSync(method, ...args) {
    if (this._isEngine()) {
      if (this._rt) {
        this._rt.broadcastUi(method, ...args);
        this._rt.syncDock();
      }
      return true;
    }
    if (this._rt && !this._rt._inBroadcast && !this._isPreviewMode()) {
      this._rt.broadcastUi(method, ...args);
      this._rt.syncDock();
      return true;
    }
    return false;
  }

  static getStubConfig(hass) {
    return {
      title: 'ChatAssistant',
      layout: 'detail',
    };
  }

  getCardSize() {
    if (this._layout === 'tile') return 1;
    if (this._layout === 'panel') return 8;
    return 4;
  }

  setConfig(config) {
    if (!config) throw new Error(caT('Ungültige Konfiguration'));
    this._config = {
      title: 'ChatAssistant',
      layout: 'detail',
      ...config,
    };
    this._layout = this._config.layout || 'detail';
    this._isDockExpanded = Boolean(this._config._dockExpanded || (this.dataset && this.dataset.caDockExpanded === '1'));
    if (caIsPreviewCard({ _config: this._config }) || caIsPreviewCard(this)) {
      this._isPreview = true;
    }

    if (!this._isPreviewMode() && !this._isEngine()) {
      if (this._config.station_id) this._stationId = this._config.station_id;
      // A name in the card setup applies to every device showing this
      // dashboard: a name set by hand on the device wins over it
      if (this._config.station_name && this._config.station_name !== 'Wandstation' && !this._stationNameManual) {
        this._stationName = this._config.station_name;
        this._stationNameAuto = false;
      }
      if (this._transcription) this._transcription.configure(this._config.transcription || 'auto');

      safeSetStorage('chatassistant_station_id', this._stationId);
      safeSetStorage('chatassistant_station_name', this._stationName);
      safeSetStorage('chatassistant_station_name_auto', this._stationNameAuto ? '1' : '');

      if (this._config.room_id) {
        this._roomId = this._config.room_id;
        safeSetStorage('chatassistant_room_id', this._roomId);
      }
      if (this._config.room_name) {
        this._roomName = this._config.room_name;
        safeSetStorage('chatassistant_room_name', this._roomName);
      }
      if (this._rt) this._rt.captureConfig(this._config, false);
    }

    this._render();
  }

  set hass(hass) {
    caSetLang(hass);
    this._cardHass = hass;
    if (this._isPreviewMode()) {
      this._stateBag()._hass = hass;
      return;
    }
    if (this._rt && (this._rt.booted || this.isConnected)) {
      this._rt.setHass(hass);
      if (this.isConnected && !this._isEngine()) {
        this._rt.attachCard(this, hass, this._config);
      }
    }
  }

  connectedCallback() {
    if (this._isEngine()) {
      this._isEngineHost = true;
      return;
    }
    if (caIsPreviewCard(this)) {
      this._isPreview = true;
      if (this._cardHass) this._stateBag()._hass = this._cardHass;
      this._render();
      return;
    }
    if (this.dataset && this.dataset.caDockExpanded === '1') {
      this._isDockExpanded = true;
    }
    if (this._rt) {
      this._rt.attachCard(this, this._cardHass || this._hass, this._config);
    }
    if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
      if (!this._onDeviceChange) this._onDeviceChange = () => this._handleDeviceChange();
      navigator.mediaDevices.addEventListener('devicechange', this._onDeviceChange);
      this._snapshotDevices();
    }
    if (this._rendered) {
      this._updateView();
    } else {
      this._render();
    }
  }

  // TURN relay credentials (Nabu Casa) expire: fetch fresh ones regularly (v2.34.1)
  _startIceRefresh() {
    if (this._iceTimer) return;
    this._iceTimer = setInterval(() => this._refreshIce(), 30 * 60 * 1000);
  }

  async _refreshIce() {
    if (!this._hass || !this._hass.connection || !this._webrtc) return;
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: 'chatassistant/ice_servers' });
      if (res && res.ice_servers) this._webrtc.setIceServers(res.ice_servers);
    } catch (err) {
      if (err && err.code === 'unknown_command') {
        clearInterval(this._iceTimer);
        this._iceTimer = null;
      }
    }
  }

  disconnectedCallback() {
    if (this._onDeviceChange && navigator.mediaDevices && navigator.mediaDevices.removeEventListener) {
      navigator.mediaDevices.removeEventListener('devicechange', this._onDeviceChange);
    }
    this._stopDevicePreview();
    if (this._loopback) {
      try { this._loopback.stop(); } catch (_e) {}
    }

    if (this._isPreviewMode()) return;

    // Only the hidden persistent engine card (on tab/window close) tears down active calls & sockets.
    if (this._isEngine()) {
      clearInterval(this._iceTimer);
      this._iceTimer = null;
      clearTimeout(this._dndTimer);
      this._dndTimer = null;
      this._phoneStop();
      if (!this._modulesReady) return;
      if (this._call) {
        try {
          this._terminateCall();
        } catch (err) {
          console.warn('[ChatAssistant] Hangup on leave failed:', err);
        }
      }
      this._modulesReady = false;
      if (this._audioSynth) this._audioSynth.stop();
      if (this._transcription) this._transcription.stop();
      if (this._webrtc) this._webrtc.close();
      if (this._roomClient) {
        this._roomClient.disconnect();
        this._roomClient = null;
      }
      if (this._signaling) {
        this._signaling.destroy();
        this._signaling = null;
      }
      if (this._messengerEl) {
        this._messengerEl.destroy();
        this._messengerEl = null;
      }
      this._messengerAvailable = false;
      clearTimeout(this._messengerRetry);
      this._messengerRetry = null;
      this._call = null;
      this._isConference = false;
      return;
    }

    // Normal dashboard/popup/dock card leaving DOM: hand UI back to runtime dock without dropping active calls.
    if (this._rt) this._rt.detachCard(this);
  }

  _initModules() {
    if (this._modulesReady) return;
    this._modulesReady = true;
    if (!this._audioSynth) {
      this._audioSynth = new AudioSynthesizer();
      this._audioSynth.loadTone = (id) => this._hass.fetchWithAuth(`/api/chatassistant/ringtones/${encodeURIComponent(id)}`);
    }
    if (!this._chatCrypto) this._chatCrypto = new CaChatE2ee(this._stationId);
    const publicKeyPromise = this._chatCrypto.publicKey().catch((err) => {
      console.warn('[ChatAssistant] E2EE chat unavailable:', err);
      return null;
    });
    this._signaling = new SignalingClient(
      this._hass,
      this._stationId,
      this._stationName,
      (event) => this._onSignalingEvent(event),
      this._isDnd,
      () => Boolean(this._rt && this._rt.hasActiveSession()),
      publicKeyPromise
    );

    this._webrtc = new WebRTCManager(
      (peerId, remoteStream, peerName) => this._onRemoteStream(peerId, remoteStream, peerName),
      (peerId, candidate) => {
        if (this._isConference) {
          if (this._signaling) {
            this._signaling.sendIceCandidate(peerId, candidate).catch(() => {});
          }
        } else if (this._call) {
          if (this._call.is_room && this._roomClient) {
            this._roomClient.sendSignal('CANDIDATE', { candidate });
          } else if (this._signaling) {
            this._signaling.sendIceCandidate(this._call.peerId, candidate).catch(() => {});
          }
        }
      },
      (peerId, why) => this._onRemoteStreamEnded(peerId, why)
    );
    this._webrtc.onRenegotiate = (peerId, desc) => this._sendRenegotiation(peerId, desc);
    this._webrtc.onPeerState = (peerId, state) => this._onPeerConnState(peerId, state);
    this._faceFx = new CaFaceFxEngine((state) => {
      this._faceFxLoading = state === 'loading';
      this._renderFaceFxUi();
    });
    this._webrtc._onRawVideoChange = (rawTrack) => {
      if (this._faceFx && this._faceEffect !== 'none') {
        this._faceFx.updateSourceTrack(rawTrack);
      }
    };

    this._transcription = new TranscriptionEngine({
      getHass: () => this._hass,
      onChange: () => this._rt && this._rt.broadcastUi('_updateSubtitles'),
      onLocal: (text, isFinal) => {
        if (!this._call) return;
        if (this._call.is_room && this._roomClient) {
          this._roomClient.sendSignal('TRANSCRIPTION', { text, is_final: isFinal });
        } else if (this._signaling) {
          this._signaling.sendTranscription(this._call.peerId, text, isFinal).catch(() => {});
        }
      },
    });
    this._transcription.configure((this._originConfig && this._originConfig.transcription) || this._config.transcription || 'auto');
    this._phoneTranscriber = new CaPhoneTranscriber({
      getHass: () => this._hass,
      onChange: () => this._renderPhoneOverlay(),
    });

    if (!this._chat) this._chat = new ChatOverlay();
    this._chat.onReact = (mid, emoji) => this._sendChatReaction(mid, emoji);
    this._chat.onAction = (act, message) => this._chatMessageAction(act, message);
    this._chat.canReply = () => Boolean(this._chatTarget());
    this._chat.extraActs = (m) => this._homeActs(m);

    this._signaling.init().catch((err) => console.error('[ChatAssistant] Connect error:', err));
    this._startIceRefresh();

    if (this._roomId) {
      this._initRoomClient();
    }

    this._initMessenger();
  }

  async _initMessenger() {
    // Chats tab only for admins with at least one enabled messenger module
    if ((this._originConfig && this._originConfig.show_chats === false) || (this._config && this._config.show_chats === false)) return;
    let modules = [];
    try {
      modules = await this._hass.callWS({ type: 'chatassistant/messenger/modules' });
    } catch (err) {
      // Not for non-admins; otherwise (Home Assistant still starting) once more
      if (err && err.code !== 'unauthorized' && !this._messengerRetry && this._modulesReady) {
        this._messengerRetry = setTimeout(() => {
          this._messengerRetry = null;
          if (this._modulesReady && !this._messengerEl) this._initMessenger();
        }, 30000);
      }
      return;
    }
    if (!this._modulesReady || !modules.length) return;
    this._messengerAvailable = true;
    // One tab per messenger, named after it: "Telegram", "WhatsApp" … (v2.13.3)
    const order = Object.keys(CA_MESSENGER_MODULES);
    const rank = (key) => (order.includes(key) ? order.indexOf(key) : order.length);
    this._messengerTabs = modules
      .map((m) => ({ key: m.key, name: m.name || (CA_MESSENGER_MODULES[m.key] || {}).label || m.key }))
      .sort((a, b) => rank(a.key) - rank(b.key));
    this._messengerUnread = {};
    this._messengerEl = document.createElement('chatassistant-messenger');
    this._messengerEl.onUnreadChange = (_total, byModule) => {
      this._messengerUnread = byModule || {};
      const cards = this._rt ? this._rt.uiCards() : [this];
      for (const card of cards) {
        for (const t of this._messengerTabs) {
          const tab = card.shadowRoot && card.shadowRoot.getElementById(card._chatTabEl(t.key));
          const label = tab && tab.querySelector('.tab-label');
          if (label) {
            label.textContent = card._chatsTabLabel(t);
            tab.title = label.textContent;
            const count = tab.querySelector('.tab-count');
            if (count) count.textContent = card._messengerUnread[t.key] || '';
          }
        }
      }
    };
    this._messengerEl.hass = this._hass;
    if (this._rt) this._rt.broadcastUi('_updateView');
    else this._updateView();
  }

  _chatsTabLabel(tab) {
    const unread = (this._messengerUnread || {})[tab.key] || 0;
    return `${tab.name}${unread ? ` (${unread})` : ''}`;
  }

  _chatTabEl(key) {
    return `tabChat_${String(key).replace(/[^a-z0-9_]/gi, '')}`;
  }

  async _toggleDnd() {
    if (this._isDnd) {
      this._setDnd(false);
      return;
    }
    const pick = await caDialog(this.shadowRoot, {
      title: caT('Nicht stören'),
      message: caT('Wie lange? Anrufe erreichen dieses Gerät dann nicht, Rundrufe überspringen es.'),
      options: CA_QUIET_CHOICES,
      confirmText: caT('Einschalten'),
    });
    if (!pick) return;
    this._setDnd(true, caQuietUntil(pick));
  }

  _setDnd(on, until = null) {
    this._isDnd = !!on;
    this._dndUntil = on ? until : null;
    safeSetStorage(`chatassistant_dnd_${this._stationId}`, this._isDnd ? 'true' : 'false');
    safeSetStorage(`chatassistant_dnd_until_${this._stationId}`, this._dndUntil ? String(this._dndUntil) : '0');
    if (this._signaling) {
      this._signaling.setDnd(this._isDnd);
    }
    this._armDndTimer();
    this._renderHeaderBadges();
    this._updateView();
  }

  // Do not disturb with a duration ends by itself, also after a reload
  _armDndTimer() {
    clearTimeout(this._dndTimer);
    this._dndTimer = null;
    if (!this._isDnd || !this._dndUntil) return;
    const left = this._dndUntil - Date.now();
    if (left <= 0) {
      // Not via _setDnd here: the card may not be drawn yet
      this._isDnd = false;
      this._dndUntil = null;
      safeSetStorage(`chatassistant_dnd_${this._stationId}`, 'false');
      safeSetStorage(`chatassistant_dnd_until_${this._stationId}`, '0');
      if (this._signaling) this._signaling.setDnd(false);
      if (this._rendered) {
        this._renderHeaderBadges();
        this._updateView();
      }
      return;
    }
    // setTimeout overflows past ~24.8 days; check again then
    this._dndTimer = setTimeout(() => this._armDndTimer(), Math.min(left + 200, 2147483000));
  }

  // Quiet mode lives in Home Assistant (switch, service), the list tells us
  _takeQuiet(mine) {
    this._quiet = !!(mine && mine.quiet);
    this._quietUntil = mine && mine.quiet_until ? mine.quiet_until * 1000 : null;
    this._presence = (mine && mine.presence) || 'online';
    this._presenceUntil = mine && mine.presence_until ? mine.presence_until * 1000 : null;
  }

  _presenceLabel(mode) {
    return ({
      online: caT('Online (erreichbar)'),
      away: caT('Abwesend (Away)'),
      dnd: caT('Nicht stören'),
      invisible: caT('Unsichtbar (Online-Status verborgen)'),
    })[mode] || caT('Online');
  }

  _presenceIcon(mode) {
    return ({
      online: 'mdi:account-check-outline',
      away: 'mdi:account-clock-outline',
      dnd: 'mdi:bell-sleep',
      invisible: 'mdi:account-off-outline',
    })[mode] || 'mdi:account-check-outline';
  }

  async _changePresence(scope = 'station') {
    const current = scope === 'hub' ? this._hubPresence : this._presence;
    const picked = await caDialog(this.shadowRoot, {
      title: scope === 'hub' ? caT('Präsenzstatus (Gesamtes Zuhause)') : caT('Präsenzstatus (Dieses Gerät)'),
      message: caT('Aktuell: {0}. „Unsichtbar“ verbirgt den Online-Status vor Freunden und lehnt eingehende Anrufe ab.', this._presenceLabel(current)),
      options: [
        { value: 'online', label: caT('🟢 Online (erreichbar)') },
        { value: 'away', label: caT('🟡 Abwesend (Away)') },
        { value: 'dnd', label: caT('🔴 Nicht stören') },
        { value: 'invisible', label: caT('👻 Online-Status verbergen (keine Anrufe)') },
      ],
      confirmText: caT('Weiter'),
    });
    if (!picked) return;
    let duration = 'always';
    if (picked !== 'online') {
      duration = await caDialog(this.shadowRoot, {
        title: caT('Wie lange?'),
        options: CA_QUIET_CHOICES,
        confirmText: caT('Übernehmen'),
      });
      if (!duration) return;
    }
    try {
      const payload = { type: 'chatassistant/set_presence', presence: picked, duration };
      if (scope !== 'hub') payload.station_id = this._stationId;
      const res = await this._hass.callWS(payload);
      if (scope === 'hub') {
        this._hubPresence = res.presence || picked;
        this._hubPresenceUntil = res.until ? res.until * 1000 : null;
      } else {
        this._presence = res.presence || picked;
        this._presenceUntil = res.until ? res.until * 1000 : null;
      }
      this._renderHeaderBadges();
      this._updateView();
    } catch (err) {
      caToast(this.shadowRoot, (err && err.message) || caT('Präsenzstatus konnte nicht geändert werden.'), 'error');
    }
  }

  async _toggleQuiet() {
    let duration = 'off';
    if (!this._quiet) {
      duration = await caDialog(this.shadowRoot, {
        title: caT('Lautlos'),
        message: caT('Wie lange? Anrufe kommen weiter an, aber ohne Klingelton, Echo-Ansage und Push-Ton.'),
        options: CA_QUIET_CHOICES,
        confirmText: caT('Einschalten'),
      });
      if (!duration) return;
    }
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/set_quiet', station_id: this._stationId, duration });
      this._takeQuiet({ quiet: res.quiet, quiet_until: res.quiet_until });
      this._updateView();
    } catch (err) {
      caToast(this.shadowRoot, (err && err.message) || caT('Lautlos ließ sich nicht umschalten.'), 'error');
    }
  }

  // Generated names get a number when another station already uses the
  // name; of two new stations only the one with the larger id gives way
  _ensureUniqueName() {
    if (!this._stationNameAuto || this._isRenaming) return;
    const devName = (st) => (st.device_name || st.name || '').toLowerCase();
    const taken = new Set((this._stations || []).map(devName));
    const clash = (this._stations || []).some((st) =>
      devName(st) === this._stationName.toLowerCase() && st.station_id < this._stationId);
    if (!clash) return;
    const base = this._stationName.replace(/ \d+$/, '');
    let n = 2;
    while (taken.has(`${base} ${n}`.toLowerCase())) n += 1;
    this._applyStationName(`${base} ${n}`, false);
  }

  _applyStationName(name, manual) {
    this._stationName = name;
    this._stationNameAuto = !manual;
    if (manual) this._stationNameManual = true;
    safeSetStorage('chatassistant_station_name', name);
    safeSetStorage('chatassistant_station_name_auto', manual ? '' : '1');
    if (manual) safeSetStorage('chatassistant_station_name_manual', '1');
    if (this._signaling) {
      this._signaling.rename(name).catch((err) =>
        console.warn('[ChatAssistant] Rename failed:', err));
    }
    this._renderHeaderBadges();
  }

  // Tap the name chip: edit it in place
  _startRename() {
    const badge = this.shadowRoot.getElementById('stationBadge');
    if (!badge || this._isRenaming) return;
    this._isRenaming = true;
    // A sibling, not inside the button: iOS does not focus inputs in buttons
    const box = document.createElement('div');
    box.className = 'station-rename';
    badge.style.display = 'none';
    badge.insertAdjacentElement('afterend', box);
    box.innerHTML = `<input id="stationNameInput" class="station-name-input" maxlength="40"
      aria-label="${caT('Name dieses Geräts')}" value="${this._escape(this._stationName)}">
      <button id="stationNameSave" class="station-name-save" aria-label="${caT('Name speichern')}"><ha-icon icon="mdi:check"></ha-icon></button>`;
    const input = this.shadowRoot.getElementById('stationNameInput');
    const finish = (save) => {
      if (!this._isRenaming) return;
      this._isRenaming = false;
      const name = (input.value || '').trim().slice(0, 40);
      box.remove();
      badge.style.display = '';
      if (save && name && name !== this._stationName) {
        this._applyStationName(name, true);
      } else {
        this._renderHeaderBadges();
      }
    };
    input.onkeydown = (ev) => {
      if (ev.key === 'Enter') finish(true);
      else if (ev.key === 'Escape') finish(false);
    };
    input.onblur = () => setTimeout(() => finish(true), 150);
    input.onclick = (ev) => ev.stopPropagation();
    const save = box.querySelector('#stationNameSave');
    save.onmousedown = (ev) => ev.preventDefault();
    save.onclick = (ev) => { ev.stopPropagation(); finish(true); };
    input.focus();
    input.select();
  }

  // Own name as the others see it, e.g. "iPhone (Alex)"; until the server
  // confirms a rename, the label still carries the old name (v2.13.2)
  _shownName() {
    const label = this._myLabel || '';
    return label && label.startsWith(this._stationName) ? label : this._stationName;
  }

  _renderHeaderBadges() {
    if (this._broadcastSync('_renderHeaderBadges')) return;
    if (!this.shadowRoot) return;
    const badgeEl = this.shadowRoot.getElementById('stationBadge');
    if (badgeEl) badgeEl.setAttribute('aria-label', caT('Name dieses Geräts: {0}, antippen zum Ändern', this._stationName));
    if (badgeEl) {
      badgeEl.innerHTML = '<ha-icon class="ca-i" icon="mdi:map-marker-outline"></ha-icon>';
      badgeEl.title = caT('Name dieses Geräts ändern: {0}', this._stationName);
    }
    const dndBtn = this.shadowRoot.getElementById('btnToggleDnd');
    if (dndBtn) {
      const dndText = this._isDnd ? caT('Nicht stören an') : caT('Nicht stören aus');
      dndBtn.innerHTML = `<ha-icon icon="mdi:${this._isDnd ? 'bell-sleep' : 'bell-ring-outline'}"></ha-icon>`;
      dndBtn.setAttribute('aria-label', dndText);
      dndBtn.title = dndText;
      dndBtn.className = `chip-btn header-icon-btn ${this._isDnd ? 'dnd-active' : ''}`;
    }
    const collapseBtn = this.shadowRoot.getElementById('btnCollapseTile');
    if (collapseBtn) {
      collapseBtn.hidden = !(this._layout === 'tile' && (this._isTileExpanded || (this._call && !this._tileCollapsedInCall)));
      collapseBtn.onclick = () => {
        this._isTileExpanded = false;
        if (this._call) this._tileCollapsedInCall = true;
        this._rendered = false;
        this._render();
        if (this._rt) this._rt.syncDock(true);
      };
    }
  }

  _initRoomClient() {
    if (this._roomClient) {
      this._roomClient.disconnect();
      this._roomClient = null;
    }
    if (!this._roomId) return;
    this._roomClient = new RoomSignalingClient(
      this._roomId,
      this._stationName,
      (event) => this._onRoomSignalingEvent(event),
      this._chatCrypto
        ? this._chatCrypto.publicKey().catch(() => null)
        : null
    );
    this._roomClient.connect();
  }

  _onRoomSignalingEvent(event) {
    switch (event.event_type) {
      case 'room_chat_key':
        if (!this._call) this._updateView();
        break;

      case 'room_connected':
        if (!this._call) this._updateView();
        break;

      case 'room_partner_online': {
        // Presence pings arrive every 15 s: only re-render on a change
        const verKey = JSON.stringify(event.partnerVersion || null);
        const changed = !this._roomPartnerOnline
          || (event.partnerName && event.partnerName !== this._roomPartnerName)
          || verKey !== this._roomPartnerVersionKey;
        this._roomPartnerOnline = true;
        if (event.partnerName) this._roomPartnerName = event.partnerName;
        this._roomPartnerVersion = event.partnerVersion || null;
        this._roomPartnerVersionKey = verKey;
        this._warnCriticalVersion(this._roomVersionCompat(), 'room');
        const wasBroken = this._roomRelayBroken;
        this._roomRelayBroken = false;
        if ((changed || wasBroken) && !this._call) this._updateView();
        break;
      }

      case 'room_partner_offline':
        // A room call still ringing cannot be answered any more (v2.11.34)
        if (this._call && this._call.is_room && this._call.state !== 'connected') {
          caToast(this.shadowRoot, caT('{0} ist nicht mehr im Raum.', this._call.peerName || caT('Dein Kumpel')), 'info');
          this._audioSynth.stop();
          this._terminateCall(true);
        }
        if (!this._roomPartnerOnline) break;
        this._roomPartnerOnline = false;
        if (!this._call) this._updateView();
        break;

      case 'room_error':
        if (event.reason === 'id_taken') {
          caToast(this.shadowRoot, caT('Diese Seite ist im Raum schon belegt (anderer Tab oder anderes Gerät). Schließe den anderen oder tausche in den Raum-Optionen die Seite.'), 'error', 9000);
        } else if (event.reason === 'relay_broken' && !this._roomRelayBroken) {
          this._roomRelayBroken = true;
          this._roomPartnerOnline = false;
          caToast(this.shadowRoot, caT('Die Raum-Vermittlung (0.peerjs.com) leitet gerade keine Nachrichten weiter. Anrufe über den Raum-Code sind im Moment nicht möglich.'), 'error', 9000);
          if (!this._call) this._updateView();
        }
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

      case 'renegotiate':
        this._handleRenegotiate(event);
        break;

      case 'call_ended':
        this._onCallEndedByPeer(event);
        break;

      case 'chat_message':
        this._receiveChatMessage(event);
        break;

      case 'transcript_consent':
        this._onTranscriptConsent(event);
        break;

      case 'peer_muted':
        this._onPeerMuted(event);
        break;

      case 'transcription':
        if (this._transcription) {
          this._transcription.addSubtitle(
            this._call ? this._call.peerName : (this._roomName || caT('Kumpel (Raum)')),
            event.text,
            event.is_final !== false
          );
          this._updateSubtitles();
        }
        break;
    }
  }

  _onSignalingEvent(event) {
    switch (event.event_type) {
      case 'init_info':
        // Device name with the Home Assistant user, e.g. "Windows-PC (Alex)" (v2.13.0)
        this._myLabel = event.my_label || '';
        // Integration version: an older card in the browser cache asks for a reload (v2.49.0)
        this._integrationInfo = caCleanPeerVersion(event.integration);
        this._myNabuUrl = event.my_nabu_url || '';
        this._remoteEnabled = !!event.remote_enabled;
        this._remoteName = event.remote_name || '';
        this._remoteProvider = event.remote_provider || 'nabu_casa';
        this._hubPresence = event.hub_presence || 'online';
        this._hubPresenceUntil = event.hub_presence_until ? event.hub_presence_until * 1000 : null;
        this._autoSnapshotOnCall = Boolean(event.auto_snapshot_on_call);
        this._icePrivacyMode = event.ice_privacy_mode || 'no_google';
        this._userMutes = event.mutes || { contacts: {}, chats: {} };
        if (event.ice_servers && this._webrtc) {
          this._webrtc.setIceServers(event.ice_servers);
        }
        this._startIceRefresh();
        if (event.room_id && !this._roomId) {
          this._roomId = event.room_id;
          safeSetStorage('chatassistant_room_id', this._roomId);
        }
        if (event.room_name && !this._config.room_name) {
          this._roomName = event.room_name;
          safeSetStorage('chatassistant_room_name', this._roomName);
        }
        if (this._roomId && !this._roomClient) {
          this._initRoomClient();
        }
        if (event.stations) {
          const mine = event.stations.find((s) => s.station_id === this._stationId);
          if (mine && mine.name) this._myLabel = mine.name;
          this._takeQuiet(mine);
          this._renderHeaderBadges();
          this._stations = event.stations.filter((s) => s.station_id !== this._stationId);
          this._ensureUniqueName();
        }
        this._loadTranscripts();
        this._loadCallLog();
        this._loadFriends();
        // Also sent after a reconnect, possibly mid-call: keep the call view (v2.11.40)
        if (!this._call) this._updateView();
        this._handleCallbackLink();
        this._phoneInit();
        this._handleDialLink();
        break;

      case 'conference_invite':
        this._onConferenceInvite(event);
        break;

      case 'conference_invite_answered':
        caToast(
          this.shadowRoot,
          event.outcome === 'declined'
            ? caT('{0} hat die Einladung abgelehnt.', event.friend_name)
            : caT('{0} hat nicht geantwortet.', event.friend_name),
          'info'
        );
        break;

      case 'conference_invite_closed':
        this._closeConferenceInvite(event.friend_id);
        break;

      case 'conference_ended':
        if (this._isConference && this._confHost) {
          caToast(this.shadowRoot, caT('Die Konferenz bei {0} ist zu Ende.', event.host || this._confHost), 'info');
          this._leaveConference();
        }
        break;

      case 'friends_changed':
        this._loadFriends();
        break;

      case 'mutes_updated':
        this._userMutes = event.mutes || { contacts: {}, chats: {} };
        if (!this._call) this._updateView();
        break;

      case 'conference_force_mute':
        if (this._isConference && !this._isMuted) {
          this._toggleMute();
          caToast(this.shadowRoot, caT('{0} hat alle anderen stummgeschaltet.', event.by || caT('Gastgeber')), 'info', 4000);
        }
        break;

      case 'friend_added':
        caToast(this.shadowRoot, caT('{0} hat deine Einladung angenommen.', event.name || caT('Ein Freund')), 'success', 6000);
        break;

      case 'phone_transfer':
        this._phoneTransferHint = { ...event, expires: Date.now() + 45000 };
        if (event.target_station_id === this._stationId && !this._isDnd && !this._call && !this._isConference) {
          caToast(this.shadowRoot, caT('Anruf wird von {0} weitergeleitet …', event.from_name || caT('einer Station')), 'info', 5000);
        }
        break;

      case 'doorbell_incoming':
        if (this._rt) {
          this._rt.showDoorbell(event);
          performance.mark?.(`chatassistant-doorbell-event-${event.event_id}`);
        }
        break;

      case 'stations_updated':
        const mine = (event.stations || []).find((s) => s.station_id === this._stationId);
        if (mine && mine.name) this._myLabel = mine.name;
        this._takeQuiet(mine);
        this._renderHeaderBadges();
        const stationsKey = JSON.stringify(event.stations || []);
        const stationsChanged = stationsKey !== this._stationsKey;
        this._stationsKey = stationsKey;
        this._stations = (event.stations || []).filter((s) => s.station_id !== this._stationId);
        this._ensureUniqueName();
        this._stations.filter((s) => s.friend_id).forEach((s) => this._warnCriticalVersion(this._stationVersionCompat(s), s.station_id));
        // The call views do not show the station list; rebuilding them would
        // close the chat, drop a half-typed message and blank the videos.
        // The list is redrawn when the call ends (v2.11.37)
        // Lists without stations (calls, statistics, transcripts) skip the
        // redraw: on a phone it cost seconds per presence change (D9)
        if (!this._call && stationsChanged && !['history', 'stats', 'transcripts'].includes(this._currentTab)) this._queueView();
        break;

      case 'incoming_call':
        if (this._isConference) {
          this._handleConferenceIncomingPeer(event);
          return;
        }
        this._handleIncomingCall(event);
        break;

      case 'call_answered':
        if (this._isConference) {
          const peerId = event.callee_id || event.sender_id || event.target_id;
          if (peerId) {
            this._webrtc.handleAnswer(peerId, event.sdp).then(() => {
              this._bindMediaElements();
            }).catch((err) => console.warn('[ChatAssistant] Conference answer error:', err));
          }
          return;
        }
        this._handleCallAnswered(event);
        break;

      case 'call_rejected':
        this._handleCallRejected(event);
        break;

      case 'dial_request': {
        // Triggered by the chatassistant.call service action
        if (this._call || this._isConference) break;
        const target = event.target_id === 'all'
          ? null
          : (this._stations || []).find((st) => st.station_id === event.target_id);
        const targetName = target ? target.name : caT('Alle Stationen (Rundumruf)');
        this._startCall(event.target_id, targetName, event.call_mode === 'audio' ? 'audio' : 'video');
        break;
      }

      case 'call_claimed_by_peer':
        // Another station took the ring-all call: release everything that
        // may already have started here (no hangup: it is not our call)
        this._audioSynth.stop();
        if (this._transcription) this._transcription.stop();
        if (this._webrtc) this._webrtc.close();
        this._call = null;
        this._pendingOffer = null;
        this._updateView();
        if (event.claimed_by === 'push') {
          // Answered on the phone (v2.25.0)
          caToast(this.shadowRoot, event.text
            ? caT('Am Handy beantwortet:\n„{0}“', event.text)
            : caT('Am Handy abgelehnt.'));
        } else {
          caToast(this.shadowRoot, caT('Anruf wurde von {0} entgegengenommen.', event.claimed_by_name || caT('einer anderen Station')));
        }
        break;

      case 'ice_candidate':
        if (this._isConference) {
          const peerId = event.sender_id || event.caller_id;
          if (this._webrtc && peerId) {
            this._webrtc.addIceCandidate(peerId, event.candidate);
          }
        } else if (this._webrtc) {
          this._webrtc.addIceCandidate(event.candidate);
        }
        break;

      case 'renegotiate':
        this._handleRenegotiate(event);
        break;

      case 'signaling_resumed':
        if (this._webrtc && (this._call || this._isConference)) this._webrtc.restartAll();
        break;

      case 'conference_peer_joined':
        console.log('[ChatAssistant] Conference peer joined');
        if (event.guest && this._isConference) caToast(this.shadowRoot, caT('{0} ist als Gast dabei.', event.peer_name), 'success');
        break;

      case 'conference_peer_left':
        console.log('[ChatAssistant] Conference peer left');
        if (this._isConference) {
          if (this._webrtc) this._webrtc.closePeer(event.peer_id);
          this._remoteStreams.delete(event.peer_id);
          this._syncConferenceGrid();
        }
        break;

      case 'conference_state_updated':
        if (event.conference_id === 'hauskonferenz' || !this._conferenceId || event.conference_id === this._conferenceId) {
          this._activeConferenceParticipants = Number(event.participants) || 0;
          if (this._isConference && !this._confHost && event.host_id) {
            const nextHost = event.host_id === this._stationId;
            if (nextHost !== this._isConfHost) {
              this._isConfHost = nextHost;
              this._updateView();
            }
          }
          this._updateConferenceBanner();
        }
        break;

      case 'call_ended':
        this._onCallEndedByPeer(event);
        break;

      case 'chat_message':
        this._receiveChatMessage(event);
        break;

      case 'transcript_consent':
        this._onTranscriptConsent(event);
        break;

      case 'peer_muted':
        this._onPeerMuted(event);
        break;

      case 'transcription':
        if (this._transcription) {
          this._transcription.addSubtitle(
            this._conferenceName(event.sender_id) || (this._call ? this._call.peerName : caT('Partner')),
            event.text,
            event.is_final !== false
          );
          this._updateSubtitles();
        }
        break;

      case 'call_transcript':
        this._attachTranscript(event);
        this._loadTranscripts();
        break;

      case 'ai_summary_ready':
        if (event.summary && event.for_call !== false && this._callHistory && this._callHistory.length > 0) {
          // Newest call of the last 15 minutes without a summary, the same
          // peer preferred; never overwrite the summary of another call
          const recent = this._callHistory.filter((h) => !h.summary && Date.now() - (h.timestamp || 0) < 15 * 60 * 1000);
          const caller = String(event.caller || '');
          // Conference summaries only on the conference entry and vice versa (v2.11.26)
          const pool = recent.filter((h) => Boolean(h.conference) === Boolean(event.is_conference));
          const targetCall = pool.find((h) => h.peerName && (h.peerName === caller || caller.includes(h.peerName) || h.peerName.includes(caller))) || pool[0];
          if (targetCall) {
            targetCall.summary = event.summary;
            this._persistHistory();
            if (!this._call) this._updateView();
          }
        }
        break;
    }
  }

  // Room calls have no Home Assistant ring timer: stop ringing after the
  // same 45 s on both sides (v2.11.33)
  _armRoomRingGuard(state) {
    clearTimeout(this._roomRingGuard);
    this._roomRingGuard = setTimeout(() => {
      if (!this._call || !this._call.is_room || this._call.state !== state) return;
      if (state === 'calling') caToast(this.shadowRoot, caRejectText('no_answer'), 'info');
      else this._audioSynth.stop();
      this._terminateCall();
    }, CA_ROOM_RING_TIMEOUT_MS);
  }

  /** "Zurückrufen" in the missed-call push opens ?ca_call=<station> (v2.25.0). */
  _handleCallbackLink() {
    let params;
    try {
      params = new URLSearchParams(window.location.search);
    } catch (_err) {
      return;
    }
    const target = params.get('ca_call');
    if (!target || window.__caCallbackLink === target) return;
    // Several cards on one page: only one offers the call back
    window.__caCallbackLink = target;
    setTimeout(() => { if (window.__caCallbackLink === target) window.__caCallbackLink = null; }, 3000);
    params.delete('ca_call');
    const rest = params.toString();
    try {
      window.history.replaceState(window.history.state, '', window.location.pathname + (rest ? `?${rest}` : '') + window.location.hash);
    } catch (_err) { /* keep the link, harmless */ }
    if (this._call || this._isConference) return;
    const station = (this._stations || []).find((st) => st.station_id === target);
    if (!station) {
      caToast(this.shadowRoot, caT('Zurückrufen geht gerade nicht: die Station ist nicht erreichbar.'), 'error');
      return;
    }
    // Camera and microphone need a tap in most browsers: ask instead of dialing
    const old = this.shadowRoot.querySelector('.ca-callback');
    if (old) old.remove();
    const bar = document.createElement('div');
    bar.className = 'ca-callback';
    bar.innerHTML = `
      <span class="ca-callback-text">${caT('{0} zurückrufen?', caEscape(station.name || target))}</span>
      <button class="ca-callback-btn" data-mode="audio" title="${caT('Sprachanruf')}"><ha-icon icon="mdi:phone"></ha-icon></button>
      <button class="ca-callback-btn" data-mode="video" title="${caT('Videoanruf')}"><ha-icon icon="mdi:video"></ha-icon></button>
      <button class="ca-callback-close" title="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
    bar.addEventListener('click', (ev) => {
      const btn = ev.target.closest('button');
      if (!btn) return;
      bar.remove();
      if (btn.dataset.mode) this._startCall(station.station_id, station.name || target, btn.dataset.mode);
    });
    const style = document.createElement('style');
    style.textContent = `
      .ca-callback { position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%);
        z-index: 20; display: flex; align-items: center; gap: 8px; max-width: calc(100vw - 24px); box-sizing: border-box;
        padding: 8px 8px 8px 16px; border-radius: 28px; background: var(--card-background-color, #fff);
        color: var(--primary-text-color); box-shadow: 0 4px 18px rgba(0,0,0,.25); }
      .ca-callback-text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }
      .ca-callback button { width: 44px; height: 44px; flex: none; border: none; border-radius: 50%; cursor: pointer;
        display: flex; align-items: center; justify-content: center; }
      .ca-callback-btn { background: var(--success-color, #43a047); color: #fff; }
      .ca-callback-close { background: transparent; color: var(--secondary-text-color); }`;
    bar.appendChild(style);
    this.shadowRoot.appendChild(bar);
  }

  async _startCall(targetId, targetName, callMode) {
    if (this._call) return;
    this._directChat = null;
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    const isRoom = targetId === 'room_partner';
    this._call = {
      peerId: targetId,
      peerName: targetName,
      mode: callMode,
      state: 'calling',
      is_room: isRoom,
    };
    this._chat.activate(targetId);
    this._isChatOpen = false;
    if (isRoom) this._armRoomRingGuard('calling');
    this._updateView();

    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const isLocalPeer = !isRoom && !String(targetId || '').startsWith('remote_') && !String(targetId || '').startsWith('friend_');
      await this._webrtc.initialize(callMode, dspConfig, 'p2p_default', '', isLocalPeer);
      this._refreshMediaNotice();
      this._noteDeviceFallback();
      const offer = await this._webrtc.createOffer();
      if (isRoom) {
        if (!this._roomClient) throw new Error(caT('Raum-Verbindung nicht aktiv'));
        this._roomClient.sendSignal('OFFER', {
          sdp: offer,
          call_mode: callMode,
          caller_name: this._myLabel || this._stationName,
        });
      } else {
        await this._signaling.sendOffer(targetId, callMode, offer);
      }
    } catch (err) {
      caToast(this.shadowRoot, caT('Anruf konnte nicht aufgebaut werden: {0}', err.message), 'error');
      this._terminateCall();
    }
  }

  _handleIncomingCall(event) {
    if (this._call) {
      if (event.is_room && this._roomClient) {
        this._roomClient.sendSignal('REJECT', { reason: 'busy' });
      } else if (this._signaling) {
        this._signaling.sendReject(event.caller_id, 'busy').catch(() => {});
      }
      return;
    }

    if (!this._isDnd && !this._quiet && !this._isContactMuted(event.caller_id)) {
      this._audioSynth.playRingChime(caRingtonePref('call'));
    }
    this._directChat = null;
    this._pendingOffer = event.sdp;
    this._call = {
      peerId: event.caller_id,
      peerName: event.caller_name || event.caller_id,
      mode: event.call_mode,
      state: 'ringing',
      is_room: !!event.is_room,
    };
    this._chat.activate(event.caller_id);
    this._isChatOpen = false;
    if (event.is_room) this._armRoomRingGuard('ringing');
    this._updateView();
  }

  async _acceptCall(withVideo) {
    this._audioSynth.stop();
    if (!this._call || !this._pendingOffer) return;
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }

    const acceptedMode = withVideo ? 'video' : 'audio';
    this._call.mode = acceptedMode;
    this._call.state = 'connected';
    // The answering side also needs the start time, or its history shows 0 s
    this._callStartTime = Date.now();
    this._updateView();

    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const isLocalPeer = !this._call.is_room && !String(this._call.peerId || '').startsWith('remote_') && !String(this._call.peerId || '').startsWith('friend_');
      await this._webrtc.initialize(acceptedMode, dspConfig, 'p2p_default', '', isLocalPeer);
      this._refreshMediaNotice();
      this._noteDeviceFallback();
      const answer = await this._webrtc.handleOfferAndCreateAnswer(this._pendingOffer, isLocalPeer);
      if (this._call.is_room && this._roomClient) {
        this._roomClient.sendSignal('ANSWER', {
          sdp: answer,
          accepted_mode: acceptedMode,
        });
      } else if (this._signaling) {
        await this._signaling.sendAnswer(this._call.peerId, acceptedMode, answer);
      }

      this._resetTranscriptConsent();
      this._bindMediaElements();
    } catch (err) {
      console.error('[ChatAssistant] Accept error:', err);
      this._terminateCall();
    }
  }

  async _rejectCall() {
    this._audioSynth.stop();
    if (this._call) {
      if (this._call.is_room && this._roomClient) {
        this._roomClient.sendSignal('REJECT', { reason: 'declined' });
      } else if (this._signaling) {
        try {
          await this._signaling.sendReject(this._call.peerId, 'declined');
        } catch (err) {
          console.warn('[ChatAssistant] Reject failed:', err);
        }
      }
    }
    this._terminateCall();
  }

  async _handleCallAnswered(event) {
    if (!this._call) return;
    this._callStartTime = Date.now();
    if (event.callee_id && this._call.peerId === 'all') {
      // Ring-all call: talk to the station that picked up from now on
      this._call.peerId = event.callee_id;
      const picked = (this._stations || []).find((st) => st.station_id === event.callee_id);
      if (picked && picked.name) this._call.peerName = picked.name;
    }
    try {
      await this._webrtc.handleAnswer(event.sdp);
      this._call.state = 'connected';
      this._call.mode = event.accepted_mode;
      this._updateView();
      this._resetTranscriptConsent();
      this._bindMediaElements();
    } catch (err) {
      // Without a working answer the call would hang in "calling" forever
      console.error('[ChatAssistant] Handshake error:', err);
      this._terminateCall();
    }
  }

  _handleCallRejected(event) {
    this._audioSynth.playBusyTone();
    const reason = typeof event.reason === 'string' ? event.reason : '';
    if (this._call) {
      this._addCallHistory(
        this._call.peerName,
        this._call.mode,
        reason === 'no_answer' ? 'no_answer' : 'rejected',
        0,
        this._currentCallSnapshotUrl,
        this._currentCallSnapshot
      );
    }
    caToast(this.shadowRoot, caRejectText(reason), reason === 'no_answer' ? 'info' : 'error');
    this._terminateCall();
  }

  _mediaNoticeHtml() {
    const issue = this._webrtc && this._webrtc.mediaIssue;
    if (!issue) return '';
    const texts = {
      insecure: caT('🔇 Nur Zuhören: Diese Seite ist ohne HTTPS geöffnet, deshalb gibt der Browser Mikrofon und Kamera nicht frei. Öffne Home Assistant über HTTPS (z. B. die Nabu-Casa-Adresse) oder in der Companion-App.'),
      denied: caT('🔇 Nur Zuhören: Mikrofon und Kamera sind im Browser blockiert. Über das Symbol links in der Adresszeile erlauben und erneut beitreten.'),
      unavailable: caT('🔇 Nur Zuhören: Kein Mikrofon gefunden oder es wird gerade von einer anderen App benutzt.'),
      unsupported: caT('🔇 Nur Zuhören: Dieser Browser unterstützt keinen Mikrofonzugriff.'),
      camera: caT('📷 Kamera nicht verfügbar – du bist nur mit Ton dabei.'),
    };
    return `<div class="media-notice">${caEscape(texts[issue] || texts.unavailable)}</div>`;
  }

  // The call view is drawn before the microphone is asked for: add the
  // notice afterwards without re-rendering the videos
  _refreshMediaNotice() {
    if (this._broadcastSync('_refreshMediaNotice')) return;
    const root = this.shadowRoot;
    if (!root) return;
    const tag = root.querySelector('.stage .e2ee-tag');
    const old = root.querySelector('.media-notice');
    if (old) old.remove();
    const html = this._mediaNoticeHtml();
    if (tag && html) tag.insertAdjacentHTML('afterend', html);
  }

  // The other side hung up, cancelled or lost its connection (v2.11.31)
  _onCallEndedByPeer(event) {
    const call = this._call;
    if (call && !this._isConference) {
      const name = call.peerName || caT('Die Gegenstelle');
      const reason = event && event.reason;
      let text = '';
      if (reason === 'peer_disconnected') text = caT('Verbindung zu {0} verloren.', name);
      else if (call.state === 'connected') text = `${name} hat aufgelegt.`;
      else if (call.state === 'ringing') text = caT('Verpasster Anruf von {0}.', name);
      if (text) caToast(this.shadowRoot, text, reason === 'peer_disconnected' ? 'error' : 'info');
    }
    this._terminateCall(true);
  }

  _terminateCall(endedByPeer = false) {
    clearTimeout(this._roomRingGuard);
    this._stopDictation();
    if (this._isConference) {
      this._leaveConference();
      return;
    }

    this._audioSynth.stop();
    if (this._transcription) this._transcription.stop();
    if (this._call && this._call.is_room) this._saveRoomTranscript(this._call.peerName);

    if (this._call) {
      const duration = this._callStartTime ? Math.round((Date.now() - this._callStartTime) / 1000) : 0;
      this._addCallHistory(
        this._call.peerName || caT('Station'),
        this._call.mode,
        // Unanswered: missed when it rang here, "not reached" when we called
        this._call.state === 'connected' ? 'connected'
          : (this._call.state === 'calling' ? 'no_answer' : 'missed'),
        duration,
        this._currentCallSnapshotUrl,
        this._currentCallSnapshot
      );
    }
    this._callStartTime = 0;

    // Only tell the other side when we hang up, not when it already did
    if (this._call && !endedByPeer) {
      if (this._call.is_room && this._roomClient) {
        this._roomClient.sendSignal('BYE', { reason: 'hangup' });
      } else if (this._signaling) {
        this._signaling.sendCallEnd(this._call.peerId).catch(() => {});
      }
    }
    if (this._webrtc) this._webrtc.close();
    if (this._faceFx) this._faceFx.stop();
    // Chat threads belong to contacts and remain available after a call.
    this._faceEffect = 'none';
    this._isFaceFxOpen = false;
    this._faceFxLoading = false;

    this._call = null;
    this._pendingOffer = null;
    this._remoteStream = null;
    this._isMuted = false;
    this._peerMutes = new Map();
    this._peerMuted = false;
    this._stopMuteWatch();
    this._isVideoDisabled = false;
    this._isChatOpen = false;
    this._chatUnread = 0;
    try { sessionStorage.removeItem('chatassistant_rejoin_conf'); } catch (_e) {}
    if (this._rt && !this._isPreviewMode()) {
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    this._updateView();
  }

  // Room-code calls run browser to browser: Home Assistant never sees the
  // lines, so the card hands them over at the end. They then show up under
  // Protokolle with preview and download like every other call (v2.11.56)
  _saveRoomTranscript(partnerName) {
    if (!this._transcription || !this._hass) return;
    const me = this._myLabel || this._stationName || 'Ich';
    const lines = this._transcription.log.map((l) => ({
      sender: l.sender === 'Ich' ? me : l.sender,
      text: l.text,
      time: l.time,
    }));
    this._transcription.clearLog();
    if (!lines.length) return;
    this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript/save_external',
      station_id: this._signaling ? this._signaling._stationId : '',
      partner_name: partnerName || caT('Kumpel'),
      lines,
    }).catch((err) => {
      console.warn('[ChatAssistant] Saving the room transcript failed:', err);
      caToast(this.shadowRoot, caT('Das Protokoll des Raum-Anrufs konnte nicht gespeichert werden.'), 'error');
    });
  }

  async _startConference(conferenceId = 'hauskonferenz', friend = null) {
    if (this._call) {
      caToast(this.shadowRoot, caT('Bitte beende zuerst das aktuelle Gespräch.'));
      return;
    }
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    try { sessionStorage.removeItem('chatassistant_rejoin_conf'); } catch (_e) {}
    this._directChat = null;
    this._chat.activate('all');
    this._isChatOpen = false;
    this._isConference = true;
    this._conferenceId = conferenceId;
    this._confHost = friend ? friend.name : null;
    this._isConfHost = false;
    this._remoteStreams.clear();
    this._peerVolumes.clear();
    this._peerLocalMuted.clear();
    // For the history entry when leaving (v2.11.25)
    this._confPeers = new Set();
    this._callStartTime = Date.now();

    this._call = {
      peerId: `conf_${conferenceId}`,
      peerName: friend ? caT('Konferenz bei {0}', friend.name) : caT('Hauskonferenz ({0})', conferenceId),
      mode: 'video',
      state: 'connected',
      is_room: false,
      is_conference: true,
    };
    this._updateView();

    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      await this._webrtc.acquireLocalStream('video', dspConfig);
      this._noteDeviceFallback();
      this._refreshMediaNotice();
      this._resetTranscriptConsent();
      this._bindMediaElements();

      if (this._signaling) {
        const res = friend
          ? await this._hass.callWS({ type: 'chatassistant/conference/join_friend', station_id: this._stationId, friend_id: friend.friend_id })
          : await this._signaling.joinConference(conferenceId);
        if (!friend && res) {
          this._isConfHost = Boolean(res.is_host);
        }
        // The joining station calls everyone already in the conference
        for (const peer of (res && res.peers) || []) {
          await this._initiateConferenceMeshPeer(peer.peer_id, peer.peer_name);
        }
      }
    } catch (err) {
      console.error('[ChatAssistant] Conference join error:', err);
      caToast(this.shadowRoot, caT('Beitritt zur Konferenz fehlgeschlagen: {0}', err.message), 'error');
      this._leaveConference();
    }
  }

  async _initiateConferenceMeshPeer(peerId, peerName) {
    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const isLocalPeer = !String(peerId || '').startsWith('remote_') && !String(peerId || '').startsWith('friend_') && !String(peerId || '').startsWith('guest_');
      await this._webrtc.initialize('video', dspConfig, peerId, peerName, isLocalPeer);
      const offer = await this._webrtc.createOffer(peerId, isLocalPeer);
      if (this._signaling) {
        await this._signaling.sendOffer(peerId, 'video', offer);
      }
    } catch (err) {
      console.warn(`[ChatAssistant] Could not mesh with peer ${peerId}:`, err);
    }
  }

  async _handleConferenceIncomingPeer(event) {
    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const peerId = event.caller_id;
      const peerName = event.caller_name || peerId;
      const isLocalPeer = !String(peerId || '').startsWith('remote_') && !String(peerId || '').startsWith('friend_') && !String(peerId || '').startsWith('guest_');
      await this._webrtc.acquireLocalStream('video', dspConfig);
      this._noteDeviceFallback();
      this._refreshMediaNotice();
      const answer = await this._webrtc.handleOfferAndCreateAnswer(peerId, event.sdp, peerName, isLocalPeer);
      if (this._signaling) {
        await this._signaling.sendAnswer(peerId, 'video', answer);
      }
      // ontrack usually fired already while the offer was applied: keep
      // that stream, only add a tile for peers without one yet
      if (!this._remoteStreams.has(peerId)) {
        this._remoteStreams.set(peerId, { stream: null, peerName });
      }
      this._syncConferenceGrid();
    } catch (err) {
      console.error('[ChatAssistant] Error accepting conference peer offer:', err);
    }
  }

  async _leaveConference() {
    this._audioSynth.stop();
    if (this._transcription) this._transcription.stop();

    if (this._signaling) {
      try {
        await this._signaling.leaveConference();
      } catch (e) {}
    }

    if (this._webrtc) this._webrtc.close();
    if (this._faceFx) this._faceFx.stop();
    // Chat threads belong to contacts and remain available after a call.
    this._faceEffect = 'none';
    this._isFaceFxOpen = false;
    this._faceFxLoading = false;

    // Own history entry, so the conference transcript that follows is not
    // filed under an earlier call (v2.11.25)
    if (this._isConference && this._confPeers && this._confPeers.size > 0) {
      const duration = this._callStartTime ? Math.round((Date.now() - this._callStartTime) / 1000) : 0;
      this._addCallHistory(
        caT('Hauskonferenz: {0}', [...this._confPeers].sort().join(', ')),
        'video',
        'connected',
        duration
      );
      this._callHistory[0].conference = true;
      this._persistHistory();
    }
    this._confPeers = null;
    this._callStartTime = 0;

    this._isConference = false;
    this._conferenceId = 'hauskonferenz';
    this._confHost = null;
    this._isConfHost = false;
    this._remoteStreams.clear();
    this._peerVolumes.clear();
    this._peerLocalMuted.clear();
    this._call = null;
    this._pendingOffer = null;
    this._remoteStream = null;
    this._isMuted = false;
    this._peerMutes = new Map();
    this._peerMuted = false;
    this._stopMuteWatch();
    this._isVideoDisabled = false;
    this._isChatOpen = false;
    this._chatUnread = 0;
    try { sessionStorage.removeItem('chatassistant_rejoin_conf'); } catch (_e) {}
    if (this._rt && !this._isPreviewMode()) {
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    this._updateView();
  }

  _onRemoteStreamEnded(peerId, why = 'closed') {
    if (this._isConference) {
      this._remoteStreams.delete(peerId);
      this._syncConferenceGrid();
      return;
    }
    // 1:1 call whose media connection broke down for good (after the grace
    // time for Wi-Fi hiccups): end it instead of leaving a frozen picture.
    // Matters most for room calls, where no server notices (v2.11.32)
    // Only a real breakdown – closing it ourselves reports 'closed'
    if (why === 'failed' && this._call && this._call.state === 'connected') {
      caToast(this.shadowRoot, caT('Verbindung zu {0} abgebrochen.', this._call.peerName || caT('der Gegenstelle')), 'error');
      this._terminateCall();
    }
  }

  /** Send an ICE-restart offer/answer to the partner (v2.59.0). */
  _sendRenegotiation(peerId, desc) {
    if (this._isConference) {
      if (this._signaling) this._signaling.sendRenegotiate(peerId, desc).catch(() => {});
      return;
    }
    if (!this._call) return;
    if (this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('RENEGO', { sdp: desc });
    } else if (this._signaling) {
      this._signaling.sendRenegotiate(this._call.peerId, desc).catch(() => {});
    }
  }

  async _handleRenegotiate(event) {
    if (!this._webrtc || !event || !event.sdp || !(this._call || this._isConference)) return;
    const peerId = this._isConference ? event.sender_id : 'p2p_default';
    try {
      const answer = await this._webrtc.applyRenegotiation(peerId, event.sdp);
      if (answer) this._sendRenegotiation(peerId, answer);
    } catch (err) {
      console.warn('[ChatAssistant] Renegotiation failed:', err);
    }
  }

  _onPeerConnState(peerId, state) {
    if (!this._call && !this._isConference) return;
    const name = this._isConference
      ? ((this._remoteStreams && this._remoteStreams.get(peerId) && this._remoteStreams.get(peerId).peerName) || '')
      : (this._call.peerName || '');
    if (state === 'reconnecting') {
      caToast(this.shadowRoot, name
        ? caT('Verbindung zu {0} wird wiederhergestellt …', name)
        : caT('Verbindung wird wiederhergestellt …'), 'info', 6000);
    } else if (state === 'recovered') {
      caToast(this.shadowRoot, caT('Verbindung wiederhergestellt.'), 'success', 2500);
    }
  }

  _updateConferenceBanner() {
    if (this._broadcastSync('_updateConferenceBanner')) return;
    const n = this._activeConferenceParticipants || 0;
    const bannerSub = this.shadowRoot.getElementById('confBannerSub');
    if (bannerSub) bannerSub.textContent = n > 0 ? caT('{0} im Gespräch · beitreten', n) : caT('Alle Stationen zusammen');
    const bannerBtn = this.shadowRoot.getElementById('btnJoinHauskonferenz');
    if (bannerBtn) bannerBtn.classList.toggle('live', n > 0);
  }

  _attachTranscript(event) {
    if (!event || !event.filename) return;
    const history = this._callHistory || [];
    if (event.is_conference && !event.partial) {
      // Left early, got the part so far: now the whole conference (v2.11.50)
      const early = history.find((h) => h.conference && h.transcriptPartial && Date.now() - h.timestamp < 24 * 3600 * 1000);
      if (early) {
        early.transcriptFile = event.filename;
        early.transcriptLines = event.lines || 0;
        early.transcriptPartial = false;
        this._persistHistory();
        if (!this._call) this._updateView();
        return;
      }
    }
    // The file arrives right after the call: newest entry without a transcript,
    // preferably the same partner, from the last few minutes
    const recent = history.filter((h) => !h.transcriptFile && Date.now() - h.timestamp < 10 * 60 * 1000);
    const names = String(event.peer_name || '').toLowerCase();
    // Conference transcripts belong to the conference entry, never to an
    // earlier call with one of its participants (v2.11.25)
    const target = event.is_conference
      ? recent.find((h) => h.conference)
      : (recent.find((h) => !h.conference && h.peerName && names.includes(String(h.peerName).toLowerCase()))
        || recent.find((h) => !h.conference));
    if (target) {
      target.transcriptFile = event.filename;
      target.transcriptLines = event.lines || 0;
      target.transcriptPartial = Boolean(event.partial);
    } else {
      // No matching entry (e.g. conference): add one so the transcript is reachable
      const item = {
        id: `call_${Date.now()}`,
        timestamp: Date.now(),
        peerName: event.peer_name || caT('Gespräch'),
        mode: 'audio',
        status: 'connected',
        duration: 0,
        transcriptFile: event.filename,
        transcriptLines: event.lines || 0,
        transcriptPartial: Boolean(event.partial),
        conference: Boolean(event.is_conference),
      };
      this._callHistory = [item, ...history].slice(0, 50);
    }
    this._persistHistory();
    if (!this._call) this._updateView();
  }

  async _openTranscript(item) {
    if (!item || !item.transcriptFile || !this._hass) return;
    let text;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/transcript/get', filename: item.transcriptFile });
      text = res && res.text;
    } catch (err) {
      const gone = err && err.code === 'not_found';
      caToast(this.shadowRoot, gone
        ? caT('Dieses Protokoll gibt es nicht mehr (Home Assistant behält die neuesten 200).')
        : caT('Protokoll konnte nicht geladen werden.'), 'error');
      if (gone) {
        item.transcriptFile = null;
        this._persistHistory();
        this._updateView();
      }
      return;
    }
    this._showTranscriptDialog({
      title: caT('Protokoll – {0}{1}', item.peerName || caT('Gespräch'), item.transcriptPartial ? caT(' (bis zum Verlassen)') : ''),
      text: text || '',
      filename: item.transcriptFile,
      timestamp: item.timestamp,
    });
  }

  /**
   * Try the transcription without a call (v2.60.0): speak or type, switch
   * between up to three people and save it as a protocol, which can then be
   * evaluated like a real one.
   */
  async _openTxTest() {
    const root = (this._uiRoot && this._uiRoot()) || this.shadowRoot;
    if (!root || !this._hass) return;
    caUiStyle(root);
    const names = ['Ich', caT('Person 2'), caT('Person 3')];
    try {
      const own = (this._hass.user && this._hass.user.name) || '';
      if (own) names[0] = own.split(' ')[0];
    } catch (e) { /* keep default */ }
    const st = { speaker: 0, count: 2, lines: [], live: '', stream: null, engine: null, running: false };
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog ca-tx-dialog ca-txt" role="dialog" aria-modal="true" aria-label="${caT('Transkription testen')}">
      <div class="ca-tx-top"><h3>${caT('Transkription testen')}</h3><button type="button" class="ca-tx-x" data-act="close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <p>${caT('Wähle, wer gerade spricht, und sprich oder tippe. Gespeichert landet es unter „Protokolle“ und lässt sich dort auswerten.')}</p>
      <div class="ca-tx-label">${caT('Personen')}</div>
      <div class="ca-txt-people"></div>
      <div class="ca-txt-lines" aria-live="polite"></div>
      <div class="ca-txt-status"></div>
      <div class="ca-tx-tools">
        <button type="button" class="ca-btn-filled" data-act="mic"><ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Sprechen')}</span></button>
        <input type="text" class="ca-txt-input" placeholder="${caT('Oder hier tippen und Enter')}" enterkeyhint="send" />
      </div>
      <div class="ca-dialog-actions ca-tx-foot">
        <button type="button" class="ca-btn-text" data-act="clear">${caT('Leeren')}</button>
        <button type="button" class="ca-btn-filled" data-act="save" disabled><ha-icon icon="mdi:content-save-outline"></ha-icon><span>${caT('Als Protokoll speichern')}</span></button>
      </div></div>`;
    const $ = (sel) => back.querySelector(sel);
    const people = $('.ca-txt-people');
    const list = $('.ca-txt-lines');
    const status = $('.ca-txt-status');
    const colors = ['var(--ca-primary)', 'var(--ca-green, #22c55e)', 'var(--ca-orange, #f59e0b)'];
    const renderPeople = () => {
      people.innerHTML = names.slice(0, st.count).map((n, i) => `
        <div class="ca-txt-person ${i === st.speaker ? 'active' : ''}" style="--who:${colors[i]}">
          <button type="button" data-speaker="${i}" aria-pressed="${i === st.speaker}" title="${caT('{0} spricht', caEscape(n))}"><ha-icon icon="mdi:account-voice"></ha-icon></button>
          <input type="text" data-name="${i}" value="${caEscape(n)}" maxlength="40" aria-label="${caT('Name Person {0}', i + 1)}" />
        </div>`).join('') + (st.count < 3
        ? `<button type="button" class="ca-txt-add" data-act="add" title="${caT('Dritte Person')}"><ha-icon icon="mdi:account-plus-outline"></ha-icon></button>`
        : `<button type="button" class="ca-txt-add" data-act="remove" title="${caT('Dritte Person entfernen')}"><ha-icon icon="mdi:account-minus-outline"></ha-icon></button>`);
    };
    const renderLines = () => {
      const color = (who) => colors[Math.max(0, names.indexOf(who))] || colors[0];
      list.innerHTML = (st.lines.length || st.live ? '' : `<div class="ca-txt-empty">${caT('Noch nichts gesagt.')}</div>`)
        + st.lines.map((l, i) => `<div class="ca-txt-line" style="--who:${color(l.sender)}"><b>${caEscape(l.sender)}:</b> <span>${caEscape(l.text)}</span><button type="button" data-del="${i}" aria-label="${caT('Zeile löschen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>`).join('')
        + (st.live ? `<div class="ca-txt-line live" style="--who:${colors[st.speaker]}"><b>${caEscape(names[st.speaker])}:</b> <span>${caEscape(st.live)} …</span></div>` : '');
      list.scrollTop = list.scrollHeight;
      $('[data-act="save"]').disabled = !st.lines.length;
    };
    const add = (text) => {
      const clean = String(text || '').trim();
      if (!clean) return;
      st.lines.push({ sender: names[st.speaker] || caT('Person {0}', st.speaker + 1), text: clean, time: Date.now() / 1000 });
      st.live = '';
      renderLines();
    };
    const stopMic = () => {
      st.running = false;
      if (st.engine) { st.engine.stop(); st.engine = null; }
      if (st.stream) { st.stream.getTracks().forEach((t) => t.stop()); st.stream = null; }
      st.live = '';
      const btn = $('[data-act="mic"]');
      btn.innerHTML = `<ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Sprechen')}</span>`;
      btn.classList.remove('danger');
      renderLines();
    };
    const startMic = async () => {
      const btn = $('[data-act="mic"]');
      btn.disabled = true;
      try {
        const mic = await caResolveDevice('audioinput');
        st.stream = await navigator.mediaDevices.getUserMedia({
          audio: mic.id ? { deviceId: { exact: mic.id } } : true,
        });
      } catch (err) {
        btn.disabled = false;
        status.textContent = window.isSecureContext === false
          ? caT('Ohne HTTPS gibt der Browser das Mikrofon nicht frei. Tippen geht trotzdem.')
          : caT('Mikrofon nicht verfügbar oder nicht erlaubt. Tippen geht trotzdem.');
        return;
      }
      const engine = new TranscriptionEngine({
        getHass: () => this._hass,
        onLocal: (text, isFinal) => {
          if (isFinal) add(text);
          else { st.live = String(text || '').trim(); renderLines(); }
        },
        onChange: () => {},
      });
      engine.configure((this._originConfig && this._originConfig.transcription) || this._config.transcription || 'auto');
      engine.prime();
      st.engine = engine;
      st.running = true;
      await engine.start(st.stream, false, { speaker: names[st.speaker], hideOutput: true });
      btn.disabled = false;
      if (!st.running) return;
      if (engine.mode === 'off') {
        status.textContent = caT('Keine Spracherkennung verfügbar (weder Home Assistant noch Browser). Tippen geht trotzdem.');
        stopMic();
        return;
      }
      status.textContent = engine.mode === 'ha'
        ? caT('Erkennung: {0}', engine.statusText.replace(/^Untertitel:\s*/, '') || 'Home Assistant')
        : caT('Erkennung: Spracherkennung des Browsers');
      btn.innerHTML = '<ha-icon icon="mdi:stop"></ha-icon><span>Stopp</span>';
      btn.classList.add('danger');
    };
    const close = () => { stopMic(); back.remove(); };
    back.addEventListener('click', async (ev) => {
      if (ev.target === back) { close(); return; }
      const sp = ev.target.closest('[data-speaker]');
      if (sp) {
        st.speaker = Number(sp.dataset.speaker);
        if (st.engine) st.engine._speaker = names[st.speaker];
        renderPeople();
        renderLines();
        return;
      }
      const del = ev.target.closest('[data-del]');
      if (del) { st.lines.splice(Number(del.dataset.del), 1); renderLines(); return; }
      const act = ev.target.closest('[data-act]');
      if (!act) return;
      const what = act.dataset.act;
      if (what === 'close') close();
      else if (what === 'add') { st.count = 3; renderPeople(); }
      else if (what === 'remove') { st.count = 2; if (st.speaker > 1) st.speaker = 0; renderPeople(); }
      else if (what === 'clear') { st.lines = []; st.live = ''; renderLines(); }
      else if (what === 'mic') { if (st.running) stopMic(); else startMic(); }
      else if (what === 'save') {
        act.disabled = true;
        try {
          const res = await this._hass.callWS({ type: 'chatassistant/transcript/save_test', station_id: this._stationId, lines: st.lines });
          if (!res || !res.filename) throw new Error('not saved');
          close();
          caToast(this.shadowRoot, caT('Testgespräch als Protokoll gespeichert.'), 'success');
          this._loadTranscripts();
          this._openTranscript({ transcriptFile: res.filename, peerName: caT('Testgespräch'), timestamp: Date.now() });
        } catch (err) {
          act.disabled = false;
          caToast(this.shadowRoot, err && err.code === 'transcripts_disabled'
            ? caT('Protokolle speichern ist ausgeschaltet (Integration → Konfigurieren → Datenschutz).')
            : caT('Speichern hat nicht geklappt.'), 'error');
        }
      }
    });
    back.addEventListener('input', (ev) => {
      const field = ev.target.closest('[data-name]');
      if (!field) return;
      const i = Number(field.dataset.name);
      const old = names[i];
      names[i] = field.value.trim().slice(0, 40) || caT('Person {0}', i + 1);
      st.lines.forEach((l) => { if (l.sender === old) l.sender = names[i]; });
      if (st.engine && i === st.speaker) st.engine._speaker = names[i];
      renderLines();
    });
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') { close(); return; }
      if (ev.key === 'Enter' && !ev.isComposing && ev.target.classList.contains('ca-txt-input')) {
        add(ev.target.value);
        ev.target.value = '';
      }
    });
    renderPeople();
    renderLines();
    root.appendChild(back);
    $('.ca-txt-input').focus();
  }

  _downloadText(text, name) {
    try {
      const blob = new Blob([text || ''], { type: 'text/plain;charset=utf-8' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    } catch (err) {
      caToast(this.shadowRoot, caT('Herunterladen ist in diesem Browser nicht möglich.'), 'error');
    }
  }

  _fileStamp(ts) {
    const d = new Date(ts || Date.now());
    const p2 = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}_${p2(d.getHours())}${p2(d.getMinutes())}`;
  }

  // Lines so far: from Home Assistant (everyone in the call), in room calls
  // from what this card has seen itself
  async _liveTranscriptText() {
    let entries = null;
    if (this._signaling && !(this._call && this._call.is_room)) {
      try {
        const res = await this._signaling.currentTranscript();
        if (res && res.active) entries = res.entries || [];
      } catch (err) {
        entries = null;
      }
    }
    if (!entries) entries = this._transcription ? this._transcription.log : [];
    const clock = (t) => {
      const n = Number(t);
      if (!n) return '--:--:--';
      return new Date(n > 1e12 ? n : n * 1000).toLocaleTimeString(caLocale());
    };
    return entries.map((e) => `[${clock(e.time)}] ${e.sender}: ${e.text}`).join('\n');
  }

  _openLiveTranscript() {
    const who = this._isConference ? caT('Hauskonferenz') : ((this._call && this._call.peerName) || caT('Gespräch'));
    this._showTranscriptDialog({ title: caT('Verlauf – {0}', who), live: true, timestamp: Date.now() });
  }

  // Transcript viewer: read, download, let a conversation agent work on it
  // (summary, tasks, minutes, translation or an own question; v2.11.50)
  async _showTranscriptDialog({ title, text = '', filename = null, timestamp = Date.now(), live = false }) {
    const root = this.shadowRoot;
    if (!root) return;
    caUiStyle(root);
    const prev = root.querySelector('.ca-tx-backdrop');
    if (prev && prev._close) prev._close();
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop ca-tx-backdrop';
    back.innerHTML = `<div class="ca-dialog ca-tx-dialog" role="dialog" aria-modal="true" aria-label="${caEscape(title)}">
      <div class="ca-tx-top"><h3>${caEscape(title)}</h3><button type="button" class="ca-tx-x" data-act="close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      ${live ? `<p>${caT('Wird laufend ergänzt. Das vollständige Protokoll steht nach dem Gespräch unter „Protokolle“.')}</p>` : ''}
      <pre class="ca-dialog-pre ca-tx-text" tabindex="0"></pre>
      <div class="ca-tx-label">${caT('KI-Assistent')}</div>
      <div class="ca-tx-tools">
        <select class="ca-tx-action" aria-label="${caT('Was soll der KI-Assistent tun?')}">
          <option value="summary">${caT('Zusammenfassen')}</option>
          <option value="tasks">${caT('Aufgaben &amp; Termine')}</option>
          <option value="minutes">${caT('Protokoll mit Beschlüssen')}</option>
          <option value="translate">${caT('Ins Englische übersetzen')}</option>
          <option value="custom">${caT('Eigene Frage …')}</option>
        </select>
        <select class="ca-tx-agent" aria-label="${caT('KI-Assistent')}" hidden></select>
        <button type="button" class="ca-btn-filled" data-act="ai"><ha-icon icon="mdi:creation"></ha-icon> ${caT('Auswerten')}</button>
      </div>
      <input type="text" class="ca-tx-prompt" placeholder="${caT('Frage oder Anweisung an den KI-Assistenten')}" hidden />
      <div class="ca-tx-result" hidden>
        <p class="ca-tx-result-head"></p>
        <pre class="ca-dialog-pre" tabindex="0"></pre>
      </div>
      <div class="ca-dialog-actions ca-tx-foot">
        <button type="button" class="ca-btn-text" data-act="dl-result" hidden>${caT('Ergebnis laden')}</button>
        <span class="ca-tx-dl-group">
        <select class="ca-tx-format" aria-label="${caT('Dateiformat')}">
          <option value="txt">${caT('Text (.txt)')}</option>
          <option value="md">${caT('Markdown (.md)')}</option>
          <option value="vtt">${caT('Untertitel (.vtt)')}</option>
        </select>
        <button type="button" class="ca-btn-filled" data-act="dl"><ha-icon icon="mdi:download"></ha-icon> ${caT('Herunterladen')}</button>
        </span>
      </div></div>`;
    const q = (sel) => back.querySelector(sel);
    const textEl = q('.ca-tx-text');
    const actionSel = q('.ca-tx-action');
    const agentSel = q('.ca-tx-agent');
    const promptEl = q('.ca-tx-prompt');
    const aiBtn = q('[data-act="ai"]');
    const resultBox = q('.ca-tx-result');
    const resultHead = q('.ca-tx-result-head');
    const resultPre = q('.ca-tx-result pre');
    const dlResult = q('[data-act="dl-result"]');
    let current = text;
    let result = '';
    let timer = null;
    const base = `Gespraech_${this._fileStamp(timestamp)}`;
    const show = (value) => {
      current = value;
      const atBottom = textEl.scrollHeight - textEl.scrollTop - textEl.clientHeight < 24;
      textEl.textContent = value || (live ? caT('Noch nichts mitgeschrieben – sobald jemand spricht, erscheint es hier.') : '(leer)');
      if (live && atBottom) textEl.scrollTop = textEl.scrollHeight;
    };
    const close = () => {
      clearInterval(timer);
      back.remove();
    };
    back._close = close;
    show(text);
    if (live) {
      show(await this._liveTranscriptText());
      timer = setInterval(async () => {
        if (!back.isConnected) { clearInterval(timer); return; }
        show(await this._liveTranscriptText());
      }, 3000);
    }
    actionSel.onchange = () => {
      promptEl.hidden = actionSel.value !== 'custom';
      if (!promptEl.hidden) promptEl.focus();
    };
    aiBtn.onclick = async () => {
      const action = actionSel.value;
      const prompt = promptEl.value.trim();
      if (action === 'custom' && !prompt) {
        promptEl.focus();
        return;
      }
      if (!current.trim()) {
        caToast(root, caT('Es gibt noch nichts auszuwerten.'), 'info');
        return;
      }
      if (action === 'brainstorm') {
        this._openBrainstormPicker({
          filename: filename && !live ? filename : null, text: current, agentId: agentSel.value || '', title,
        });
        return;
      }
      aiBtn.disabled = true;
      resultBox.hidden = false;
      dlResult.hidden = true;
      resultHead.textContent = caT('{0} – der Assistent arbeitet …', actionSel.selectedOptions[0].textContent);
      resultPre.textContent = '';
      const msg = { type: 'chatassistant/transcript/process', action, prompt, agent_id: agentSel.value || '' };
      if (filename && !live) msg.filename = filename;
      else msg.text = current;
      try {
        const res = await this._hass.callWS(msg);
        result = (res && res.text) || '';
        resultHead.textContent = `${actionSel.selectedOptions[0].textContent}${agentSel.hidden ? '' : ` · ${agentSel.selectedOptions[0].textContent}`}`;
        resultPre.textContent = result;
        dlResult.hidden = !result;
      } catch (err) {
        resultHead.textContent = caT('Der KI-Assistent konnte das nicht erledigen.');
        resultPre.textContent = (err && err.message) || String(err);
      } finally {
        aiBtn.disabled = false;
      }
    };
    back.addEventListener('click', (ev) => {
      if (ev.target === back) { close(); return; }
      const act = ev.target.closest('[data-act]');
      if (!act) return;
      if (act.dataset.act === 'close') close();
      else if (act.dataset.act === 'dl') {
        const fmt = q('.ca-tx-format').value;
        safeSetStorage('chatassistant_tx_format', fmt);
        this._downloadText(this._transcriptExport(current, fmt, title), `${base}.${fmt}`);
      }
      else if (act.dataset.act === 'dl-result') this._downloadText(result, `${base}_${actionSel.value}.txt`);
    });
    back.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') close();
      if (ev.key === 'Enter' && ev.target === promptEl && !ev.isComposing) aiBtn.click();
    });
    const fmtSel = q('.ca-tx-format');
    const lastFmt = safeGetStorage('chatassistant_tx_format', 'txt');
    if (['txt', 'md', 'vtt'].includes(lastFmt)) fmtSel.value = lastFmt;
    root.appendChild(back);
    q('[data-act="dl"]').focus();
    // Brainstorm installed: one more choice in the list (v2.61.1)
    this._loadMessageTargets().then(() => {
      if (!this._msgTargets || !this._msgTargets.brainstorm || actionSel.querySelector('[value="brainstorm"]')) return;
      const opt = document.createElement('option');
      opt.value = 'brainstorm';
      opt.textContent = caT('Nach Brainstorm (mit Kategorien)');
      actionSel.insertBefore(opt, actionSel.querySelector('[value="custom"]'));
    });
    // Several conversation agents installed: let the user pick one
    if (this._hass) {
      try {
        const res = await this._hass.callWS({ type: 'conversation/agent/list' });
        // The built-in Home Assistant agent only knows device commands
        const agents = ((res && res.agents) || []).filter((a) => !['homeassistant', 'conversation.home_assistant'].includes(a.id));
        if (agents.length) {
          // Preselect: the user's last choice, else the default from the options (D5)
          await this._loadMessageTargets();
          const preset = (this._msgTargets && this._msgTargets.agent) || '';
          agentSel.innerHTML = agents.map((a) => `<option value="${caEscape(a.id)}">${caEscape(a.name || a.id)}${a.id === preset ? caT(' (Standard)') : ''}</option>`).join('');
          const last = safeGetStorage('chatassistant_tx_agent', '');
          if (agents.some((a) => a.id === last)) agentSel.value = last;
          else if (agents.some((a) => a.id === preset)) agentSel.value = preset;
          agentSel.hidden = agents.length < 2;
          agentSel.onchange = () => safeSetStorage('chatassistant_tx_agent', agentSel.value);
        }
      } catch (err) {
        agentSel.hidden = true;
      }
    }
  }

  // Saves the call history; inline photos (base64) can outgrow the browser's
  // storage, so on a full quota they are dropped, oldest first
  _persistHistory() {
    const list = this._callHistory || [];
    const save = (items) => {
      try {
        window.localStorage.setItem('chatassistant_call_history', JSON.stringify(items));
        return true;
      } catch (e) {
        return false;
      }
    };
    if (typeof window === 'undefined' || !window.localStorage || save(list)) return;
    const slim = list.map((h) => ({ ...h }));
    for (let i = slim.length - 1; i >= 0; i -= 1) {
      if (!slim[i].snapshotData) continue;
      slim[i].snapshotData = null;
      if (save(slim)) {
        this._callHistory = slim;
        return;
      }
    }
    console.warn('[ChatAssistant] Call history could not be saved (browser storage full).');
  }

  _addCallHistory(peerName, mode, status, duration = 0, snapUrl = null, snapData = null) {
    const callId = `call_${Date.now()}`;
    this._activeCallHistoryId = callId;
    const resolvedUrl = snapUrl || this._currentCallSnapshotUrl || null;
    const resolvedData = snapData || (!resolvedUrl ? this._currentCallSnapshot : null) || null;
    const item = {
      id: callId,
      timestamp: Date.now(),
      peerName: peerName || caT('Unbekannt'),
      mode: mode || 'video',
      status: status || 'connected',
      duration: duration || 0,
      snapshotUrl: resolvedUrl,
      snapshotData: resolvedData,
    };
    this._callHistory = [item, ...(this._callHistory || [])].slice(0, 50);
    this._persistHistory();
    this._currentCallSnapshot = null;
    this._currentCallSnapshotUrl = null;
    // Room calls never pass Home Assistant: report them to the call log
    if (this._call && this._call.is_room && this._callLog && this._callLog.enabled && status !== 'quick_reply') {
      this._hass.callWS({ type: 'chatassistant/call_log/add', station_id: this._stationId, source: 'room',
        items: [{ timestamp: item.timestamp - (item.duration || 0) * 1000, peerName: item.peerName, mode: item.mode, status: item.status, duration: item.duration }] }).catch(() => {});
    }
    clearTimeout(this._callLogTimer);
    this._callLogTimer = setTimeout(() => this._loadCallLog(), 1500);
  }

  async _clearCallHistory() {
    const count = (this._callHistory || []).length;
    if (!count) return;
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Verlauf leeren?'),
      message: count === 1 ? caT('Ein Eintrag wird auf diesem Gerät entfernt. Gespeicherte Protokolle und Schnappschüsse bleiben in Home Assistant.') : caT('{0} Einträge werden auf diesem Gerät entfernt. Gespeicherte Protokolle und Schnappschüsse bleiben in Home Assistant.', count),
      confirmText: caT('Leeren'),
      danger: true,
    });
    if (!ok) return;
    this._callHistory = [];
    safeSetStorage('chatassistant_call_history', '[]');
    this._updateView();
  }

  _captureAndSaveSnapshot(videoElement, reason = 'auto') {
    if (!videoElement) return;
    const snap = this._chat ? this._chat.captureSnapshot(videoElement) : null;
    if (!snap) return;
    this._currentCallSnapshot = snap;

    if (this._hass && this._hass.connection) {
      const ts = Date.now();
      const peerName = this._call ? this._call.peerName : caT('Besucher');
      this._hass.connection.sendMessagePromise({
        type: 'chatassistant/save_snapshot',
        image: snap,
        timestamp: ts,
        peer_name: peerName,
      }).then((res) => {
        if (res && res.url) {
          this._currentCallSnapshotUrl = res.url;
          if (this._activeCallHistoryId && this._callHistory) {
            const found = this._callHistory.find((h) => h.id === this._activeCallHistoryId);
            if (found) {
              found.snapshotUrl = res.url;
              found.snapshotData = null; // the server copy replaces the inline one
              this._persistHistory();
              // Taken mid-call: the history is redrawn after hanging up (v2.11.38)
              if (!this._call) this._updateView();
            }
          }
        }
      }).catch((err) => {
        console.warn('[ChatAssistant] Error archiving snapshot to backend:', err);
      });
    }
  }

  async _deleteSnapshot(item) {
    if (!item) return;
    if (item.snapshotUrl && this._hass && this._hass.connection) {
      const filename = item.snapshotUrl.split('/').pop();
      try {
        await this._hass.connection.sendMessagePromise({
          type: 'chatassistant/delete_snapshot',
          filename: filename,
        });
      } catch (err) {
        console.warn('[ChatAssistant] Could not delete snapshot on backend:', err);
      }
    }
    item.snapshotUrl = null;
    item.snapshotData = null;
    this._persistHistory();
    this._activeSnapshotModal = null;
    this._updateView();
  }

  _sendQuickReply(text) {
    if (!this._call) return;
    this._audioSynth.stop();
    const peerId = this._call.peerId;
    if (this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('CHAT', { text: caT('⚡ Schnellantwort: {0}', text), timestamp: Date.now() });
      this._roomClient.sendSignal('REJECT', { reason: caT('Schnellantwort: {0}', text) });
    } else if (this._signaling) {
      Promise.resolve(this._signaling.sendChatMessage(peerId, caT('⚡ Schnellantwort: {0}', text))).catch(() => {});
      this._signaling.sendReject(peerId, caT('Schnellantwort: {0}', text)).catch(() => {});
    }
    this._addCallHistory(
      this._call.peerName,
      this._call.mode,
      'quick_reply',
      0,
      this._currentCallSnapshotUrl,
      this._currentCallSnapshot
    );
    caToast(this.shadowRoot, caT('Schnellantwort gesendet:\n„{0}“', text), 'success');
    this._terminateCall();
  }

  async _triggerDoorOpen() {
    const entity = this._config.door_entity;
    if (!entity || !this._hass) return;
    const domain = entity.split('.')[0];
    let service = 'turn_on';
    if (domain === 'lock') service = 'unlock';
    else if (domain === 'button') service = 'press';

    try {
      await this._hass.callService(domain, service, { entity_id: entity });
      const toast = this.shadowRoot.getElementById('doorToast');
      if (toast) {
        toast.style.display = 'block';
        setTimeout(() => { if (toast) toast.style.display = 'none'; }, 2400);
      }
    } catch (err) {
      caToast(this.shadowRoot, caT('Türöffner hat nicht reagiert: {0}', err.message), 'error');
    }
  }

  _confTileHtml(pid, info) {
    const localMuted = Boolean(this._peerLocalMuted && this._peerLocalMuted.get(pid));
    const vol = this._peerVolumes && this._peerVolumes.has(pid) ? this._peerVolumes.get(pid) : 1;
    const volPct = Math.round((localMuted ? 0 : vol) * 100);
    return `
                <div class="conf-tile" id="tile-${this._escape(pid)}">
                  <video class="conf-video" id="video-${this._escape(pid)}" autoplay playsinline></video>
                  <div class="conf-tile-badge"><ha-icon class="ca-i" icon="mdi:account"></ha-icon> ${this._escape(info.peerName || pid)}${caVersionChip(this._peerVersionCompat(pid))}<ha-icon class="ca-i ca-tile-mute" icon="mdi:microphone-off"${this._peerMutes.get(pid) ? '' : ' hidden'} title="stumm"></ha-icon></div>
                  <div class="conf-tile-audio" data-pid="${this._escape(pid)}">
                    <button type="button" class="conf-tile-vol-btn" data-pid="${this._escape(pid)}" title="${localMuted ? caT('Für mich laut schalten') : caT('Für mich stummschalten')}" aria-label="${caT('Teilnehmer stummschalten')}"><ha-icon icon="mdi:${localMuted ? 'volume-off' : 'volume-high'}"></ha-icon></button>
                    <input type="range" class="conf-tile-slider" data-pid="${this._escape(pid)}" min="0" max="100" value="${volPct}" aria-label="${caT('Lautstärke für {0}', this._escape(info.peerName || pid))}" />
                  </div>
                </div>`;
  }

  _bindConfTileAudio(peerId) {
    const tile = this.shadowRoot.getElementById(`tile-${peerId}`);
    if (!tile) return;
    const btn = tile.querySelector('.conf-tile-vol-btn');
    const slider = tile.querySelector('.conf-tile-slider');
    const apply = () => {
      const videoEl = this.shadowRoot.getElementById(`video-${peerId}`);
      const muted = Boolean(this._peerLocalMuted.get(peerId));
      const vol = this._peerVolumes.has(peerId) ? this._peerVolumes.get(peerId) : 1;
      if (videoEl) {
        videoEl.muted = muted;
        try { videoEl.volume = Math.max(0, Math.min(1, vol)); } catch (_e) { /* iOS locks volume */ }
      }
      if (btn) {
        btn.title = muted ? caT('Für mich laut schalten') : caT('Für mich stummschalten');
        const ic = btn.querySelector('ha-icon');
        if (ic) ic.setAttribute('icon', muted ? 'mdi:volume-off' : 'mdi:volume-high');
      }
      if (slider) slider.value = String(Math.round((muted ? 0 : vol) * 100));
    };
    if (btn) {
      btn.onclick = (e) => {
        e.stopPropagation();
        this._peerLocalMuted.set(peerId, !this._peerLocalMuted.get(peerId));
        apply();
      };
    }
    if (slider) {
      slider.oninput = (e) => {
        e.stopPropagation();
        const v = Math.max(0, Math.min(1, Number(slider.value) / 100));
        this._peerVolumes.set(peerId, v);
        this._peerLocalMuted.set(peerId, v === 0);
        apply();
      };
    }
    apply();
  }

  // Add/remove only the tiles that changed, so a peer joining or leaving
  // does not close the chat or restart every video (v2.11.39)
  _syncConferenceGrid() {
    if (this._broadcastSync('_syncConferenceGrid')) return;
    const grid = this.shadowRoot.getElementById('conferenceGrid');
    if (!grid) {
      this._updateView();
      this._bindMediaElements();
      return;
    }
    grid.querySelectorAll('.conf-tile:not(.conf-local-tile)').forEach((tile) => {
      if (!this._remoteStreams.has(tile.id.slice(5))) tile.remove();
    });
    this._remoteStreams.forEach((info, pid) => {
      if (this.shadowRoot.getElementById(`tile-${pid}`)) return;
      // Not through a <template>: its content lives in an inert document,
      // and iOS WebKit decodes such a video but never paints it (v2.11.46)
      grid.insertAdjacentHTML('beforeend', this._confTileHtml(pid, info).trim());
    });
    this._remoteStreams.forEach((info, pid) => this._scheduleVideoCheck(pid));
    grid.className = `conference-grid count-${Math.min(this._remoteStreams.size + 1, 6)}`;
    const count = this.shadowRoot.getElementById('confCount');
    if (count) count.textContent = String(this._remoteStreams.size + 1);
    this._bindMediaElements();
  }

  _onRemoteStream(arg1, arg2, arg3) {
    let peerId, stream, peerName;
    if (arg2) {
      peerId = arg1;
      stream = arg2;
      peerName = arg3;
    } else {
      peerId = this._call ? this._call.peerId : 'p2p_default';
      stream = arg1;
      peerName = this._call ? this._call.peerName : '';
    }
    if (this._isConference) {
      this._remoteStreams.set(peerId, { stream, peerName: peerName || peerId });
      if (this._confPeers) this._confPeers.add(peerName || peerId);
      this._syncConferenceGrid();
      if (this._isMuted) this._sendMuteState();
      this._scheduleVideoCheck(peerId);
    } else {
      this._remoteStream = stream;
      this._bindMediaElements();
    }
  }

  _bindMediaElements() {
    if (this._broadcastSync('_bindMediaElements')) return;
    this._applySink();
    if (this._isConference) {
      const localVideo = this.shadowRoot.getElementById('localVideo');
      if (localVideo && this._webrtc && this._webrtc._localStream) {
        localVideo.srcObject = this._webrtc._localStream;
      }
      this._remoteStreams.forEach((info, peerId) => {
        const videoEl = this.shadowRoot.getElementById(`video-${peerId}`);
        if (videoEl && info.stream && videoEl.srcObject !== info.stream) {
          videoEl.srcObject = info.stream;
        }
        this._bindConfTileAudio(peerId);
        if (videoEl && info.stream) this._ensurePlaying(videoEl);
      });
      return;
    }

    const remoteVideo = this.shadowRoot.getElementById('remoteVideo');
    const localVideo = this.shadowRoot.getElementById('localVideo');

    if (remoteVideo && this._remoteStream) {
      if (remoteVideo.srcObject !== this._remoteStream) remoteVideo.srcObject = this._remoteStream;
      this._ensurePlaying(remoteVideo);
      if (this._autoSnapshotOnCall && this._call && this._call.mode === 'video' && !this._currentCallSnapshot) {
        remoteVideo.onplaying = () => {
          setTimeout(() => {
            if (this._call && !this._currentCallSnapshot && remoteVideo.videoWidth > 0) {
              this._captureAndSaveSnapshot(remoteVideo, 'auto');
            }
          }, 1200);
        };
      }
    }
    if (localVideo && this._webrtc && this._webrtc._localStream) {
      localVideo.srcObject = this._webrtc._localStream;
    }
  }

  // iOS (Safari and the Companion app) refuses autoplay with sound:
  // the remote video then stays on its first black frame while the own,
  // muted picture runs. Start it muted and offer a tap for the sound (v2.11.43)
  _ensurePlaying(videoEl) {
    if (!videoEl || !videoEl.paused || videoEl._caPlayPending) return;
    videoEl._caPlayPending = true;
    const done = () => { videoEl._caPlayPending = false; };
    const p = videoEl.play();
    if (!p || typeof p.then !== 'function') { done(); return; }
    p.then(done).catch((err) => {
      if (!err || err.name !== 'NotAllowedError') { done(); return; }
      videoEl.muted = true;
      videoEl.play().then(() => {
        done();
        this._showUnmuteHint(videoEl);
      }).catch((err2) => {
        done();
        console.warn('[ChatAssistant] Remote video blocked:', err2);
        this._showUnmuteHint(videoEl);
      });
    });
  }

  // A remote tile that stays black: say so in the tile and write what the
  // browser actually receives to the HA log for debugging (v2.11.44)
  _scheduleVideoCheck(peerId, delay = 7000) {
    if (!this._videoChecks) this._videoChecks = new Set();
    if (this._videoChecks.has(peerId)) return;
    this._videoChecks.add(peerId);
    setTimeout(() => this._videoChecks.delete(peerId), delay + 100);
    setTimeout(() => this._checkRemoteVideo(peerId).catch((err) =>
      console.warn('[ChatAssistant] Video check failed:', err)), delay);
  }

  async _checkRemoteVideo(peerId, round = 0) {
    if (!this._isConference || !this._remoteStreams.has(peerId)) return;
    const videoEl = this.shadowRoot.getElementById(`video-${peerId}`);
    if (!videoEl) return;
    if (videoEl.videoWidth > 0 && !videoEl.paused) {
      const old = videoEl.parentElement.querySelector('.conf-diag');
      if (old) old.remove();
      return;
    }
    const info = this._remoteStreams.get(peerId) || {};
    const peer = this._webrtc && this._webrtc._peers.get(peerId);
    // A station without camera (or listen-only) negotiates video as sendonly
    // from our side: no picture is expected, so no overlay and no log warning
    // (v2.62.1, seen with a PC without camera)
    if (peer && peer.pc.signalingState === 'stable') {
      const receivesVideo = peer.pc.getTransceivers().some((t) => {
        const dir = t.currentDirection || t.direction;
        return t.receiver.track && t.receiver.track.kind === 'video'
          && (dir === 'recvonly' || dir === 'sendrecv');
      });
      if (!receivesVideo) {
        const old = videoEl.parentElement.querySelector('.conf-diag');
        if (old) old.remove();
        return;
      }
    }
    const diag = {
      version: CA_VERSION,
      videoSize: `${videoEl.videoWidth}x${videoEl.videoHeight}`,
      ua: navigator.userAgent,
      peer: info.peerName || peerId,
      hasStream: !!info.stream,
      tracks: info.stream ? info.stream.getTracks().map((t) =>
        `${t.kind}:${t.readyState}${t.muted ? ':muted' : ''}${t.enabled ? '' : ':disabled'}`) : [],
      srcObject: !!videoEl.srcObject,
      paused: videoEl.paused,
      readyState: videoEl.readyState,
      conn: peer ? peer.pc.connectionState : 'no-peer',
      ice: peer ? peer.pc.iceConnectionState : '',
      signaling: peer ? peer.pc.signalingState : '',
      transceivers: peer ? peer.pc.getTransceivers().map((t) =>
        `${t.receiver.track ? t.receiver.track.kind : '?'}:${t.currentDirection || t.direction}`) : [],
    };
    if (peer) {
      try {
        const stats = await peer.pc.getStats();
        const codecs = {};
        stats.forEach((r) => { if (r.type === 'codec') codecs[r.id] = r.mimeType; });
        stats.forEach((r) => {
          if (r.type === 'inbound-rtp' && (r.kind || r.mediaType) === 'video') {
            diag.inVideo = {
              bytes: r.bytesReceived, packets: r.packetsReceived,
              decoded: r.framesDecoded, dropped: r.framesDropped,
              codec: codecs[r.codecId] || '', w: r.frameWidth, h: r.frameHeight,
            };
          }
          if (r.type === 'outbound-rtp' && (r.kind || r.mediaType) === 'video') {
            diag.outVideoBytes = r.bytesSent;
          }
        });
      } catch (e) {
        diag.statsError = String(e);
      }
    }
    // Shown in the tile itself: the log write needs an admin user
    const tile = videoEl.parentElement;
    if (tile) {
      let el = tile.querySelector('.conf-diag');
      if (!el) {
        el = document.createElement('div');
        el.className = 'conf-diag';
        tile.appendChild(el);
      }
      const iv = diag.inVideo || {};
      const head = videoEl.videoWidth > 0
        ? caT('Bild {0} wird geliefert', diag.videoSize)
        : (iv.bytes > 0 ? caT('Bild kommt an, wird aber nicht angezeigt') : caT('Kein Bild von dieser Station empfangen'));
      el.textContent = `${head}\nv${diag.version} · ${diag.conn}/${diag.ice} · Stream ${diag.hasStream ? 'ja' : 'nein'}`
        + caT(' · Spuren {0} · Video ein: {1} B, {2} Bilder', diag.tracks.join(', ') || '–', iv.bytes || 0, iv.decoded || 0)
        + ` ${iv.codec || ''} ${iv.w ? `${iv.w}x${iv.h}` : ''} · aus: ${diag.outVideoBytes || 0} B`
        + ` · ${diag.paused ? 'pausiert' : caT('läuft')} rs${diag.readyState} · ${diag.transceivers.join(', ')}`;
    }
    // Look again: the numbers show whether data keeps coming
    if (round < 3) {
      setTimeout(() => this._checkRemoteVideo(peerId, round + 1).catch(() => {}), 7000);
    }
    if (round > 0) return;
    console.warn('[ChatAssistant] Remote video check:', diag);
    if (this._hass) {
      this._hass.callService('system_log', 'write', {
        message: `ChatAssistant: remote video check ${JSON.stringify(diag)}`,
        level: 'warning',
        logger: 'custom_components.chatassistant.card',
      }).catch(() => {});
    }
    if (videoEl.paused) this._ensurePlaying(videoEl);
  }

  _showUnmuteHint(videoEl) {
    const tile = videoEl.parentElement;
    if (!tile || tile.querySelector('.ca-unmute')) return;
    const btn = document.createElement('button');
    btn.className = 'ca-unmute';
    btn.type = 'button';
    btn.innerHTML = `<ha-icon icon="mdi:volume-high"></ha-icon> ${caT('Tippen für Ton')}`;
    btn.onclick = (ev) => {
      ev.stopPropagation();
      // One tap is a user gesture: unmute every remote video at once
      this.shadowRoot.querySelectorAll('video:not(#localVideo)').forEach((v) => {
        v.muted = false;
        v.play().catch(() => {});
      });
      this.shadowRoot.querySelectorAll('.ca-unmute').forEach((b) => b.remove());
    };
    tile.appendChild(btn);
  }

  _startTranscription() {
    if (!this._transcription) return;
    const stream = this._webrtc ? this._webrtc._localStream : null;
    this._transcription.start(stream, this._isMuted).catch((err) =>
      console.warn('[ChatAssistant] Transcription start failed:', err));
  }

  // In a conference several people talk: label lines with the station name
  _conferenceName(senderId) {
    if (!this._isConference || !senderId) return '';
    const station = (this._stations || []).find((s) => s.station_id === senderId || s.id === senderId);
    return station ? (station.name || station.station_name || '') : '';
  }

  // Mute/camera buttons always drawn from the real state, so a re-render
  // (chat opened, station list update) cannot show a muted mic as on (v2.11.36)
  // ---- Transcription only with consent (v2.11.48) -----------------------
  // Nothing is transcribed by itself any more. "Mitschreiben" asks the
  // others; every station transcribes only its own voice, and only after
  // its user agreed (the asking side by pressing, the others by accepting).
  // States: off | requested (waiting) | asked (prompt shown) | on
  _resetTranscriptConsent() {
    this._txState = 'off';
    this._txAskers = new Set();
    if (this._transcription) {
      this._transcription.stop();
      this._transcription.clearLog();
    }
    this._renderTxUi();
  }

  _txAvailable() {
    return (this._config.transcription || 'auto') !== 'off';
  }

  _txBtnHtml() {
    if (!this._txAvailable()) return '';
    const st = this._txState || 'off';
    const label = st === 'on' ? caT('Mitschreiben beenden')
      : st === 'requested' ? caT('Anfrage zum Mitschreiben zurückziehen')
        : caT('Mitschreiben (Untertitel) – fragt die anderen um Zustimmung');
    const icon = st === 'on' ? 'closed-caption' : st === 'requested' ? 'timer-sand' : 'closed-caption-outline';
    return `<button class="circle-btn ${st === 'on' ? 'tx-on' : ''}" id="btnTranscribe" title="${label}" aria-label="${label}" aria-pressed="${st === 'on'}"><ha-icon icon="mdi:${icon}"></ha-icon></button>`;
  }

  async _sendTxConsent(action) {
    if (this._call && this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('TX_CONSENT', { action, senderName: this._myLabel || this._stationName });
      return 1;
    }
    if (!this._signaling) return 0;
    try {
      const res = await this._signaling.sendTranscriptConsent(action);
      return (res && res.delivered) || 0;
    } catch (err) {
      console.warn('[ChatAssistant] Consent message failed:', err);
      return 0;
    }
  }

  _startOwnTranscription() {
    if (this._txState === 'on') return;
    this._txState = 'on';
    this._startTranscription();
    this._renderTxUi();
  }

  async _onTxButton() {
    const st = this._txState || 'off';
    if ((st === 'off' || st === 'asked') && this._transcription) this._transcription.prime();
    if (st === 'on' || st === 'requested') {
      this._txState = 'off';
      if (this._transcription) this._transcription.stop();
      this._renderTxUi();
      this._updateSubtitles();
      await this._sendTxConsent('stop');
      return;
    }
    if (st === 'asked') {
      this._answerTxRequest(true);
      return;
    }
    this._txState = 'requested';
    this._renderTxUi();
    const delivered = await this._sendTxConsent('request');
    if (!delivered) {
      this._txState = 'off';
      this._renderTxUi();
      caToast(this.shadowRoot, caT('Die Gegenseite ist nicht erreichbar und kann dem Mitschreiben nicht zustimmen. Es wird nichts transkribiert.'), 'info');
      return;
    }
    caToast(this.shadowRoot, caT('Anfrage gesendet – mitgeschrieben wird erst nach Zustimmung.'), 'info');
  }

  _answerTxRequest(accept) {
    this._txAskers = new Set();
    if (accept) {
      if (this._transcription) this._transcription.prime();
      this._startOwnTranscription();
      this._sendTxConsent('accept');
    } else {
      this._txState = 'off';
      this._renderTxUi();
      this._sendTxConsent('decline');
    }
  }

  _onTranscriptConsent(event) {
    if (!this._call) return;
    const who = event.sender_name || caT('Gegenseite');
    switch (event.action) {
      case 'request':
        if (this._txState === 'on') {
          // Already agreed in this call: just say yes again
          this._sendTxConsent('accept');
          return;
        }
        if (this._txState === 'requested') {
          // Both asked at the same time: that is consent from both sides
          this._answerTxRequest(true);
          return;
        }
        if (!this._txAskers) this._txAskers = new Set();
        this._txAskers.add(who);
        this._txState = 'asked';
        this._renderTxUi();
        break;
      case 'accept':
        if (this._txState === 'requested' || this._txState === 'asked') {
          this._startOwnTranscription();
        }
        caToast(this.shadowRoot, caT('{0} ist einverstanden – es wird mitgeschrieben.', who), 'success');
        break;
      case 'decline':
        if (this._txState === 'requested') {
          // In a conference the others may still agree: keep waiting there
          if (!this._isConference) {
            this._txState = 'off';
            this._renderTxUi();
          }
        }
        caToast(this.shadowRoot, caT('{0} möchte nicht, dass mitgeschrieben wird.', who), 'info');
        break;
      case 'stop':
        if (this._txAskers) this._txAskers.delete(who);
        if (this._txState !== 'off') {
          this._txState = 'off';
          if (this._transcription) this._transcription.stop();
          this._renderTxUi();
          this._updateSubtitles();
        }
        caToast(this.shadowRoot, caT('{0} hat das Mitschreiben beendet.', who), 'info');
        break;
      default:
        break;
    }
  }

  // Button and consent prompt, updated in place (no view rebuild)
  _renderTxUi() {
    if (this._broadcastSync('_renderTxUi')) return;
    if (!this.shadowRoot) return;
    const btn = this.shadowRoot.getElementById('btnTranscribe');
    if (btn) {
      this._swapCallButton('btnTranscribe', this._txBtnHtml());
      btn.classList.toggle('tx-on', this._txState === 'on');
    }
    const stage = this.shadowRoot.querySelector('.stage');
    // While writing along: the whole history so far, one tap away (v2.11.50)
    let logBtn = this.shadowRoot.getElementById('btnTxLog');
    if (this._txState === 'on' && stage) {
      if (!logBtn) {
        logBtn = document.createElement('button');
        logBtn.id = 'btnTxLog';
        logBtn.className = 'tx-log-btn';
        logBtn.title = caT('Bisher Mitgeschriebenes ansehen, herunterladen oder vom KI-Assistenten auswerten lassen');
        logBtn.innerHTML = `<span class="tx-rec-dot"></span> ${caT('Mitschrift')}`;
        logBtn.onclick = () => this._openLiveTranscript();
        stage.appendChild(logBtn);
      }
    } else if (logBtn) {
      logBtn.remove();
    }
    let prompt = this.shadowRoot.getElementById('txConsent');
    if (this._txState !== 'asked') {
      if (prompt) prompt.remove();
      return;
    }
    if (!stage) return;
    const names = Array.from(this._txAskers || []).join(', ') || caT('Die Gegenseite');
    if (!prompt) {
      prompt = document.createElement('div');
      prompt.id = 'txConsent';
      prompt.className = 'tx-consent';
      prompt.setAttribute('role', 'alertdialog');
      stage.appendChild(prompt);
    }
    prompt.innerHTML = `
      <div class="tx-consent-text"><ha-icon class="ca-i" icon="mdi:closed-caption-outline"></ha-icon>
        <span><b>${this._escape(names)}</b> ${caT('möchte das Gespräch mitschreiben (Untertitel und Gesprächsprotokoll). Deine Stimme wird nur mit deiner Zustimmung transkribiert.')}</span></div>
      <div class="tx-consent-actions">
        <button class="tx-no" id="btnTxNo">${caT('Ablehnen')}</button>
        <button class="tx-yes" id="btnTxYes">${caT('Zustimmen')}</button>
      </div>`;
    prompt.querySelector('#btnTxYes').onclick = () => this._answerTxRequest(true);
    prompt.querySelector('#btnTxNo').onclick = () => this._answerTxRequest(false);
  }

  _muteBtnHtml() {
    const label = this._isMuted ? caT('Mikrofon ist stumm – einschalten (M)') : caT('Mikrofon stummschalten (M)');
    return `<button class="circle-btn ${this._isMuted ? 'off' : ''}" id="btnMute" title="${label}" aria-label="${label}" aria-pressed="${this._isMuted}"><ha-icon icon="mdi:${this._isMuted ? 'microphone-off' : 'microphone'}"></ha-icon></button>`;
  }

  _cameraBtnHtml() {
    const label = this._isVideoDisabled ? caT('Kamera ist aus – einschalten') : caT('Kamera ausschalten');
    return `<button class="circle-btn ${this._isVideoDisabled ? 'off' : ''}" id="btnCamera" title="${label}" aria-label="${label}" aria-pressed="${this._isVideoDisabled}"><ha-icon icon="mdi:${this._isVideoDisabled ? 'video-off' : 'video'}"></ha-icon></button>`;
  }

  // Update the live button in place (keeps its click handler and focus)
  _swapCallButton(id, html) {
    const btn = this.shadowRoot.getElementById(id);
    if (!btn) return;
    const tpl = document.createElement('template');
    tpl.innerHTML = html;
    const fresh = tpl.content.firstElementChild;
    for (const attr of ['class', 'title', 'aria-label', 'aria-pressed']) {
      const value = fresh.getAttribute(attr);
      if (value === null) btn.removeAttribute(attr);
      else btn.setAttribute(attr, value);
    }
    btn.innerHTML = fresh.innerHTML;
  }

  _toggleMute() {
    this._isMuted = !this._isMuted;
    if (this._webrtc) this._webrtc.toggleMicrophone(this._isMuted);
    if (this._transcription) this._transcription.setMuted(this._isMuted);
    this._swapCallButton('btnMute', this._muteBtnHtml());
    this._sendMuteState();
    if (this._isMuted) this._startMuteWatch();
    else this._stopMuteWatch();
    this._renderMuteUi();
  }

  // The others see a muted microphone at once (v2.27.0)
  _sendMuteState() {
    if (!this._call) return;
    const muted = !!this._isMuted;
    if (this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('MUTE', { muted });
    } else if (this._signaling) {
      this._signaling.sendMuteState(this._isConference ? 'all' : this._call.peerId, muted).catch(() => {});
    }
  }

  _onPeerMuted(event) {
    if (!this._call) return;
    const muted = !!event.muted;
    if (this._isConference) {
      if (!event.sender_id) return;
      this._peerMutes.set(event.sender_id, muted);
    } else {
      this._peerMuted = muted;
    }
    this._renderMuteUi();
  }

  _muteTagsHtml() {
    const peer = this._call ? this._call.peerName : '';
    return `
            <div class="ca-mute-tags" aria-live="polite">
              <div class="ca-mute-tag self" id="selfMuteTag"${this._isMuted ? '' : ' hidden'}><ha-icon icon="mdi:microphone-off"></ha-icon> ${caT('Du bist stumm')}</div>
              ${this._isConference ? '' : `<div class="ca-mute-tag" id="peerMuteTag"${this._peerMuted ? '' : ' hidden'}><ha-icon icon="mdi:microphone-off"></ha-icon> ${caT('{0} ist stumm', this._escape(peer || caT('Gegenüber')))}</div>`}
            </div>`;
  }

  _renderMuteUi() {
    if (this._broadcastSync('_renderMuteUi')) return;
    const root = this.shadowRoot;
    if (!root) return;
    this._swapCallButton('btnMute', this._muteBtnHtml());
    const show = (el, on) => { if (el) el.hidden = !on; };
    show(root.getElementById('selfMuteTag'), this._isMuted);
    show(root.getElementById('selfTileMute'), this._isMuted);
    show(root.getElementById('peerMuteTag'), !!this._peerMuted);
    if (this._isConference) {
      for (const pid of this._remoteStreams.keys()) {
        const tile = root.getElementById(`tile-${pid}`);
        show(tile && tile.querySelector('.ca-tile-mute'), !!this._peerMutes.get(pid));
      }
    }
  }

  // Talking while muted: listen on a copy of the microphone (the muted
  // track itself is silent) and point at the button (v2.27.0)
  _startMuteWatch() {
    this._stopMuteWatch();
    const stream = this._webrtc ? this._webrtc._localStream : null;
    const track = stream ? stream.getAudioTracks()[0] : null;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!track || !Ctx) return;
    try {
      const probe = track.clone();
      probe.enabled = true;
      const ctx = new Ctx();
      ctx.resume().catch(() => {});
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      ctx.createMediaStreamSource(new MediaStream([probe])).connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      let loud = 0;
      const timer = setInterval(() => {
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (const v of buf) { const d = (v - 128) / 128; sum += d * d; }
        loud = Math.sqrt(sum / buf.length) > 0.06 ? loud + 1 : Math.max(0, loud - 1);
        if (loud >= 5 && Date.now() - (this._muteHintAt || 0) > 15000) {
          this._muteHintAt = Date.now();
          loud = 0;
          this._showMutedSpeakingHint();
        }
      }, 200);
      this._muteWatch = { probe, ctx, timer };
    } catch (err) {
      console.warn('[ChatAssistant] Mute watch failed:', err);
    }
  }

  _stopMuteWatch() {
    const watch = this._muteWatch;
    if (!watch) return;
    this._muteWatch = null;
    clearInterval(watch.timer);
    try { watch.probe.stop(); } catch (err) { /* already stopped */ }
    watch.ctx.close().catch(() => {});
  }

  // ---------- Device choice (v2.29.0) ----------
  async _snapshotDevices() {
    const all = [...await caListDevices('audioinput'), ...await caListDevices('videoinput'), ...await caListDevices('audiooutput')];
    const before = this._knownDevices;
    this._knownDevices = new Map(all.map((d) => [`${d.kind}|${d.deviceId}`, d]));
    this._camCount = all.filter((d) => d.kind === 'videoinput').length;
    this._refreshFlipBtn();
    if (!before) return [];
    return all.filter((d) => !before.has(`${d.kind}|${d.deviceId}`));
  }

  async _handleDeviceChange() {
    const added = await this._snapshotDevices();
    if (this._isAudioModalOpen) this._fillDeviceSelects();
    if (!this._call || this._call.state !== 'connected' || !this._webrtc) return;
    const stream = this._webrtc._localStream;
    const mic = stream && stream.getAudioTracks()[0];
    if (mic && mic.readyState === 'ended') {
      // The microphone in use is gone (headset pulled): back to the default one
      try {
        await this._switchDevice('audioinput', '', '', false);
        caToast(this.shadowRoot, caT('Mikrofon getrennt – jetzt das Standard-Mikrofon'), 'info');
      } catch (err) {
        caToast(this.shadowRoot, caT('Kein Mikrofon mehr verfügbar'), 'error');
      }
      return;
    }
    const fresh = added.find((d) => d.kind === 'audioinput' && d.label) || added.find((d) => d.kind === 'videoinput' && d.label && stream && stream.getVideoTracks().length);
    if (fresh) this._offerDevice(fresh);
  }

  _offerDevice(device) {
    const box = this.shadowRoot && this.shadowRoot.querySelector('.ca-mute-tags');
    if (!box) return;
    box.querySelectorAll('.ca-dev-offer').forEach((b) => b.remove());
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ca-dev-offer';
    const icon = device.kind === 'videoinput' ? 'mdi:webcam' : 'mdi:headset';
    btn.innerHTML = `<ha-icon icon="${icon}"></ha-icon> ${caT('{0} erkannt – wechseln', this._escape(device.label))}`;
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      btn.remove();
      await this._switchDevice(device.kind, device.deviceId, device.label);
    };
    box.appendChild(btn);
    setTimeout(() => btn.remove(), 10000);
  }

  /** Switch during a call; the choice becomes the default of this device. */
  async _switchDevice(kind, deviceId, label = '', remember = true) {
    if (kind === 'audiooutput') {
      if (remember) caSetDevicePref(kind, deviceId, label);
      this._applySink();
      return;
    }
    if (!this._webrtc) return;
    try {
      const ok = await this._webrtc.switchDevice(kind, deviceId);
      if (!ok) return;
    } catch (err) {
      console.warn('[ChatAssistant] Device switch failed:', err);
      caToast(this.shadowRoot, caT('{0} lässt sich nicht öffnen{1}', CA_DEV_NAMES[kind], err && err.name === 'NotReadableError' ? caT(' (von einer anderen App belegt?)') : ''), 'error');
      return;
    }
    if (remember) caSetDevicePref(kind, deviceId, label);
    const localVideo = this.shadowRoot.getElementById('localVideo');
    if (localVideo && this._webrtc._localStream) {
      localVideo.srcObject = this._webrtc._localStream;
      localVideo.play().catch(() => {});
    }
    if (kind === 'audioinput') {
      if (this._transcription && this._transcription._running) this._startTranscription();
      if (this._isMuted) this._startMuteWatch();
    }
    if (label) caToast(this.shadowRoot, `${CA_DEV_NAMES[kind]}: ${label}`, 'info');
  }

  /** Remote sound to the chosen speaker or headset (Chrome, Edge, Firefox). */
  _applySink() {
    const sink = caDevicePref('audiooutput');
    if (!this.shadowRoot) return;
    this.shadowRoot.querySelectorAll('video:not(#localVideo), audio').forEach((el) => {
      if (el.setSinkId && el.sinkId !== sink) el.setSinkId(sink).catch(() => {});
    });
  }

  _noteDeviceFallback() {
    // Permission is there now: real camera count for the flip button
    this._snapshotDevices();
    const missing = this._webrtc && this._webrtc.deviceFallback;
    if (missing && missing.length) {
      caToast(this.shadowRoot, caT('{0} nicht angeschlossen – Standardgerät wird benutzt', missing.join(' und ')), 'info', 8000);
    }
  }

  _moreBtnHtml() {
    const label = this._moreOpen ? caT('Weitere Knöpfe schließen') : caT('Weitere Knöpfe');
    return `<button class="circle-btn${this._moreOpen ? ' on' : ''}" id="btnMore" title="${label}" aria-label="${label}" aria-expanded="${!!this._moreOpen}" aria-controls="actionMore"><ha-icon icon="mdi:${this._moreOpen ? 'close' : 'dots-horizontal'}"></ha-icon></button>`;
  }

  _toggleMore(open = !this._moreOpen) {
    this._moreOpen = open;
    const root = this.shadowRoot;
    const row = root.getElementById('actionMore');
    const btn = root.getElementById('btnMore');
    if (row) row.hidden = !open;
    if (btn) btn.outerHTML = this._moreBtnHtml();
    const fresh = root.getElementById('btnMore');
    if (fresh) { fresh.onclick = () => this._toggleMore(); fresh.focus(); }
  }

  /**
   * Front/rear camera (v2.30.0). Shown only where there is a second camera:
   * phones and tablets, or a computer with two cameras.
   */
  _canFlipCamera() {
    if (typeof this._camCount === 'number' && this._camCount > 0) return this._camCount > 1;
    return /iPhone|iPad|Android/i.test(navigator.userAgent || '') || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent || ''));
  }

  _flipBtnHtml() {
    return `<button class="circle-btn" id="btnFlipCamera" title="${caT('Kamera wechseln (vorne/hinten)')}" aria-label="${caT('Kamera wechseln (vorne/hinten)')}"${this._canFlipCamera() && !this._isVideoDisabled ? '' : ' hidden'}><ha-icon icon="mdi:camera-flip-outline"></ha-icon></button>`;
  }

  _refreshFlipBtn() {
    const btn = this.shadowRoot && this.shadowRoot.getElementById('btnFlipCamera');
    if (btn) btn.hidden = !this._canFlipCamera() || this._isVideoDisabled;
  }

  async _flipCamera() {
    if (!this._webrtc || this._flipping) return;
    this._flipping = true;
    try {
      const facing = await this._webrtc.flipCamera();
      if (!facing) return;
      const localVideo = this.shadowRoot.getElementById('localVideo');
      if (localVideo && this._webrtc._localStream) {
        localVideo.srcObject = this._webrtc._localStream;
        localVideo.play().catch(() => {});
      }
      if (localVideo) localVideo.classList.toggle('rear', facing === 'environment');
      caToast(this.shadowRoot, facing === 'environment' ? caT('Rückkamera') : facing === 'user' ? caT('Frontkamera') : caT('Kamera gewechselt'), 'info', 1800);
    } catch (err) {
      console.warn('[ChatAssistant] Camera flip failed:', err);
      caToast(this.shadowRoot, caT('Kamera lässt sich nicht wechseln'), 'error');
    } finally {
      this._flipping = false;
    }
  }

  _devBtnHtml() {
    return `<button class="circle-btn" id="btnDevices" title="${caT('Mikrofon, Kamera, Lautsprecher wechseln')}" aria-label="${caT('Mikrofon, Kamera, Lautsprecher wechseln')}" aria-haspopup="true"><ha-icon icon="mdi:tune-variant"></ha-icon></button>`;
  }

  async _toggleDeviceMenu() {
    const root = this.shadowRoot;
    const open = root.querySelector('.ca-dev-menu');
    if (open) { open.remove(); return; }
    const stage = root.querySelector('.stage');
    if (!stage || !this._webrtc) return;
    const stream = this._webrtc._localStream;
    const kinds = ['audioinput'];
    if (stream && stream.getVideoTracks().length) kinds.push('videoinput');
    if ('setSinkId' in HTMLMediaElement.prototype) kinds.push('audiooutput');
    const menu = document.createElement('div');
    menu.className = 'ca-dev-menu';
    menu.setAttribute('role', 'menu');
    let html = '';
    for (const kind of kinds) {
      const list = await caListDevices(kind);
      let current = kind === 'audiooutput' ? caDevicePref(kind) : this._webrtc.currentDevice(kind);
      if (current && !list.some((d) => d.deviceId === current)) {
        // "default" alias: mark the real device behind it (same groupId)
        const all = await navigator.mediaDevices.enumerateDevices().catch(() => []);
        const alias = all.find((d) => d.kind === kind && d.deviceId === current);
        const real = alias && alias.groupId && list.find((d) => d.groupId === alias.groupId);
        if (real) current = real.deviceId;
      }
      const items = kind === 'audiooutput' ? [{ deviceId: '', label: caT('Standard des Systems'), kind }, ...list] : list;
      if (!items.length) continue;
      html += `<div class="ca-dev-head">${CA_DEV_NAMES[kind]}</div>`;
      html += items.map((d, i) => {
        const on = d.deviceId === current;
        return `<button type="button" role="menuitemradio" aria-checked="${on}" class="ca-dev-item${on ? ' on' : ''}" data-kind="${kind}" data-id="${this._escape(d.deviceId)}" data-label="${this._escape(d.label || '')}"><ha-icon icon="${on ? 'mdi:check' : 'mdi:blank'}"></ha-icon><span>${this._escape(d.deviceId ? caDeviceLabel(d, kind === 'audiooutput' ? i - 1 : i) : d.label)}</span></button>`;
      }).join('');
    }
    menu.innerHTML = html || `<div class="ca-dev-head">${caT('Keine Geräte gefunden')}</div>`;
    menu.querySelectorAll('.ca-dev-item').forEach((btn) => {
      btn.onclick = async (ev) => {
        ev.stopPropagation();
        menu.remove();
        await this._switchDevice(btn.dataset.kind, btn.dataset.id, btn.dataset.label);
      };
    });
    stage.appendChild(menu);
    // Sit above the highest visible button row (the "more" row can be open,
    // and wraps on narrow screens) instead of a fixed height (v2.61.2)
    const bars = [...stage.querySelectorAll('.action-bar, .action-more')].filter((b) => !b.hidden && b.offsetParent);
    if (bars.length) {
      const sr = stage.getBoundingClientRect();
      const top = Math.min(...bars.map((b) => b.getBoundingClientRect().top));
      menu.style.bottom = `${Math.max(8, Math.round(sr.bottom - top + 8))}px`;
      menu.style.maxHeight = `${Math.max(120, Math.round(top - sr.top - 16))}px`;
    }
    const first = menu.querySelector('.ca-dev-item.on') || menu.querySelector('.ca-dev-item');
    if (first) first.focus();
    // Fade the bottom edge while more entries are below
    const fade = () => menu.classList.toggle('more', menu.scrollTop + menu.clientHeight < menu.scrollHeight - 4);
    menu.addEventListener('scroll', fade, { passive: true });
    requestAnimationFrame(fade);
    // Tap elsewhere or Escape closes it
    const close = () => { menu.remove(); root.removeEventListener('click', close); };
    setTimeout(() => root.addEventListener('click', close), 0);
    menu.addEventListener('click', (ev) => ev.stopPropagation());
    menu.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { close(); const b = root.getElementById('btnDevices'); if (b) b.focus(); } });
  }

  // Device lists in "Mikrofon & Ton"
  async _fillDeviceSelects() {
    const root = this.shadowRoot;
    let anyLabel = false;
    for (const [kind, id] of [['audioinput', 'selMic'], ['videoinput', 'selCam'], ['audiooutput', 'selOut']]) {
      const sel = root.getElementById(id);
      if (!sel) continue;
      const list = await caListDevices(kind);
      if (list.some((d) => d.label)) anyLabel = true;
      const pref = sel.dataset.touched ? sel.value : (await caResolveDevice(kind)).id;
      const saved = caDevicePref(kind);
      const missing = saved && !list.some((d) => d.deviceId === pref) && list.some((d) => d.label);
      sel.innerHTML = `<option value="">${caT('Standard des Systems')}</option>`
        + list.map((d, i) => `<option value="${this._escape(d.deviceId)}"${d.deviceId === pref ? ' selected' : ''}>${this._escape(caDeviceLabel(d, i))}</option>`).join('')
        + (missing ? `<option value="${this._escape(saved)}" selected>${this._escape(safeGetStorage(`${CA_DEV_KEYS[kind]}_label`, '') || caT('Gespeichertes Gerät'))} ${caT('(nicht angeschlossen)')}</option>` : '');
    }
    const hint = root.getElementById('devLabelHint');
    if (hint) hint.hidden = anyLabel;
    const outRow = root.getElementById('devOutRow');
    if (outRow && !('setSinkId' in HTMLMediaElement.prototype)) outRow.hidden = true;
  }

  async _startDevicePreview() {
    this._stopDevicePreview();
    const gen = (this._devPreviewGen = (this._devPreviewGen || 0) + 1);
    const root = this.shadowRoot;
    const mic = root.getElementById('selMic');
    const cam = root.getElementById('selCam');
    const status = root.getElementById('devPreviewStatus');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: mic && mic.value ? { deviceId: { exact: mic.value } } : true,
        video: cam && cam.value ? { deviceId: { exact: cam.value } } : { facingMode: 'user' },
      }).catch(() => navigator.mediaDevices.getUserMedia({ audio: mic && mic.value ? { deviceId: { exact: mic.value } } : true }));
      // Saved, closed or restarted meanwhile: drop this stream
      if (gen !== this._devPreviewGen || !this._isAudioModalOpen) { stream.getTracks().forEach((t) => t.stop()); return; }
      const video = root.getElementById('devPreviewVideo');
      if (video) { video.srcObject = stream; video.hidden = !stream.getVideoTracks().length; video.play().catch(() => {}); }
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      ctx.createMediaStreamSource(stream).connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      const timer = setInterval(() => {
        analyser.getByteTimeDomainData(buf);
        let peak = 0;
        for (const v of buf) peak = Math.max(peak, Math.abs(v - 128) / 128);
        const bar = root.getElementById('devLevel');
        if (bar) bar.style.width = `${Math.min(100, Math.round(peak * 160))}%`;
      }, 80);
      this._devPreview = { stream, ctx, timer };
      if (status) status.textContent = caT('Sprich etwas – der Balken zeigt den Pegel.');
      const btn = root.getElementById('btnDevPreview');
      if (btn) btn.innerHTML = `<ha-icon icon="mdi:stop"></ha-icon> ${caT('Vorschau beenden')}`;
      this._fillDeviceSelects(); // names show up after the first permission
    } catch (err) {
      if (status) status.textContent = window.isSecureContext === false
        ? caT('Ohne HTTPS gibt der Browser Mikrofon und Kamera nicht frei.')
        : caT('Gerät lässt sich nicht öffnen: {0}', (err && err.message) || err);
    }
  }

  _stopDevicePreview() {
    this._devPreviewGen = (this._devPreviewGen || 0) + 1;
    const p = this._devPreview;
    if (!p) return;
    this._devPreview = null;
    clearInterval(p.timer);
    p.stream.getTracks().forEach((t) => t.stop());
    p.ctx.close().catch(() => {});
    const root = this.shadowRoot;
    const btn = root && root.getElementById('btnDevPreview');
    if (btn) btn.innerHTML = `<ha-icon icon="mdi:play"></ha-icon> ${caT('Vorschau')}`;
    const bar = root && root.getElementById('devLevel');
    if (bar) bar.style.width = '0%';
  }

  // Ringtones in "Mikrofon & Ton" (v2.34.0)
  async _loadRingtones(force = false) {
    if (this._ringtones && !force) return this._ringtones;
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: 'chatassistant/ringtones/list' });
      this._ringtones = res.tones || [];
    } catch (err) {
      this._ringtones = this._ringtones || [];
    }
    return this._ringtones;
  }

  _ringOptionsHtml(selected) {
    const own = this._ringtones || [];
    const opt = (value, label) => `<option value="${caEscape(value)}"${value === selected ? ' selected' : ''}>${caEscape(label)}</option>`;
    let html = `<optgroup label="Eingebaut">${Object.entries(CA_RING_PATTERNS).map(([id, def]) => opt(id, def.name)).join('')}</optgroup>`;
    if (own.length) html += `<optgroup label="${caT('Eigene')}">${own.map((t) => opt(`custom:${t.id}`, t.name)).join('')}</optgroup>`;
    if (selected.startsWith('custom:') && !own.some((t) => `custom:${t.id}` === selected)) {
      html = opt(selected, caT('Gelöschter Ton (klingelt klassisch)')) + html;
    }
    return html;
  }

  _fillRingtones() {
    const root = this.shadowRoot;
    for (const [id, kind] of [['selRingCall', 'call'], ['selRingPhone', 'phone']]) {
      const sel = root.getElementById(id);
      if (sel) sel.innerHTML = this._ringOptionsHtml(caRingtonePref(kind));
    }
    const list = root.getElementById('ringList');
    if (!list) return;
    const own = this._ringtones || [];
    list.innerHTML = own.length
      ? own.map((t) => `<div class="ca-ring-item"><span title="${caEscape(t.name)}">${caEscape(t.name)}</span>`
          + `<button type="button" class="ca-ring-play" data-ring-try="custom:${caEscape(t.id)}" title="${caT('Probehören')}" aria-label="${caT('{0} probehören', caEscape(t.name))}"><ha-icon icon="mdi:play"></ha-icon></button>`
          + (t.can_delete ? `<button type="button" class="ca-ring-play ca-ring-del" data-ring-del="${caEscape(t.id)}" title="${caT('Löschen')}" aria-label="${caT('{0} löschen', caEscape(t.name))}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>` : '<span></span>')
          + '</div>').join('')
      : `<div class="ca-ring-empty">${caT('Noch keine eigenen Töne.')}</div>`;
  }

  _stopRingPreview() {
    if (this._ringPreviewTimer) clearTimeout(this._ringPreviewTimer);
    this._ringPreviewTimer = null;
    // A real ring that started meanwhile keeps ringing
    if (this._ringPreview && this._audioSynth._ringToken === this._ringPreviewToken) this._audioSynth.stop();
    this._ringPreview = null;
    const root = this.shadowRoot;
    if (root) root.querySelectorAll('.ca-ring-play.playing').forEach((b) => {
      b.classList.remove('playing');
      b.innerHTML = '<ha-icon icon="mdi:play"></ha-icon>';
    });
  }

  _previewRing(tone, btn) {
    const same = this._ringPreview === tone;
    this._stopRingPreview();
    if (same || this._call || this._phoneRinging) return;
    this._ringPreview = tone;
    this._audioSynth.playRingChime(tone);
    this._ringPreviewToken = this._audioSynth._ringToken;
    if (btn) {
      btn.classList.add('playing');
      btn.innerHTML = '<ha-icon icon="mdi:stop"></ha-icon>';
    }
    this._ringPreviewTimer = setTimeout(() => this._stopRingPreview(), 6000);
  }

  _bindRingtones() {
    const root = this.shadowRoot;
    this._fillRingtones();
    this._loadRingtones().then(() => this._fillRingtones());
    for (const [id, kind] of [['selRingCall', 'call'], ['selRingPhone', 'phone']]) {
      const sel = root.getElementById(id);
      if (sel) sel.onchange = () => {
        safeSetStorage(CA_RING_KEYS[kind], sel.value === 'classic' ? '' : sel.value);
        this._previewRing(sel.value, sel.parentElement.querySelector('.ca-ring-play'));
      };
    }
    const box = root.querySelector('.ca-ring-box');
    if (!box) return;
    box.onclick = async (ev) => {
      const btn = ev.target.closest('button');
      if (!btn) return;
      if (btn.dataset.ringPlay) {
        ev.preventDefault();
        const sel = root.getElementById(btn.dataset.ringPlay);
        if (sel) this._previewRing(sel.value, btn);
      } else if (btn.dataset.ringTry) {
        this._previewRing(btn.dataset.ringTry, btn);
      } else if (btn.dataset.ringDel) {
        const tone = (this._ringtones || []).find((t) => t.id === btn.dataset.ringDel);
        const ok = await caDialog(root, {
          title: caT('Klingelton löschen?'),
          message: caT('„{0}“ verschwindet auf allen Geräten. Wo er gewählt ist, klingelt es danach klassisch.', tone ? tone.name : 'Ton'),
          confirmText: caT('Löschen'),
          danger: true,
        });
        if (!ok) return;
        this._stopRingPreview();
        try {
          await this._hass.connection.sendMessagePromise({ type: 'chatassistant/ringtones/delete', tone_id: btn.dataset.ringDel });
        } catch (err) {
          const st = root.getElementById('ringStatus');
          if (st) st.textContent = caT('Löschen fehlgeschlagen: {0}', err.message || err.code || err);
        }
        await this._loadRingtones(true);
        this._fillRingtones();
      } else if (btn.id === 'btnRingUpload') {
        const input = root.getElementById('ringFile');
        if (input) input.click();
      }
    };
    const input = root.getElementById('ringFile');
    if (input) input.onchange = () => {
      const file = input.files && input.files[0];
      input.value = '';
      if (file) this._uploadRingtone(file);
    };
  }

  async _uploadRingtone(file) {
    const root = this.shadowRoot;
    const status = root.getElementById('ringStatus');
    const say = (text) => { if (status) status.textContent = text; };
    if (file.size > 3 * 1024 * 1024) {
      say(caT('Die Datei ist größer als 3 MB. Kürze den Ton oder wähle eine kleinere Datei.'));
      return;
    }
    say(caT('„{0}“ wird hochgeladen …', file.name));
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('name', file.name);
    try {
      const resp = await this._hass.fetchWithAuth('/api/chatassistant/ringtones', { method: 'POST', body: form });
      const body = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const why = { 413: caT('Die Datei ist zu groß (höchstens 3 MB).'), 415: caT('Dieses Format kennt der Browser nicht. Nimm MP3, M4A, WAV, OGG oder FLAC.'), 409: body.message === 'full' ? caT('Es sind schon 40 eigene Töne gespeichert. Lösche erst einen.') : caT('Die Datei passt nicht.') }[resp.status];
        say(why || caT('Hochladen fehlgeschlagen ({0}).', resp.status));
        return;
      }
      // Check the browser can play it before choosing it
      try {
        const ctx = this._audioSynth._getAudioContext();
        const bytes = await file.arrayBuffer();
        await new Promise((resolve, reject) => {
          const p = ctx.decodeAudioData(bytes, resolve, reject);
          if (p && p.then) p.then(resolve, reject);
        });
      } catch (err) {
        say(caT('„{0}“ ist gespeichert, aber dieser Browser kann es nicht abspielen. Hier klingelt es dann klassisch.', body.name));
        await this._loadRingtones(true);
        this._fillRingtones();
        return;
      }
      await this._loadRingtones(true);
      say(caT('„{0}“ ist gespeichert. Wähle ihn oben für Anrufe oder Festnetz.', body.name));
      this._fillRingtones();
    } catch (err) {
      say(caT('Hochladen fehlgeschlagen: {0}', err.message || err));
    }
  }

  _playTestTone() {
    const sel = this.shadowRoot.getElementById('selOut');
    const sink = sel ? sel.value : '';
    // Short two-tone chime as a WAV, so it can go to the chosen output
    const rate = 22050;
    const len = Math.round(rate * 0.6);
    const data = new Int16Array(len);
    for (let i = 0; i < len; i++) {
      const t = i / rate;
      const f = t < 0.3 ? 660 : 880;
      data[i] = Math.round(Math.sin(2 * Math.PI * f * t) * 9000 * Math.min(1, (0.6 - t) * 10));
    }
    const header = new DataView(new ArrayBuffer(44));
    const w = (o, str) => { for (let i = 0; i < str.length; i++) header.setUint8(o + i, str.charCodeAt(i)); };
    w(0, 'RIFF'); header.setUint32(4, 36 + len * 2, true); w(8, 'WAVEfmt ');
    header.setUint32(16, 16, true); header.setUint16(20, 1, true); header.setUint16(22, 1, true);
    header.setUint32(24, rate, true); header.setUint32(28, rate * 2, true); header.setUint16(32, 2, true);
    header.setUint16(34, 16, true); w(36, 'data'); header.setUint32(40, len * 2, true);
    const blob = new Blob([header, data], { type: 'audio/wav' });
    this._loopback.play(blob, () => {}, sink);
  }

  _showMutedSpeakingHint() {
    const box = this.shadowRoot && this.shadowRoot.querySelector('.ca-mute-tags');
    if (!box || box.querySelector('.ca-speak-hint')) return;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ca-speak-hint';
    btn.innerHTML = `<ha-icon icon="mdi:microphone-off"></ha-icon> ${caT('Du sprichst, bist aber stumm – tippen zum Einschalten')}`;
    btn.onclick = (ev) => {
      ev.stopPropagation();
      btn.remove();
      if (this._isMuted) this._toggleMute();
    };
    box.appendChild(btn);
    setTimeout(() => btn.remove(), 6000);
  }

  _toggleVideo() {
    this._isVideoDisabled = !this._isVideoDisabled;
    if (this._webrtc) this._webrtc.toggleCamera(this._isVideoDisabled);
    if (this._faceFx) this._faceFx.setPaused(this._isVideoDisabled);
    if (this._isVideoDisabled) this._isFaceFxOpen = false;
    this._renderVideoUi();
    this._renderFaceFxUi();
  }

  _renderVideoUi() {
    if (this._broadcastSync('_renderVideoUi')) return;
    this._swapCallButton('btnCamera', this._cameraBtnHtml());
    this._refreshFlipBtn();
  }

  _faceFxBtnHtml() {
    const active = this._faceEffect && this._faceEffect !== 'none';
    const label = active ? caT('Gesichtseffekt wechseln oder ausschalten') : caT('Gesichtseffekte (Masken, Geweih, Hüte, Brillen)');
    return `<button class="circle-btn${active ? ' on' : ''}" id="btnFaceFx" title="${label}" aria-label="${label}" aria-pressed="${Boolean(active)}"><ha-icon icon="mdi:emoticon-excited-outline"></ha-icon></button>`;
  }

  _faceFxTrayHtml() {
    return `
      <div class="ca-facefx-tray" id="faceFxTray"${this._isFaceFxOpen ? '' : ' hidden'} role="toolbar" aria-label="${caT('Gesichtseffekte')}">
        ${CA_FACE_EFFECTS.map((fx) => {
          const on = (this._faceEffect || 'none') === fx.id;
          const busy = this._faceFxLoading && on;
          return `<button type="button" class="ca-facefx-pill${on ? ' on' : ''}" data-fx="${fx.id}" title="${this._escape(fx.label)}" aria-pressed="${on}"><span>${busy ? '⏳' : fx.icon}</span><small>${this._escape(fx.label)}</small></button>`;
        }).join('')}
        <button type="button" class="ca-facefx-close" id="btnCloseFaceFx" title="${caT('Schließen')}" aria-label="${caT('Effektleiste schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
      </div>`;
  }

  _toggleFaceFxTray(open = !this._isFaceFxOpen) {
    if (open && this._isVideoDisabled) {
      caToast(this.shadowRoot, caT('Bitte erst die Kamera einschalten.'), 'info', 2500);
      return;
    }
    this._isFaceFxOpen = open;
    if (open) {
      this._moreOpen = false;
    }
    this._renderFaceFxUi();
  }

  async _selectFaceFx(effectId) {
    if (!this._webrtc || !this._faceFx) return;
    const rawTrack = this._webrtc._rawVideoTrack || (this._webrtc._localStream && this._webrtc._localStream.getVideoTracks()[0]);
    if (!rawTrack) {
      caToast(this.shadowRoot, caT('Keine Kamera aktiv.'), 'error');
      return;
    }
    const next = (effectId === this._faceEffect && effectId !== 'none') ? 'none' : effectId;
    this._faceEffect = next;
    this._renderFaceFxUi();
    try {
      const filteredTrack = next === 'none' ? null : await this._faceFx.start(rawTrack, next);
      await this._webrtc.setVideoFilterTrack(filteredTrack);
      this._bindMediaElements();
      if (this._rt) this._rt.syncDock();
    } catch (err) {
      console.warn('[ChatAssistant] FaceFX failed:', err);
      this._faceFx.stop();
      this._faceEffect = 'none';
      await this._webrtc.setVideoFilterTrack(null).catch(() => {});
      caToast(this.shadowRoot, caT('Gesichtseffekt konnte im Browser nicht gestartet werden.'), 'error');
    }
    this._renderFaceFxUi();
  }

  _renderFaceFxUi() {
    if (this._broadcastSync('_renderFaceFxUi')) return;
    const root = this.shadowRoot;
    if (!root) return;
    const more = root.getElementById('actionMore');
    if (more) more.hidden = !this._moreOpen;
    const btnMore = root.getElementById('btnMore');
    if (btnMore) {
      btnMore.outerHTML = this._moreBtnHtml();
      const freshMore = root.getElementById('btnMore');
      if (freshMore) freshMore.onclick = () => this._toggleMore();
    }
    this._swapCallButton('btnFaceFx', this._faceFxBtnHtml());
    const oldTray = root.getElementById('faceFxTray');
    if (oldTray) {
      oldTray.outerHTML = this._faceFxTrayHtml();
      this._bindFaceFxTray();
    }
  }

  _bindFaceFxTray() {
    const tray = this.shadowRoot && this.shadowRoot.getElementById('faceFxTray');
    if (!tray) return;
    tray.querySelectorAll('[data-fx]').forEach((btn) => {
      btn.onclick = () => this._selectFaceFx(btn.dataset.fx);
    });
    const closeBtn = tray.querySelector('#btnCloseFaceFx');
    if (closeBtn) closeBtn.onclick = () => this._toggleFaceFxTray(false);
  }

  _chatDrawerHtml({ title = caT('Chat & Medien'), placeholder = caT('Nachricht …'), allowCamera = false, standalone = false, secure = false } = {}) {
    const open = standalone || this._isChatOpen;
    return `
      <div class="chat-drawer ${open ? 'open' : ''}" id="chatDrawer">
        ${standalone ? `
        <div class="chat-top compact">
          <button id="btnCloseChat" class="chat-back" title="${caT('Zurück')}" aria-label="${caT('Chat schließen')}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
          <div class="chat-top-title">
            <div class="chat-top-name">${this._escape(title)}</div>
            <div class="chat-top-sub"><ha-icon class="ca-i" icon="mdi:lock-check"></ha-icon> ${caT('Ende-zu-Ende-verschlüsselt')}</div>
          </div>
        </div>` : `
        <div class="chat-top">
          <span><ha-icon class="ca-i" icon="${secure ? 'mdi:lock-check' : 'mdi:chat-outline'}"></ha-icon> ${this._escape(title)}</span>
          <button id="btnCloseChat" style="background: none; color: white; padding: 4px;" title="${caT('Chat schließen')}" aria-label="${caT('Chat schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
        </div>`}
        <div class="chat-list" id="chatList" role="log" aria-live="polite" aria-label="${caT('Chatverlauf')}"></div>
        <div class="chat-activity" id="chatActivity" aria-live="polite">${this._chatActivityText()}</div>
        <div class="chat-emoji-panel" id="chatEmojiPanel" hidden role="listbox" aria-label="${caT('Emoji einfügen')}">
          ${CA_EMOJI_PICKER.map((e) => `<button type="button" data-emoji-insert="${e}" aria-label="${e}">${e}</button>`).join('')}
        </div>
        <div class="chat-reply-bar" id="chatReplyBar"${this._chatReply ? '' : ' hidden'}>${this._replyBarInner()}</div>
        <div class="chat-plus-menu" id="chatPlusMenu" hidden role="menu" aria-label="${caT('Anhängen')}">
          <button type="button" role="menuitem" id="btnSnap"><ha-icon icon="mdi:image-multiple-outline"></ha-icon><span>${caT('Foto, Video oder Audio')}</span></button>
          <button type="button" role="menuitem" id="btnDictateMenu"><ha-icon icon="mdi:microphone-outline"></ha-icon><span>${caT('Diktieren (Sprache zu Text)')}</span></button>
          ${allowCamera ? `<button type="button" role="menuitem" id="btnLiveCamMenu"><ha-icon icon="mdi:camera-flip-outline"></ha-icon><span>${caT('Kamera-Foto (Live)')}</span></button>` : ''}
        </div>
        <div class="chat-bottom wa" id="chatBottom">
          <input type="file" id="fileInput" accept="image/*,video/*,audio/*" style="display: none;" />
          <button type="button" id="btnChatPlus" class="chat-round ghost" title="${caT('Anhängen')}" aria-label="${caT('Anhängen')}" aria-haspopup="menu" aria-expanded="false"><ha-icon icon="mdi:plus"></ha-icon></button>
          <div class="chat-field">
            <input type="text" id="chatInput" placeholder="${this._escape(placeholder)}" aria-label="${this._escape(placeholder)}" enterkeyhint="send" autocomplete="off" />
            ${this._dictateBtnHtml()}
            <button type="button" id="btnEmoji" class="chat-field-btn" title="${caT('Emoji einfügen')}" aria-label="${caT('Emoji einfügen')}" aria-expanded="false"><ha-icon icon="mdi:sticker-emoji"></ha-icon></button>
          </div>
          ${allowCamera ? `<button type="button" id="btnPhoto" class="chat-round ghost" title="${caT('Foto vom eigenen Bild senden')}" aria-label="${caT('Foto vom eigenen Bild senden')}"><ha-icon icon="mdi:camera-outline"></ha-icon></button>` : `<button type="button" id="btnLiveCam" class="chat-round ghost" title="${caT('Live-Kamerabild aufnehmen und senden')}" aria-label="${caT('Live-Kamerabild aufnehmen und senden')}"><ha-icon icon="mdi:camera-outline"></ha-icon></button>`}
          ${this._callVoiceBtnHtml()}
          <button type="button" id="btnSend" class="chat-round main" title="${caT('Senden')}" aria-label="${caT('Senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
        </div>
      </div>`;
  }

  _bindChatControls() {
    const root = this.shadowRoot;
    if (!root) return;
    this._loadMessageTargets();
    const closeBtn = root.getElementById('btnCloseChat');
    if (closeBtn) {
      closeBtn.onclick = () => this._directChat ? this._closeDirectChat() : this._toggleChat();
    }
    const input = root.getElementById('chatInput');
    const sendBtn = root.getElementById('btnSend');
    const snapBtn = root.getElementById('btnSnap');
    const fileInput = root.getElementById('fileInput');
    if (sendBtn && input) {
      sendBtn.onclick = () => {
        const text = input.value.trim();
        if (text) {
          this._stopDictation();
          if (this._chatEdit) this._sendChatEdit(text);
          else this._sendChatMessage(text);
          input.value = '';
          this._chatDictated = false;
          this._syncChatSendState();
        }
      };
      input.onkeydown = (e) => {
        if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) sendBtn.click();
      };
      // Live status "schreibt …" for the partner (v2.50.0)
      input.oninput = () => {
        this._syncChatSendState();
        if (!input.value.trim()) {
          this._chatDictated = false;
          this._sendChatActivity('idle');
        } else {
          this._sendChatActivity('typing');
        }
      };
      input.onblur = () => { if (!this._dictation && !this._callRec) this._sendChatActivity('idle'); };
    }
    const emojiBtn = root.getElementById('btnEmoji');
    const emojiPanel = root.getElementById('chatEmojiPanel');
    if (emojiBtn && emojiPanel) {
      emojiBtn.onclick = () => {
        const plus = root.getElementById('chatPlusMenu');
        if (plus) plus.hidden = true;
        emojiPanel.hidden = !emojiPanel.hidden;
        emojiBtn.setAttribute('aria-expanded', String(!emojiPanel.hidden));
      };
      emojiPanel.onclick = (ev) => {
        const btn = ev.target.closest && ev.target.closest('[data-emoji-insert]');
        if (!btn || !input) return;
        const start = input.selectionStart ?? input.value.length;
        const end = input.selectionEnd ?? input.value.length;
        input.value = input.value.slice(0, start) + btn.dataset.emojiInsert + input.value.slice(end);
        const pos = start + btn.dataset.emojiInsert.length;
        input.focus({ preventScroll: true });
        try { input.setSelectionRange(pos, pos); } catch (_e) { /* some input types */ }
        this._syncChatSendState();
        this._sendChatActivity('typing');
      };
    }
    const dictateBtn = root.getElementById('btnDictate');
    if (dictateBtn) dictateBtn.onclick = () => this._toggleDictation();
    const replyCancel = root.querySelector('#chatReplyBar [data-reply-cancel]');
    if (replyCancel) replyCancel.onclick = () => this._clearChatReply();
    // WhatsApp-style "+" menu (v2.50.3)
    const plusBtn = root.getElementById('btnChatPlus');
    const plusMenu = root.getElementById('chatPlusMenu');
    const closePlus = () => {
      if (!plusMenu || plusMenu.hidden) return;
      plusMenu.hidden = true;
      if (plusBtn) plusBtn.setAttribute('aria-expanded', 'false');
    };
    if (plusBtn && plusMenu) {
      plusBtn.onclick = () => {
        plusMenu.hidden = !plusMenu.hidden;
        plusBtn.setAttribute('aria-expanded', String(!plusMenu.hidden));
        if (emojiPanel && !plusMenu.hidden) emojiPanel.hidden = true;
      };
      plusMenu.addEventListener('click', closePlus);
    }
    const dictateMenu = root.getElementById('btnDictateMenu');
    if (dictateMenu) dictateMenu.onclick = () => this._toggleDictation();
    const liveCamMenu = root.getElementById('btnLiveCamMenu');
    if (liveCamMenu) {
      liveCamMenu.onclick = async () => {
        const photo = await caCaptureCameraPhoto(this._uiRoot() || root);
        if (photo) this._sendChatMessage(null, photo, { via: 'camera' });
      };
    }
    this._syncChatSendState();
    const liveCamBtn = root.getElementById('btnLiveCam');
    if (liveCamBtn) {
      liveCamBtn.onclick = async () => {
        const photo = await caCaptureCameraPhoto(this._uiRoot() || root);
        if (photo) this._sendChatMessage(null, photo, { via: 'camera' });
      };
    }
    const photoBtn = root.getElementById('btnPhoto');
    if (photoBtn) {
      photoBtn.onclick = () => {
        const snapshot = this._chat.captureSnapshot(root.getElementById('localVideo'));
        if (snapshot) this._sendChatMessage(null, snapshot, { via: 'camera' });
      };
    }
    const voiceBtn = root.getElementById('btnVoice');
    if (voiceBtn) voiceBtn.onclick = () => this._toggleCallVoice();
    if (snapBtn && fileInput) {
      snapBtn.onclick = () => fileInput.click();
      fileInput.onchange = async (e) => {
        const file = e.target.files[0];
        e.target.value = '';
        if (!file) return;
        if (/^(video|audio)\//.test(file.type)) {
          this._sendChatMedia(file);
          return;
        }
        try {
          this._sendChatMessage(null, await caImageToJpeg(file));
        } catch (err) {
          caToast(this.shadowRoot, caT('Diese Datei kann nicht gesendet werden. Bilder als JPG oder PNG, Videos als MP4 oder WebM.'), 'error');
        }
      };
    }
  }

  // Chat button with a badge for messages that arrived while the chat was
  // closed – otherwise they go unnoticed during a call (v2.11.41)
  _chatBtnHtml() {
    const n = this._chat ? this._chat.unreadTotal() : (this._chatUnread || 0);
    const label = n ? (n > 1 ? caT('Chat & Bilder – {0} neue Nachrichten', n) : caT('Chat & Bilder – 1 neue Nachricht')) : caT('Chat & Bilder');
    return `<button class="circle-btn chat-btn" id="btnChatToggle" title="${label}" aria-label="${label}"><ha-icon icon="mdi:chat-outline"></ha-icon>${n ? `<span class="chat-badge" aria-hidden="true">${n > 9 ? '9+' : n}</span>` : ''}</button>`;
  }

  _chatTarget() {
    if (this._isConference) return { id: 'all', name: caT('Hauskonferenz'), room: false, direct: false };
    if (this._call) {
      return {
        id: this._call.peerId,
        name: this._call.peerName || caT('Partner'),
        room: Boolean(this._call.is_room),
        direct: false,
      };
    }
    return this._directChat || null;
  }

  _openDirectChat(targetId, targetName, room = false) {
    if (!targetId || this._call || this._isConference) return;
    if (this._layout === 'tile') {
      this._isTileExpanded = true;
      this._tileCollapsedInCall = false;
    }
    this._directChat = { id: String(targetId), name: targetName || caT('Chat'), room: Boolean(room), direct: true };
    this._chat.activate(this._directChat.id);
    this._isChatOpen = true;
    this._chatUnread = this._chat.unreadTotal();
    this._updateView();
    this._rt && this._rt.syncDock(true);
    setTimeout(() => {
      const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
      if (input) input.focus({ preventScroll: true });
    }, 0);
  }

  _closeDirectChat() {
    this._chatReply = null;
    this._chatEdit = null;
    this._stopCallVoice(true);
    this._stopDictation();
    this._sendChatActivity('idle');
    this._directChat = null;
    this._isChatOpen = false;
    this._updateView();
    this._rt && this._rt.syncDock(true);
  }

  _chatThreadUnread(threadId) {
    return this._chat ? this._chat.unread(threadId) : 0;
  }

  _noteIncomingChat(threadId, senderName, text) {
    const visible = this._isChatOpen
      && (this._directChat || this._call || this._isConference)
      && this._chatTarget()
      && this._chatTarget().id === String(threadId);
    if (visible) return;
    if (this._chat && this._chat._activeThread === String(threadId)) {
      this._chat.markUnread(threadId);
    }
    this._chatUnread = this._chat ? this._chat.unreadTotal() : (this._chatUnread || 0) + 1;
    this._renderChatUi();
    if (!this._call && !this._isConference && !this._directChat) this._updateView();
    const currentTarget = this._chatTarget();
    if (!currentTarget || currentTarget.id !== String(threadId)) {
      const preview = String(text || caT('Neue Mediennachricht')).trim().slice(0, 80);
      caToast(this.shadowRoot, `${senderName || caT('Partner')}: ${preview}`, 'info', 5000);
    }
  }

  _toggleChat() {
    this._isChatOpen = !this._isChatOpen;
    const target = this._chatTarget();
    if (this._isChatOpen && target) {
      this._chat.activate(target.id);
      this._chatUnread = this._chat.unreadTotal();
    }
    this._renderChatUi();
  }

  _renderChatUi() {
    if (this._broadcastSync('_renderChatUi')) return;
    this._swapCallButton('btnChatToggle', this._chatBtnHtml());
    const drawer = this.shadowRoot && this.shadowRoot.getElementById('chatDrawer');
    if (drawer) drawer.classList.toggle('open', this._isChatOpen);
  }

  _sendChatMessage(text, imageBase64 = null, extra = {}) {
    const target = this._chatTarget();
    if (!target || (!text && !imageBase64)) return;
    this._chat.activate(target.id);
    // Id for reactions and whether it was typed or dictated (v2.50.0)
    const meta = { mid: caChatMid(), via: extra.fwd ? undefined : (extra.via || (text ? (this._chatDictated ? 'voice' : 'typed') : undefined)) };
    if (extra.fwd) meta.fwd = true;
    else if (this._chatReply) meta.reply = this._chatReply;
    this._clearChatReply();
    const secure = Boolean(target.direct || !this._isConference);
    const message = this._chat.addMessage('Ich', text, imageBase64, true, 'intercom', null, target.id, { ...meta, secure });
    this._updateChatList();
    this._chatActivitySent = null;
    const sending = this._deliverChatPayload({ text, image: imageBase64, media: null, ...meta }, target);
    // Show a rejected message instead of pretending it arrived
    Promise.resolve(sending).catch((err) => {
      console.warn('[ChatAssistant] Chat message not delivered:', err);
      if (message) message.failed = true;
      this._updateChatList();
    });
  }

  // ---- videos and voice messages in the call chat (v2.12.0) --------------
  // Room calls send the file through the relay (small), everything else
  // uploads it to Home Assistant and only sends the id.
  _callMediaLimit() {
    const target = this._chatTarget();
    if (target && target.room) return CA_CALL_MEDIA_MAX.room;
    if (!target || this._isConference) return CA_CALL_MEDIA_MAX.local;
    const station = (this._stations || []).find((item) => item.station_id === target.id);
    return station && station.is_remote ? CA_CALL_MEDIA_MAX.remote : CA_CALL_MEDIA_MAX.local;
  }

  async _sendChatMedia(blob, { voice = false, duration = null, fwd = false } = {}) {
    const target = this._chatTarget();
    if (!target || !blob) return;
    this._chat.activate(target.id);
    const mime = String(blob.type || '').split(';')[0].toLowerCase();
    if (!CA_CALL_MEDIA_TYPES.includes(mime)) {
      caToast(this.shadowRoot, caT('Dieses Format kann nicht gesendet werden. Videos als MP4 oder WebM, Audio als MP3, M4A, OGG oder WAV.'), 'error');
      return;
    }
    const limit = this._callMediaLimit();
    if (blob.size > limit) {
      caToast(this.shadowRoot, caT('Die Datei ist zu groß ({0}). In diesem Gespräch gehen höchstens {1}.', caMsgSize(blob.size), caMsgSize(limit)), 'error');
      return;
    }
    const kind = voice ? 'voice' : (mime.startsWith('video/') ? 'video' : 'audio');
    const name = blob.name || (voice ? 'sprachnachricht' : kind);
    const meta = { mid: caChatMid(), ...(voice && !fwd ? { via: 'voice' } : {}) };
    if (fwd) meta.fwd = true;
    else if (this._chatReply) meta.reply = this._chatReply;
    this._clearChatReply();
    const message = this._chat.addMessage('Ich', null, null, true, 'intercom', {
      kind, mime, name, size: blob.size, duration, src: URL.createObjectURL(blob),
    }, target.id, { ...meta, secure: Boolean(target.direct || !this._isConference) });
    this._updateChatList();
    try {
      let deliveredMedia = { kind, mime, name, size: blob.size, duration };
      let upload = blob;
      let encryptionSession = null;
      if (target.direct || !this._isConference) {
        encryptionSession = await this._prepareDirectChat(target);
        const encrypted = await this._chatCrypto.encryptBlob(encryptionSession, blob);
        upload = encrypted.blob;
        deliveredMedia = { ...deliveredMedia, encrypted: true, iv: encrypted.iv };
      }
      if (target.room) {
        const data = await caBlobToBase64(upload);
        return this._deliverChatPayload({
          text: null,
          image: null,
          media: { ...deliveredMedia, data },
          ...meta,
        }, target, encryptionSession);
      }
      if (!this._signaling) throw new Error('offline');
      const up = await this._signaling.uploadCallMedia(
        upload,
        voice,
        target.direct ? target.id : null,
        encryptionSession ? mime : null
      );
      const ref = { id: up.id, kind, name, ...(duration ? { duration } : {}) };
      const payloadMedia = encryptionSession
        ? { ...deliveredMedia, id: up.id }
        : null;
      await this._deliverChatPayload(
        { text: null, image: null, media: payloadMedia, ...meta },
        target,
        encryptionSession,
        ref
      );
    } catch (err) {
      console.warn('[ChatAssistant] Media message not delivered:', err);
      message.failed = true;
      this._updateChatList();
    }
  }

  async _prepareDirectChat(target) {
    if (!this._chatCrypto) throw new Error(caT('Ende-zu-Ende-Verschlüsselung ist noch nicht bereit.'));
    let keys;
    if (target.room) {
      if (!this._roomClient || !this._roomClient._partnerPublicKey) {
        throw new Error(caT('Der sichere Schlüssel des Raum-Partners ist noch nicht verfügbar.'));
      }
      keys = { room_partner: this._roomClient._partnerPublicKey };
    } else {
      if (!this._signaling) throw new Error(caT('Chat-Verbindung ist nicht bereit.'));
      const response = await this._signaling.getChatKeys(target.id);
      keys = response && response.keys;
    }
    return this._chatCrypto.prepare(keys);
  }

  async _deliverChatPayload(payload, target, prepared = null, mediaReference = null) {
    if (target.direct || !this._isConference) {
      const session = prepared || await this._prepareDirectChat(target);
      const sealedPayload = payload.media && payload.media.data
        ? { ...payload, media: { ...payload.media, data: undefined } }
        : payload;
      const encrypted = await this._chatCrypto.seal(session, sealedPayload);
      if (target.room) {
        this._roomClient.sendSignal('CHAT', {
          encrypted,
          media: mediaReference || payload.media,
          timestamp: Date.now(),
          in_call: !target.direct,
        });
        return;
      }
      return this._signaling.sendChatMessage(
        target.id,
        null,
        null,
        mediaReference,
        Boolean(target.direct),
        encrypted
      );
    }
    if (this._isConference && this._signaling) {
      const extra = caCleanChatExtra(payload);
      return this._signaling.sendChatMessage('all', payload.text, payload.image, mediaReference, false, null, Object.keys(extra).length ? extra : null);
    }
    if (this._call && this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('CHAT', {
        text: payload.text,
        image: payload.image,
        media: mediaReference,
        timestamp: Date.now(),
        in_call: true,
      });
      return;
    }
    if (!this._signaling) throw new Error(caT('Chat-Verbindung ist nicht bereit.'));
    return this._signaling.sendChatMessage(target.id, payload.text, payload.image, mediaReference);
  }

  async _receiveChatMessage(event) {
    const direct = Boolean(event.direct);
    const threadId = direct
      ? String(event.sender_id || 'room_partner')
      : (this._isConference ? 'all' : (this._call ? this._call.peerId : String(event.sender_id || 'room_partner')));
    const station = (this._stations || []).find((item) => item.station_id === event.sender_id);
    const senderName = event.sender_name
      || (station && station.name)
      || (this._call && this._call.peerId === event.sender_id ? this._call.peerName : null)
      || (event.sender_id === 'room_partner' ? (this._roomName || caT('Kumpel (Raum)')) : caT('Partner'));
    let text = event.text;
    let image = event.image;
    let media = event.media ? { ...event.media } : null;
    let contentKey = null;
    let sealed = null;
    try {
      if (event.encrypted) {
        if (!this._chatCrypto) throw new Error(caT('Verschlüsselungsmodul fehlt.'));
        const opened = await this._chatCrypto.open(
          event.encrypted,
          event.sender_id === 'room_partner' ? 'room_partner' : this._stationId,
          event.sender_id === 'room_partner' ? null : (station && station.public_key)
        );
        contentKey = opened.contentKey;
        sealed = opened.payload;
        text = opened.payload.text || null;
        image = opened.payload.image || null;
        media = opened.payload.media
          ? { ...(event.media || {}), ...opened.payload.media }
          : null;
      }
      // Extras ride inside the sealed payload, in the conference beside it (v2.50.0)
      const extra = caCleanChatExtra(event.encrypted ? sealed : event.meta);
      const who = String(event.sender_id || senderName);
      if (extra.react) {
        if (this._chat.applyReaction(threadId, extra.react.mid, who, extra.react.emoji)) this._updateChatList();
        return;
      }
      if (extra.act) {
        this._setChatActivity(threadId, who, senderName, extra.act);
        return;
      }
      // Stage 2 (v2.52.0): only the original sender may change their message
      if (extra.edit) {
        if (this._chat.applyEdit(threadId, extra.edit.mid, who, extra.edit.text)) this._updateChatList();
        return;
      }
      if (extra.del) {
        if (this._chat.applyDelete(threadId, extra.del.mid, who)) this._updateChatList();
        return;
      }
      if (extra.pin) {
        this._chat.setPin(threadId, extra.pin.mid || null);
        this._updateChatList();
        return;
      }
      // Something from a newer version we do not know: no empty bubble
      if (!text && !image && !media) return;
      this._setChatActivity(threadId, who, senderName, 'idle');
      const message = this._chat.addMessage(
        senderName,
        text,
        image,
        false,
        event.platform || 'intercom',
        media,
        threadId,
        { mid: extra.mid, via: extra.via, reply: extra.reply, fwd: extra.fwd, secure: Boolean(event.encrypted), from: who }
      );
      if (message && contentKey) message.contentKey = contentKey;
      if (event.media && message) this._resolveChatMedia(message);
      this._updateChatList();
      this._noteIncomingChat(threadId, senderName, text);
    } catch (err) {
      console.warn('[ChatAssistant] Encrypted chat could not be opened:', err);
      caToast(this.shadowRoot, caT('Eine verschlüsselte Nachricht konnte nicht geöffnet werden.'), 'error', 7000);
    }
  }

  async _resolveChatMedia(message) {
    const md = message && message.media;
    if (!md) return;
    try {
      if (md.data) {
        let blob = caBase64ToBlob(md.data, md.mime);
        if (message.contentKey && md.iv) {
          blob = await this._chatCrypto.decryptBlob(message.contentKey, blob, md.iv);
        }
        md.src = URL.createObjectURL(new Blob([blob], { type: md.mime }));
        delete md.data;
      } else if (md.id) {
        const res = await this._hass.callWS({ type: 'auth/sign_path', path: `/api/chatassistant/call_media/${md.id}`, expires: 86400 });
        if (message.contentKey && md.iv) {
          const response = await this._hass.fetchWithAuth(res.path);
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const plain = await this._chatCrypto.decryptBlob(
            message.contentKey,
            await response.blob(),
            md.iv
          );
          md.src = URL.createObjectURL(new Blob([plain], { type: md.mime }));
        } else {
          md.src = res.path;
        }
      }
    } catch (err) {
      console.warn('[ChatAssistant] Media not available:', err);
      md.error = true;
    }
    this._updateChatList();
  }

  _callVoiceBtnHtml() {
    const rec = this._callRec;
    const label = rec ? caT('Aufnahme beenden und senden') : caT('Sprachnachricht aufnehmen');
    return `<button type="button" id="btnVoice" class="chat-round main ${rec ? 'rec' : ''}" title="${label}" aria-label="${label}" aria-pressed="${!!rec}"><ha-icon icon="mdi:${rec ? 'stop' : 'microphone'}"></ha-icon>${rec ? '<span class="rec-clock" id="recClock">0:00</span>' : ''}</button>`;
  }

  _swapVoiceBtn() {
    const old = this.shadowRoot.getElementById('btnVoice');
    if (!old) return;
    old.outerHTML = this._callVoiceBtnHtml();
    const btn = this.shadowRoot.getElementById('btnVoice');
    if (btn) btn.onclick = () => this._toggleCallVoice();
    this._syncChatSendState();
  }

  async _toggleCallVoice() {
    if (this._callRec) {
      this._stopCallVoice(false);
      return;
    }
    if (!(window.MediaRecorder && navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) {
      caToast(this.shadowRoot, caT('Dieser Browser kann keine Sprachnachrichten aufnehmen.'), 'error');
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      caToast(this.shadowRoot, caT('Kein Zugriff aufs Mikrofon.'), 'error');
      return;
    }
    const type = ['audio/ogg;codecs=opus', 'audio/webm;codecs=opus', 'audio/mp4'].find((t) => MediaRecorder.isTypeSupported(t)) || '';
    const recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    const rec = { recorder, stream, chunks: [], start: Date.now(), cancel: false };
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) rec.chunks.push(e.data); };
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      if (this._callRec === rec) this._callRec = null;
      this._sendChatActivity('idle');
      this._swapVoiceBtn();
      const duration = (Date.now() - rec.start) / 1000;
      if (rec.cancel || duration < 0.8 || !rec.chunks.length) return;
      const mime = (recorder.mimeType || type || 'audio/webm').split(';')[0];
      this._sendChatMedia(new Blob(rec.chunks, { type: mime }), { voice: true, duration: Math.round(duration * 10) / 10 });
    };
    this._sendChatActivity('speaking');
    rec.timer = setInterval(() => {
      const sec = Math.floor((Date.now() - rec.start) / 1000);
      this._sendChatActivity('speaking');
      const clock = this.shadowRoot.getElementById('recClock');
      if (clock) clock.textContent = `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;
      if (sec >= CA_CALL_VOICE_MAX_S) this._stopCallVoice(false);
    }, 500);
    this._callRec = rec;
    recorder.start(1000);
    this._swapVoiceBtn();
  }

  // ---- Message menu (v2.51.0) ----------------------------------------------
  _replyBarInner() {
    if (this._chatEdit) {
      return `<ha-icon class="ca-i" icon="mdi:pencil"></ha-icon><div class="chat-reply-text"><b>${caT('Nachricht bearbeiten')}</b><span>${this._escape(this._chatEdit.text)}</span></div><button type="button" data-reply-cancel title="${caT('Bearbeiten abbrechen')}" aria-label="${caT('Bearbeiten abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
    }
    const r = this._chatReply;
    if (!r) return '';
    return `<ha-icon class="ca-i" icon="mdi:reply"></ha-icon><div class="chat-reply-text"><b>${this._escape(r.name)}</b><span>${this._escape(r.text)}</span></div><button type="button" data-reply-cancel title="${caT('Antwort abbrechen')}" aria-label="${caT('Antwort abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
  }

  _renderReplyBar() {
    if (this._broadcastSync('_renderReplyBar')) return;
    const bar = this.shadowRoot && this.shadowRoot.getElementById('chatReplyBar');
    if (!bar) return;
    bar.innerHTML = this._replyBarInner();
    bar.hidden = !this._chatReply && !this._chatEdit;
    const cancel = bar.querySelector('[data-reply-cancel]');
    if (cancel) cancel.onclick = () => this._clearChatReply();
  }

  _clearChatReply() {
    if (!this._chatReply && !this._chatEdit) return;
    const wasEdit = Boolean(this._chatEdit);
    this._chatReply = null;
    this._chatEdit = null;
    this._renderReplyBar();
    if (wasEdit) {
      const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
      if (input && !this._sendingEdit) { input.value = ''; this._syncChatSendState(); }
    }
  }

  /** Sends the edited text instead of a new message (v2.52.0). */
  _sendChatEdit(text) {
    const edit = this._chatEdit;
    const target = this._chatTarget();
    this._sendingEdit = true;
    this._clearChatReply();
    this._sendingEdit = false;
    if (!edit || !target) return;
    const threadId = this._chat._activeThread;
    if (this._chat.applyEdit(threadId, edit.mid, 'me', text)) this._updateChatList();
    this._deliverChatPayload({ text: null, image: null, media: null, edit: { mid: edit.mid, text } }, target)
      .catch(() => caToast(this.shadowRoot, caT('Die Änderung kam nicht an; die Gegenseite sieht noch den alten Text.'), 'error'));
  }

  /** Contacts a message can be forwarded to: the same ones that offer a chat. */
  _forwardTargets() {
    const out = [];
    (this._stations || []).forEach((st) => {
      if (st.station_id === this._stationId) return;
      if (st.friend_id ? st.online === false : !st.public_key) return;
      out.push({ value: st.station_id, label: st.name, room: false });
    });
    if (this._roomPartnerOnline && this._roomClient && this._roomClient._partnerPublicKey) {
      out.push({ value: 'room_partner', label: caT('{0} (Raum)', this._roomName || caT('Kumpel')), room: true });
    }
    return out;
  }

  async _forwardMessage(m) {
    if (this._call || this._isConference) {
      caToast(this.shadowRoot, caT('Weiterleiten geht nach dem Gespräch: Während eines Anrufs bleibt der Chat beim Gesprächspartner.'), 'info', 6000);
      return;
    }
    const targets = this._forwardTargets();
    if (!targets.length) {
      caToast(this.shadowRoot, caT('Gerade ist niemand erreichbar, an den die Nachricht gehen könnte.'), 'info');
      return;
    }
    const choice = await caDialog(this.shadowRoot, {
      title: caT('Weiterleiten an'),
      message: caMessagePreview(m),
      options: targets.map((t) => ({ value: t.value, label: t.label })),
      confirmText: caT('Weiterleiten'),
    });
    if (!choice) return;
    const target = targets.find((t) => t.value === choice);
    if (!target) return;
    // Read a voice message or video before the chat switches
    let file = null;
    if (m.media && m.media.src) {
      try {
        const blob = await (await fetch(m.media.src)).blob();
        file = new File([blob], m.media.name || m.media.kind || 'medien', { type: m.media.mime || blob.type });
      } catch (err) {
        caToast(this.shadowRoot, caT('Die Datei ist nicht mehr verfügbar und kann nicht weitergeleitet werden.'), 'error');
        return;
      }
    }
    if (this._directChat) this._closeDirectChat();
    this._openDirectChat(target.value, target.label, target.room);
    if (file) {
      await this._sendChatMedia(file, { voice: m.media.kind === 'voice', duration: m.media.duration || null, fwd: true });
    } else {
      this._sendChatMessage(m.text || null, caSafeImageSrc(m.image) ? m.image : null, { fwd: true });
    }
    caToast(this.shadowRoot, caT('An {0} weitergeleitet.', target.label), 'success');
  }

  /**
   * Protocol → Brainstorm (v2.61.0): the AI suggests tasks, shopping items,
   * appointments and ideas with a category; the ticked ones go over in one go.
   */
  async _openBrainstormPicker({ filename = null, text = '', agentId = '', title = '' }) {
    const root = this.shadowRoot;
    if (!root || !this._hass) return;
    caUiStyle(root);
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog ca-tx-dialog ca-bs" role="dialog" aria-modal="true" aria-label="${caT('Nach Brainstorm')}">
      <div class="ca-tx-top"><h3>${caT('💡 Nach Brainstorm')}</h3><button type="button" class="ca-tx-x" data-act="close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <div class="ca-bs-body"><p class="ca-bs-wait"><ha-icon icon="mdi:creation"></ha-icon> ${caT('Der KI-Assistent sucht Aufgaben, Einkäufe, Termine und Ideen …')}</p></div>
      <div class="ca-dialog-actions ca-tx-foot">
        <button type="button" class="ca-btn-text" data-act="close">${caT('Abbrechen')}</button>
        <button type="button" class="ca-btn-filled" data-act="send" disabled><ha-icon icon="mdi:send"></ha-icon> <span>${caT('Nach Brainstorm')}</span></button>
      </div></div>`;
    const body = back.querySelector('.ca-bs-body');
    const sendBtn = back.querySelector('[data-act="send"]');
    const close = () => back.remove();
    back.addEventListener('click', (ev) => {
      if (ev.target === back || ev.target.closest('[data-act="close"]')) close();
    });
    back.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') close(); });
    root.appendChild(back);
    let data;
    try {
      const msg = { type: 'chatassistant/brainstorm/extract', agent_id: agentId };
      if (filename) msg.filename = filename;
      else msg.text = text;
      data = await this._hass.callWS(msg);
    } catch (err) {
      body.innerHTML = `<p>${caT('Der KI-Assistent konnte keine Liste erstellen.')}</p><pre class="ca-dialog-pre">${caEscape((err && err.message) || String(err))}</pre>`;
      return;
    }
    const items = (data && data.items) || [];
    const cats = (data && data.categories) || [];
    const people = new Map(((data && data.persons) || []).map((p) => [p.entity_id, p.name]));
    if (!items.length) {
      body.innerHTML = `<p>${caT('Im Gespräch wurde nichts gefunden, was man festhalten müsste.')}</p>`;
      return;
    }
    const groups = [
      ['task', 'mdi:checkbox-marked-outline', caT('Aufgaben')],
      ['shopping', 'mdi:cart-outline', caT('Einkauf')],
      ['appointment', 'mdi:calendar-clock', caT('Termine')],
      ['idea', 'mdi:lightbulb-outline', caT('Ideen')],
    ];
    const when = (due) => {
      if (!due) return '';
      const d = new Date(due.length <= 10 ? `${due}T00:00` : due);
      if (Number.isNaN(d.getTime())) return due;
      const day = caFmt({ weekday: 'short', day: 'numeric', month: 'numeric' }).format(d);
      return due.length <= 10 ? day : `${day} ${caFmt({ hour: '2-digit', minute: '2-digit' }).format(d)}`;
    };
    const prio = { low: 'niedrig', medium: 'mittel', high: 'hoch', urgent: 'dringend' };
    const catOptions = (sel) => cats.map((c) => `<option value="${caEscape(c)}" ${c === sel ? 'selected' : ''}>${caEscape(c)}</option>`).join('');
    const unsure = items.filter((it) => it.unsure).length;
    body.innerHTML = (unsure ? `<p class="ca-bs-note">${unsure === 1 ? caT('Ein Eintrag ist keiner Kategorie sicher zuzuordnen und steht auf Inbox.') : caT('{0} Einträge sind keiner Kategorie sicher zuzuordnen und stehen auf Inbox.', unsure)} ${caT('Bei Bedarf unten umstellen.')}</p>` : '') + groups.map(([kind, icon, label]) => {
      const list = items.map((it, i) => [it, i]).filter(([it]) => it.kind === kind);
      if (!list.length) return '';
      return `<section class="ca-bs-group">
        <label class="ca-bs-head"><input type="checkbox" data-all="${kind}" ${list.some(([it]) => !it.duplicate) ? 'checked' : ''} />
          <ha-icon icon="${icon}"></ha-icon><span>${label}</span><small>${list.length}</small></label>
        ${list.map(([it, i]) => {
          const meta = [
            it.due ? `📅 ${caEscape(when(it.due))}` : '',
            it.assignee ? `👤 ${caEscape(people.get(it.assignee) || it.assignee)}` : '',
            it.priority ? `⚑ ${prio[it.priority] || it.priority}` : '',
            it.duplicate ? `<span class="ca-tag">${caT('schon offen in {0}', caEscape(it.duplicate))}</span>` : '',
          ].filter(Boolean).join(' · ');
          return `<div class="ca-bs-item ${it.duplicate ? 'dup' : ''} ${it.unsure ? 'unsure' : ''}" data-kind="${kind}">
            <input type="checkbox" data-pick="${i}" ${it.duplicate ? '' : 'checked'} aria-label="${caT('Übernehmen')}" />
            <div class="ca-bs-main">
              <input type="text" class="ca-bs-text" data-text="${i}" value="${caEscape(it.text)}" maxlength="300" aria-label="${caT('Text')}" />
              <div class="ca-bs-row">
                ${cats.length ? `<select data-cat="${i}" aria-label="${caT('Kategorie')}">${catOptions(it.category)}</select>` : ''}
                ${it.unsure ? `<small class="ca-bs-unsure">${caT('Kategorie unsicher – bitte prüfen')}</small>` : ''}
                ${meta ? `<small>${meta}</small>` : ''}
              </div>
              ${it.quote ? `<small class="ca-bs-quote">„${caEscape(it.quote)}“</small>` : ''}
            </div></div>`;
        }).join('')}
      </section>`;
    }).join('');
    const picked = () => [...body.querySelectorAll('[data-pick]')].filter((c) => c.checked).map((c) => Number(c.dataset.pick));
    const update = () => {
      const n = picked().length;
      sendBtn.disabled = !n;
      sendBtn.querySelector('span').textContent = n ? caT('{0} nach Brainstorm', n) : caT('Nach Brainstorm');
      body.querySelectorAll('[data-all]').forEach((all) => {
        const boxes = [...body.querySelectorAll(`.ca-bs-item[data-kind="${all.dataset.all}"] [data-pick]`)];
        all.checked = boxes.every((b) => b.checked);
        all.indeterminate = !all.checked && boxes.some((b) => b.checked);
      });
    };
    body.addEventListener('change', (ev) => {
      const all = ev.target.closest('[data-all]');
      if (all) {
        body.querySelectorAll(`.ca-bs-item[data-kind="${all.dataset.all}"] [data-pick]`).forEach((b) => { b.checked = all.checked; });
      }
      const cat = ev.target.closest('[data-cat]');
      if (cat) {
        items[Number(cat.dataset.cat)].category = cat.value;
        cat.closest('.ca-bs-item').classList.remove('unsure');
        const hint = cat.parentElement.querySelector('.ca-bs-unsure');
        if (hint) hint.remove();
      }
      update();
    });
    body.addEventListener('input', (ev) => {
      const field = ev.target.closest('[data-text]');
      if (field) items[Number(field.dataset.text)].text = field.value;
    });
    update();
    sendBtn.onclick = async () => {
      const chosen = picked().map((i) => items[i]).filter((it) => String(it.text || '').trim());
      if (!chosen.length) return;
      sendBtn.disabled = true;
      try {
        const res = await this._hass.callWS({
          type: 'chatassistant/brainstorm/add',
          items: chosen.map(({ text: t, category, priority, due, assignee, quote }) => ({ text: t.trim(), category, priority, due, assignee, quote })),
          source: caT('Protokoll: {0}', String(title || caT('Gespräch')).replace(/^(Protokoll|Transcript) – /, '')).slice(0, 80),
          ...(filename ? { filename } : {}),
        });
        const n = (res && res.added) || 0;
        close();
        caToast(root, n === chosen.length
          ? caT('{0} {1} in Brainstorm angelegt.', n, n === 1 ? caT('Eintrag') : caT('Einträge'))
          : caT('{0} von {1} in Brainstorm angelegt.', n, chosen.length), n ? 'success' : 'error');
        if (filename) this._loadTranscripts();
      } catch (err) {
        sendBtn.disabled = false;
        caToast(root, caT('Brainstorm: {0}', (err && err.message) || caT('hat nicht geklappt')), 'error');
      }
    };
  }

  /** Echos, to-do lists, Brainstorm, AI – loaded once per page (v2.53.0). */
  async _loadMessageTargets(force = false) {
    if (!this._hass) return;
    // A second caller waits for the running request instead of getting nothing
    if (this._msgTargetsLoading) return this._msgTargetsLoading;
    if (!force && this._msgTargets) return;
    this._msgTargetsLoading = (async () => {
      try {
        this._msgTargets = await this._hass.callWS({ type: 'chatassistant/message/targets' });
      } catch (err) {
        // An older integration without the command: no stage-3 actions
        this._msgTargets = { echos: [], todos: [], brainstorm: false, ai: false, agent: '' };
      } finally {
        this._msgTargetsLoading = null;
      }
    })();
    return this._msgTargetsLoading;
  }

  /** Message menu stage 3: what Home Assistant can do with a text message. */
  _homeActs(m) {
    const t = this._msgTargets;
    if (!t || !m || !m.text) return [];
    const acts = [];
    if (t.echos && t.echos.length) acts.push(['speak', 'mdi:account-voice', caT('Auf Echo vorlesen')]);
    if (t.brainstorm || (t.todos && t.todos.length)) acts.push(['note', 'mdi:notebook-plus-outline', caT('Merken')]);
    if (t.ai) acts.push(['ai', 'mdi:creation-outline', caT('KI-Assistent')]);
    return acts;
  }

  /** Pick from a list, the last choice first (stored per device). */
  async _pickRemembered(key, title, message, items, confirmText) {
    let last = null;
    try { last = localStorage.getItem(key); } catch (e) { /* private mode */ }
    const sorted = [...items].sort((a, b) => (b.value === last) - (a.value === last));
    const choice = await caDialog(this.shadowRoot, { title, message, options: sorted, confirmText });
    if (choice) {
      try { localStorage.setItem(key, choice); } catch (e) { /* private mode */ }
    }
    return choice;
  }

  async _homeAction(act, m) {
    const root = this.shadowRoot;
    const t = this._msgTargets || {};
    const sender = m.isMe ? '' : (m.senderName || '');
    const preview = caMessagePreview(m);
    const call = (action, target = '') => this._hass.callWS({
      type: 'chatassistant/message/act', action, text: m.text, target, sender,
    });
    try {
      if (act === 'speak') {
        const echo = await this._pickRemembered('ca_msg_echo', caT('Auf Echo vorlesen'), preview,
          t.echos.map((e) => ({ value: e.entity_id, label: e.name })), caT('Vorlesen'));
        if (!echo) return;
        await call('speak', echo);
        caToast(root, caT('Der Echo liest die Nachricht vor.'), 'success');
      } else if (act === 'note') {
        const items = [
          ...(t.brainstorm ? [{ value: 'brainstorm', label: caT('💡 Brainstorm-Notiz') }] : []),
          ...(t.todos || []).map((x) => ({ value: x.entity_id, label: `☑️ ${x.name}` })),
        ];
        const where = await this._pickRemembered('ca_msg_note', caT('Merken in'), preview, items, caT('Merken'));
        if (!where) return;
        let category = '';
        const cats = t.brainstorm_categories || [];
        if (where === 'brainstorm' && cats.length) {
          // Category: chosen, or suggested by the AI (v2.61.0)
          category = await this._pickRemembered('ca_msg_note_cat', caT('Brainstorm-Kategorie'), preview, [
            ...(t.ai ? [{ value: 'auto', label: caT('✨ Automatisch (KI schlägt vor)') }] : []),
            ...cats.map((c) => ({ value: c, label: c })),
          ], caT('Merken'));
          if (!category) return;
          if (category === 'auto') caToast(root, caT('Der KI-Assistent sucht die passende Kategorie …'), 'info', 3000);
        }
        const res = await this._hass.callWS({
          type: 'chatassistant/message/act', action: 'note', text: m.text, target: where, sender,
          ...(category ? { category } : {}),
        });
        const label = (items.find((x) => x.value === where) || {}).label || '';
        const cat = (res && res.category) || (category !== 'auto' ? category : '');
        caToast(root, `Gemerkt: ${label.replace(/^\S+\s/, '')}${cat ? ` → ${cat}` : ''}`, 'success');
      } else if (act === 'ai') {
        const kind = await caDialog(root, {
          title: caT('KI-Assistent'),
          message: preview,
          options: [
            { value: 'reply', label: caT('Antwort vorschlagen') },
            { value: 'translate', label: caT('Übersetzen') },
            { value: 'summary', label: caT('Zusammenfassen') },
          ],
          confirmText: 'Los',
        });
        if (!kind) return;
        caToast(root, caT('Der KI-Assistent arbeitet …'), 'info', 4000);
        const res = await call(kind);
        const answer = (res && res.text) || '';
        const titles = { reply: caT('Antwortvorschlag'), translate: caT('Übersetzung'), summary: caT('Zusammenfassung') };
        const canInsert = kind === 'reply' && Boolean(this._chatTarget());
        const ok = await caDialog(root, {
          title: titles[kind],
          pre: answer,
          confirmText: canInsert ? caT('In Eingabe übernehmen') : caT('Kopieren'),
          cancelText: caT('Schließen'),
        });
        if (!ok) return;
        if (canInsert) {
          const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
          if (input) {
            input.value = answer;
            input.focus({ preventScroll: true });
            this._syncChatSendState();
          }
        } else if (await caCopyText(answer)) {
          caToast(root, caT('Kopiert.'), 'success');
        }
      }
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  async _chatMessageAction(act, m) {
    const root = this.shadowRoot;
    const threadId = this._chat._activeThread;
    if (act === 'speak' || act === 'note' || act === 'ai') {
      this._homeAction(act, m);
      return;
    }
    if (act === 'reply') {
      this._chatReply = { mid: m.mid || null, name: m.isMe ? 'Du' : (m.senderName || caT('Partner')), text: caMessagePreview(m) };
      this._renderReplyBar();
      const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
      if (input) input.focus({ preventScroll: true });
    } else if (act === 'copy') {
      const ok = await caCopyText(m.text || '');
      caToast(root, ok ? caT('Kopiert.') : caT('Kopieren wird von diesem Browser blockiert.'), ok ? 'success' : 'error');
    } else if (act === 'forward') {
      await this._forwardMessage(m);
    } else if (act === 'save') {
      const stamp = new Date(m.ts || Date.now()).toISOString().slice(0, 16).replace(/[-:T]/g, '');
      if (caSafeImageSrc(m.image)) caDownload(m.image, `chat-foto-${stamp}.jpg`);
      else if (m.media && m.media.src) caDownload(m.media.src, m.media.name || `chat-${m.media.kind}-${stamp}`);
    } else if (act === 'info') {
      const when = new Date(m.ts || Date.now()).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
      const how = m.via === 'voice' ? caT('Gesprochen (diktiert)') : (m.via === 'typed' ? caT('Geschrieben') : (m.via === 'camera' ? caT('Live-Kamerabild') : (m.media ? caT('Medien') : '–')));
      const lines = [
        `${m.isMe ? caT('Gesendet') : caT('Empfangen')}: ${when}`,
        `Von: ${m.isMe ? 'dir' : (m.senderName || caT('Partner'))}`,
        `Art: ${how}${m.fwd ? caT(' · weitergeleitet') : ''}`,
        caT('Verschlüsselung: {0}', m.secure ? caT('Ende-zu-Ende (nur ihr beide könnt sie lesen)') : caT('über Home Assistant (Hauskonferenz)')),
        caT('Status: {0}', m.failed ? caT('Nicht zugestellt') : (m.isMe ? caT('Abgeschickt') : caT('Erhalten'))),
      ];
      if (m.reply) lines.push(caT('Antwort auf: {0}: {1}', m.reply.name, m.reply.text));
      const reacts = Object.entries(m.reactions || {});
      if (reacts.length) lines.push(caT('Reaktionen: {0}', reacts.map(([who, e]) => `${e} ${who === 'me' ? caT('du') : who}`).join(', ')));
      caDialog(root, { title: caT('Nachricht'), pre: lines.join('\n'), confirmText: caT('Schließen'), cancelText: '' });
    } else if (act === 'edit' || act === 'unsend' || act === 'pin' || act === 'unpin') {
      const target = this._chatTarget();
      if (!target || !m.mid) return;
      if (!this._chatEditSupported(target)) {
        caToast(root, caT('Die Gegenstelle hat noch eine ältere ChatAssistant-Version. Bearbeiten, Löschen für alle und Anheften gehen erst, wenn beide mindestens 2.52 haben.'), 'info', 7000);
        return;
      }
      if (act === 'edit') {
        this._chatReply = null;
        this._chatEdit = { mid: m.mid, text: caMessagePreview(m) };
        this._renderReplyBar();
        const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
        if (input) {
          input.value = m.text || '';
          input.focus({ preventScroll: true });
          this._syncChatSendState();
        }
        return;
      }
      if (act === 'unsend') {
        const ok = await caDialog(root, {
          title: caT('Für alle löschen?'),
          message: caT('Die Nachricht wird bei dir und bei der Gegenseite durch „Nachricht gelöscht“ ersetzt.'),
          confirmText: caT('Für alle löschen'),
          danger: true,
        });
        if (!ok) return;
        if (this._chat.applyDelete(threadId, m.mid, 'me')) this._updateChatList();
        this._deliverChatPayload({ text: null, image: null, media: null, del: { mid: m.mid } }, target)
          .catch(() => caToast(root, caT('Die Gegenseite war nicht erreichbar; dort steht die Nachricht noch.'), 'error'));
        return;
      }
      const pinMid = act === 'pin' ? m.mid : '';
      this._chat.setPin(threadId, pinMid || null);
      this._updateChatList();
      this._deliverChatPayload({ text: null, image: null, media: null, pin: { mid: pinMid } }, target).catch(() => {});
    } else if (act === 'delete') {
      const ok = await caDialog(root, {
        title: caT('Für dich löschen?'),
        message: caT('Die Nachricht verschwindet nur auf diesem Gerät. Die Gegenseite behält sie.'),
        confirmText: caT('Löschen'),
        danger: true,
      });
      if (ok && this._chat.deleteMessage(threadId, m.key)) this._updateChatList();
    }
  }

  // ---- Chat extras: reactions, live status, dictation (v2.50.0) ----------
  /** Reactions and live status only go to cards that understand them (else empty bubbles). */
  _chatExtrasSupported(target, feature = 'chat_extras', since = '2.50.0') {
    if (!target) return false;
    if (target.id === 'all') return true; // the integration filters the conference
    if (target.room) {
      const v = this._roomPartnerVersion;
      return Boolean(v && Array.isArray(v.features) && v.features.includes(feature));
    }
    const station = (this._stations || []).find((st) => st.station_id === target.id);
    if (!station || !station.version) return false;
    if (Array.isArray(station.features)) return station.features.includes(feature);
    return caCompareVersions(station.version, since) >= 0;
  }

  _chatEditSupported(target) {
    return this._chatExtrasSupported(target, 'chat_edit', '2.52.0');
  }

  async _sendChatReaction(mid, emoji) {
    const target = this._chatTarget();
    if (!target || !mid) return;
    this._chat.applyReaction(target.id, mid, 'me', emoji);
    this._updateChatList();
    if (!this._chatExtrasSupported(target)) {
      caToast(this.shadowRoot, caT('Die Gegenstelle hat noch eine ältere ChatAssistant-Version und sieht Reaktionen erst nach einem Update.'), 'info', 6000);
      return;
    }
    try {
      await this._deliverChatPayload({ text: null, image: null, media: null, react: { mid, emoji } }, target);
    } catch (err) {
      console.warn('[ChatAssistant] Reaction not delivered:', err);
    }
  }

  /** typing | speaking | idle; repeated at most every few seconds, idle once. */
  _sendChatActivity(state) {
    const target = this._chatTarget();
    if (!target || !this._chatExtrasSupported(target)) return;
    const last = this._chatActivitySent;
    const now = Date.now();
    if (state === 'idle') {
      if (!last || last.state === 'idle') return;
    } else if (last && last.state === state && last.target === target.id && now - last.at < CA_CHAT_ACTIVITY_SEND_MS) {
      return;
    }
    this._chatActivitySent = { state, target: target.id, at: now };
    Promise.resolve(this._deliverChatPayload({ text: null, image: null, media: null, act: state }, target))
      .catch(() => {});
  }

  _setChatActivity(threadId, who, name, state) {
    if (!this._chatActivity) this._chatActivity = new Map();
    const key = `${threadId}|${who}`;
    const had = this._chatActivity.has(key);
    if (state === 'idle') {
      if (!had) return;
      this._chatActivity.delete(key);
    } else {
      this._chatActivity.set(key, { threadId: String(threadId), name: name || caT('Partner'), state, until: Date.now() + CA_CHAT_ACTIVITY_MS });
      if (!this._chatActivityTimer) {
        this._chatActivityTimer = setInterval(() => {
          let changed = false;
          for (const [k, v] of this._chatActivity) {
            if (v.until < Date.now()) { this._chatActivity.delete(k); changed = true; }
          }
          if (!this._chatActivity.size) { clearInterval(this._chatActivityTimer); this._chatActivityTimer = null; }
          if (changed) this._renderChatActivity();
        }, 1000);
      }
    }
    this._renderChatActivity();
  }

  _chatActivityText() {
    const target = this._chatTarget();
    if (!target || !this._chatActivity || !this._chatActivity.size) return '';
    const items = [...this._chatActivity.values()].filter((a) => a.threadId === String(target.id) && a.until >= Date.now());
    if (!items.length) return '';
    return items.map((a) => `<span class="chat-activity-item ${a.state}"><ha-icon class="ca-i" icon="mdi:${a.state === 'speaking' ? 'microphone' : 'pencil'}"></ha-icon> ${this._escape(a.name)} ${a.state === 'speaking' ? 'spricht' : 'schreibt'}<span class="chat-dots"><i></i><i></i><i></i></span></span>`).join('');
  }

  _renderChatActivity() {
    if (this._broadcastSync('_renderChatActivity')) return;
    const el = this.shadowRoot && this.shadowRoot.getElementById('chatActivity');
    if (el) el.innerHTML = this._chatActivityText();
  }

  /** Empty input: the round button records a voice message; with text it sends (v2.50.3). */
  _syncChatSendState() {
    const root = this._uiRoot && this._uiRoot();
    const bottom = root && root.getElementById('chatBottom');
    const input = root && root.getElementById('chatInput');
    if (!bottom || !input) return;
    bottom.classList.toggle('has-text', Boolean(input.value.trim()));
    bottom.classList.toggle('recording', Boolean(this._callRec));
  }

  _dictateBtnHtml() {
    const on = Boolean(this._dictation);
    const label = on ? caT('Diktat beenden') : caT('Nachricht diktieren');
    return `<button type="button" id="btnDictate" class="chat-field-btn ${on ? 'rec' : ''}" ${on ? '' : 'hidden'} title="${label}" aria-label="${label}" aria-pressed="${on}"><ha-icon icon="mdi:${on ? 'microphone-off' : 'microphone'}"></ha-icon></button>`;
  }

  _swapDictateBtn() {
    if (this._broadcastSync('_swapDictateBtn')) return;
    const old = this.shadowRoot && this.shadowRoot.getElementById('btnDictate');
    if (!old) return;
    old.outerHTML = this._dictateBtnHtml();
    const btn = this.shadowRoot.getElementById('btnDictate');
    if (btn) btn.onclick = () => this._toggleDictation();
  }

  /** Speech to text into the input; the message is then marked as spoken. */
  async _toggleDictation() {
    if (this._dictation) {
      this._stopDictation();
      return;
    }
    if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)) {
      caToast(this.shadowRoot, caT('Dieser Browser gibt das Mikrofon nicht frei.'), 'error');
      return;
    }
    const engine = new TranscriptionEngine({
      getHass: () => this._hass,
      onChange: () => {},
      onLocal: (text, isFinal) => {
        const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
        if (!input || !this._dictation) return;
        if (isFinal) {
          const clean = String(text || '').trim();
          if (!clean) return;
          input.value = input.value.trim() ? `${input.value.trim()} ${clean}` : clean;
          input.placeholder = caT('Weiter sprechen oder senden …');
          this._chatDictated = true;
          this._syncChatSendState();
        } else {
          input.placeholder = `🎤 ${String(text || '').slice(-60)}`;
        }
        this._sendChatActivity('speaking');
      },
    });
    engine.configure('auto');
    engine.prime();
    let stream = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      caToast(this.shadowRoot, caT('Kein Zugriff aufs Mikrofon.'), 'error');
      return;
    }
    this._dictation = { engine, stream };
    this._swapDictateBtn();
    this._sendChatActivity('speaking');
    this._dictation.timer = setInterval(() => this._sendChatActivity('speaking'), CA_CHAT_ACTIVITY_SEND_MS);
    try {
      await engine.start(stream, false, { speaker: 'Ich', hideOutput: true });
    } catch (err) {
      console.warn('[ChatAssistant] Dictation failed:', err);
    }
    if (this._dictation && engine.mode === 'off') {
      this._stopDictation();
      caToast(this.shadowRoot, caT('Keine Spracherkennung verfügbar. Richte in Home Assistant eine Sprache-zu-Text-Engine ein oder nutze einen Browser mit Spracherkennung.'), 'error', 8000);
    }
  }

  _stopDictation() {
    const d = this._dictation;
    if (!d) return;
    this._dictation = null;
    clearInterval(d.timer);
    try { d.engine.stop(); } catch (_e) { /* already stopped */ }
    if (d.stream) d.stream.getTracks().forEach((t) => t.stop());
    const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
    if (input) input.placeholder = caT('Nachricht …');
    this._swapDictateBtn();
    this._sendChatActivity('idle');
  }

  _stopCallVoice(cancel) {
    const rec = this._callRec;
    if (!rec) return;
    rec.cancel = cancel;
    try {
      if (rec.recorder.state !== 'inactive') rec.recorder.stop();
    } catch (err) {
      rec.stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      this._callRec = null;
    }
  }

  _updateChatList() {
    if (this._broadcastSync('_updateChatList')) return;
    const list = this.shadowRoot.getElementById('chatList');
    if (list && this._chat) this._chat.renderMessages(list);
  }

  _updateSubtitles() {
    if (this._broadcastSync('_updateSubtitles')) return;
    const container = this.shadowRoot.getElementById('subtitlesContainer');
    if (container && this._transcription) this._transcription.renderSubtitles(container);
  }

  _render() {
    if (this._isEngine() || !this.shadowRoot) return;

    if (!this._rendered) {
      this.shadowRoot.innerHTML = `
        <style>
          :host {
            display: block;
            --ca-bg: var(--ha-card-background, var(--card-background-color, #18191a));
            --ca-primary: var(--primary-color, #3b82f6);
            --ca-text: var(--primary-text-color, #ffffff);
            --ca-subtext: color-mix(in srgb, var(--secondary-text-color, #9ca3af) 80%, var(--primary-text-color, #ffffff));
            /* Accent and status colours as text or filled buttons, readable on light
               and dark themes (WCAG AA, D10) */
            --ca-primary-text: color-mix(in srgb, var(--primary-color, #3b82f6) 60%, var(--primary-text-color, #888));
            --ca-primary-fill: color-mix(in srgb, var(--primary-color, #3b82f6) 70%, #000);
            --ca-green-text: color-mix(in srgb, var(--ca-green) 55%, var(--ca-text));
            --ca-red-text: color-mix(in srgb, var(--ca-red) 55%, var(--ca-text));
            --ca-amber-text: color-mix(in srgb, var(--ca-amber) 55%, var(--ca-text));
            --ca-blue-text: color-mix(in srgb, var(--ca-blue) 55%, var(--ca-text));
            --ca-green: var(--green-color, #10b981);
            --ca-red: var(--red-color, #ef4444);
            --ca-blue: var(--blue-color, #60a5fa);
            --ca-purple: var(--purple-color, #a855f7);
            --ca-amber: var(--amber-color, #d97706);
            --ca-orange: var(--orange-color, #fb923c);
            --ca-sky: var(--light-blue-color, #38bdf8);
            --ca-muted: var(--disabled-text-color, #6b7280);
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

          .card-box.is-tile {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            min-height: 0 !important;
          }
          .card-box.is-tile .header {
            display: none !important;
          }

          .card-box.is-panel {
            min-height: 520px;
            padding: 24px;
          }

          /* WashData & Bubble Card Pro Tile Layout */
          .ca-tile {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px 14px;
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-lg);
            gap: 12px;
            cursor: pointer;
            transition: background 0.18s ease, border-color 0.18s ease, transform 0.12s ease;
          }
          .ca-tile:hover {
            background: var(--ca-surface-2);
            border-color: var(--ca-border);
          }
          .ca-tile-icon {
            width: 44px;
            height: 44px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-lg);
            background: var(--ca-surface-2);
            flex-shrink: 0;
            position: relative;
          }
          .ca-tile-icon.online {
            background: rgba(59, 130, 246, 0.2);
            color: var(--ca-blue);
            border: 1.5px solid rgba(59, 130, 246, 0.35);
          }
          .ca-tile-icon.dnd {
            background: rgba(192, 132, 252, 0.2);
            color: var(--ca-purple);
            border: 1.5px solid rgba(192, 132, 252, 0.35);
          }
          .ca-status-dot {
            position: absolute;
            bottom: 2px;
            right: 2px;
            width: 10px;
            height: 10px;
            background: var(--ca-green);
            border-radius: 50%;
            border: 2px solid var(--ca-bg);
          }
          .ca-tile-info {
            display: flex;
            flex-direction: column;
            gap: 2px;
            min-width: 0;
            flex: 1;
          }
          .ca-tile-title {
            font-weight: 700;
            font-size: 0.92rem;
            color: var(--ca-text);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .ca-tile-subtitle {
            font-size: var(--ca-fs-xs);
            color: var(--ca-subtext);
            display: flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .ca-tile-pill {
            background: var(--ca-surface-2);
            padding: 1px 6px;
            border-radius: var(--ca-r-sm);
            font-size: 0.68rem;
            font-weight: 600;
          }
          .ca-tile-actions {
            display: flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
          }
          .ca-tile-btn {
            background: var(--ca-surface-2);
            border: 1px solid var(--ca-border);
            color: var(--ca-text);
            width: 38px;
            height: 38px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-md);
            padding: 0;
            cursor: pointer;
            transition: background 0.15s ease, transform 0.12s ease;
          }
          .ca-tile-btn:hover {
            background: var(--ca-surface-3);
            transform: scale(1.06);
          }
          .ca-tile-btn.primary {
            background: var(--ca-primary, #3b82f6);
            border-color: transparent;
            color: var(--ca-on-accent);
          }
          .ca-tile-btn.primary:hover {
            background: var(--ca-primary-fill, var(--ca-primary));
            filter: brightness(0.88);
          }
          .ca-tile-btn.active {
            background: rgba(192, 132, 252, 0.3);
            border-color: rgba(192, 132, 252, 0.5);
            color: var(--ca-purple);
          }

          .header {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 8px 12px;
            margin-bottom: 16px;
          }

          .header-actions {
            display: flex;
            flex-wrap: wrap;
            justify-content: flex-end;
            gap: 8px;
            align-items: center;
            margin-left: auto;
          }

          .header-actions .chip-btn,
          .station-badge {
            white-space: nowrap;
          }

          .dnd-label { margin-left: 6px; }

          /* Narrow cards (phones, small columns): bell icon only (v2.11.28) */
          .card-box { container-type: inline-size; }
          @container (max-width: 400px) {
            .dnd-label { display: none; }
          }

          .ca-title-stack { display: flex; align-items: center; gap: 8px; min-width: 0; }
          .ca-version { flex: none; font-size: 0.72rem; font-weight: 500; line-height: 1.2; padding: 2px 8px; border-radius: 10px;
            background: var(--ca-surface-1, rgba(127,127,127,.12)); color: var(--ca-subtext, var(--secondary-text-color)); white-space: nowrap; }
          .logo-wrap {
            min-width: 0;
            display: flex;
            align-items: center;
            gap: 10px;
            font-weight: 700;
            font-size: var(--ca-fs-lg);
            letter-spacing: -0.01em;
          }

          .header-icon {
            width: 28px;
            height: 28px;
            border-radius: var(--ca-r-sm);
            object-fit: contain;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
          }

          .station-badge {
            background: var(--ca-surface-2);
            color: var(--ca-subtext);
            border: 1px solid var(--ca-border);
            font-family: inherit;
            cursor: pointer;
          }
          .header-actions .header-icon-btn,
          .header-actions .station-badge {
            box-sizing: border-box;
            width: 40px;
            height: 40px;
            min-width: 40px;
            min-height: 40px;
            padding: 0;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
          }
          .header-actions .header-icon-btn[hidden] { display: none; }
          .header-actions .header-icon-btn ha-icon,
          .header-actions .station-badge ha-icon { --mdc-icon-size: 20px; }
          .header-actions .header-close-btn {
            background: rgba(239, 68, 68, 0.16);
            border-color: rgba(239, 68, 68, 0.4);
            color: var(--ca-red);
          }
          .header-actions .header-close-btn:hover { background: rgba(239, 68, 68, 0.26); }
          .station-rename { display: inline-flex; align-items: center; gap: 6px; }
          .station-name-input {
            width: 9em;
            font: inherit;
            color: var(--primary-text-color);
            background: var(--card-background-color);
            border: 1px solid var(--primary-color);
            border-radius: 8px;
            padding: 4px 8px;
            height: 36px;
            box-sizing: border-box;
          }
          .station-name-save {
            border: none;
            background: var(--ca-primary-fill, var(--primary-color));
            color: var(--text-primary-color, #fff);
            border-radius: 50%;
            /* The generic button rule adds padding and min-height 40px,
               which made it an oval (v2.61.3) */
            box-sizing: border-box;
            flex: none;
            padding: 0;
            width: 36px;
            height: 36px;
            min-width: 36px;
            min-height: 36px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
          }

          .station-list {
            display: flex;
            flex-direction: column;
            gap: 10px;
          }






          .indicator {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: var(--ca-green);
          }

          .indicator.busy { background: var(--ca-amber); }
          .indicator.dnd { background: var(--ca-red); }
          .indicator.offline { background: var(--ca-muted); }

          .remote-pill {
            font-size: 0.65rem;
            background: rgba(59, 130, 246, 0.2);
            color: var(--ca-blue);
            border: 1px solid rgba(59, 130, 246, 0.4);
            padding: 2px 6px;
            border-radius: var(--ca-r-sm);
            font-weight: 600;
          }

          .remote-pill.cloudflare {
            background: rgba(249, 115, 22, 0.2);
            color: var(--ca-orange);
            border-color: rgba(249, 115, 22, 0.4);
          }

          .remote-pill.tailscale {
            background: rgba(16, 185, 129, 0.2);
            color: var(--ca-green);
            border-color: rgba(16, 185, 129, 0.4);
          }

          .remote-pill.custom {
            background: rgba(168, 85, 247, 0.2);
            color: var(--ca-purple);
            border-color: rgba(168, 85, 247, 0.4);
          }



          .loopback-status { font-size: 0.8rem; margin-top: 8px; color: var(--ca-primary-text, var(--ca-primary)); }
          .loopback-status:empty { display: none; }
          .modal-close {
            background: none;
            border: none;
            color: var(--ca-subtext);
            cursor: pointer;
            min-width: 36px;
            min-height: 36px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
          }
          .modal-close:hover { background: var(--ca-surface-2); color: var(--ca-text); }
          .chip-btn {
            background: var(--ca-surface-2);
            border: 1px solid var(--ca-border);
            color: var(--ca-text);
            font-size: var(--ca-fs-xs);
            padding: 5px 10px;
            border-radius: var(--ca-r-md);
            cursor: pointer;
            transition: background 0.15s ease;
          }
          .chip-btn:hover {
            background: var(--ca-surface-3);
          }

          .door-btn {
            background: var(--ca-green) !important;
          }

          .modal-backdrop {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.78);
            backdrop-filter: blur(8px);
            z-index: 50;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 16px;
            box-sizing: border-box;
          }
          .modal-box {
            background: var(--ca-bg);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-lg);
            width: 100%;
            max-width: 440px;
            padding: 20px;
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6);
            display: flex;
            flex-direction: column;
            gap: 14px;
            color: var(--ca-text);
          }
          .modal-title {
            font-size: var(--ca-fs-lg);
            font-weight: 700;
            display: flex;
            justify-content: space-between;
            align-items: center;
          }
          .modal-desc {
            font-size: var(--ca-fs-xs);
            color: var(--ca-subtext);
            line-height: 1.4;
          }
          .form-group {
            display: flex;
            flex-direction: column;
            gap: 5px;
          }
          .form-label {
            font-size: var(--ca-fs-xs);
            font-weight: 600;
            color: var(--ca-subtext);
          }
          .form-input {
            background: var(--ca-surface-2);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-md);
            padding: 8px 12px;
            min-height: 40px;
            box-sizing: border-box;
            color: var(--ca-text);
            font-size: var(--ca-fs-sm);
            outline: none;
          }
          .form-input:focus {
            border-color: var(--ca-primary-text, var(--ca-primary));
          }

          .dnd-active {
            background: rgba(168, 85, 247, 0.28) !important;
            border-color: var(--ca-purple) !important;
            color: var(--ca-purple) !important;
            font-weight: 700;
          }
          .dsp-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 8px 0;
            border-bottom: 1px solid var(--ca-border);
          }
          .dsp-row:last-child { border-bottom: none; }
          .dsp-label { font-size: var(--ca-fs-sm); font-weight: 600; }
          .dsp-desc { font-size: var(--ca-fs-xs); color: var(--ca-subtext); margin-top: 2px; }

          .media-notice {
            position: absolute;
            top: 44px;
            left: 50%;
            transform: translateX(-50%);
            width: min(92%, 560px);
            z-index: 6;
            padding: 8px 12px;
            border-radius: var(--ca-r-md);
            background: rgba(180, 83, 9, 0.92);
            color: #fff;
            font-size: var(--ca-fs-xs);
            line-height: 1.35;
            text-align: center;
          }
          .door-toast {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(16, 185, 129, 0.96);
            color: white;
            padding: 12px 22px;
            border-radius: 28px;
            font-weight: 700;
            font-size: var(--ca-fs-md);
            box-shadow: 0 8px 28px rgba(0, 0, 0, 0.5);
            z-index: 25;
            pointer-events: none;
          }





          /* History entry: name keeps its room, status/buttons wrap below (v2.11.30) */
          .hist-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; width: 100%; }
          .hist-main { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1 1 170px; }
          .hist-text { min-width: 0; flex: 1; }
          .hist-name { font-weight: 600; font-size: 0.88rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .hist-when { font-size: 0.74rem; color: var(--ca-subtext); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .hist-meta { display: flex; align-items: center; gap: 8px; margin-left: auto; flex-shrink: 0; }

          .history-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-md);
            padding: 8px 12px;
            gap: 10px;
          }

          .ca-summary-box {
            margin-top: 4px;
            padding: 8px 12px;
            background: linear-gradient(135deg, rgba(168, 85, 247, 0.12), rgba(59, 130, 246, 0.10));
            border: 1px solid rgba(168, 85, 247, 0.28);
            border-radius: var(--ca-r-md);
            font-size: var(--ca-fs-xs);
          }

          .ca-summary-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 3px;
          }

          .ca-summary-badge {
            display: inline-flex;
            align-items: center;
            gap: 3px;
            font-weight: 600;
            color: var(--ca-purple);
            font-size: var(--ca-fs-xs);
          }

          .ca-summary-text {
            color: var(--ca-text);
            line-height: 1.35;
            font-style: italic;
          }

          .history-thumb-wrap {
            position: relative;
            width: 44px;
            height: 44px;
            border-radius: var(--ca-r-sm);
            overflow: hidden;
            cursor: pointer;
            border: 1.5px solid var(--ca-border);
            flex-shrink: 0;
            background: #000;
            transition: transform 0.15s ease, border-color 0.15s ease;
          }
          .history-thumb-wrap:hover {
            transform: scale(1.08);
            border-color: var(--ca-blue);
          }
          .history-thumb {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
          }
          .thumb-badge {
            position: absolute;
            bottom: 0;
            right: 0;
            background: rgba(0, 0, 0, 0.65);
            font-size: 0.6rem;
            padding: 1px 3px;
            border-radius: 4px 0 0 0;
            pointer-events: none;
          }
          .history-icon-circle {
            width: 44px;
            height: 44px;
            border-radius: var(--ca-r-sm);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--ca-fs-lg);
            background: var(--ca-surface-2);
            flex-shrink: 0;
          }
          .history-icon-circle.video { background: rgba(59, 130, 246, 0.18); color: var(--ca-blue-text, var(--ca-blue)); }
          .history-icon-circle.audio { background: rgba(16, 185, 129, 0.18); color: var(--ca-green-text, var(--ca-green)); }

          .history-badge {
            font-size: var(--ca-fs-xs);
            padding: 3px 8px;
            border-radius: var(--ca-r-sm);
            font-weight: 600;
          }
          .history-badge.connected { background: rgba(16, 185, 129, 0.18); color: var(--ca-green-text, var(--ca-green)); }
          .history-badge.missed { background: rgba(239, 68, 68, 0.18); color: var(--ca-red-text, var(--ca-red)); }
          .history-badge.rejected { background: rgba(245, 158, 11, 0.18); color: var(--ca-amber-text, var(--ca-amber)); }
          .history-badge.no_answer { background: var(--ca-surface-1); color: var(--ca-subtext); }
          .room-pill {
            display: inline-flex; align-items: center; gap: 4px; white-space: nowrap;
            padding: 2px 8px; border-radius: 999px; font-size: 0.68rem; font-weight: 600;
            background: rgba(168, 85, 247, 0.12); color: var(--ca-purple);
            border: 1px solid rgba(168, 85, 247, 0.3);
          }
          .room-pill.green { background: rgba(16, 185, 129, 0.14); color: var(--ca-green); border-color: rgba(16, 185, 129, 0.35); }
          .history-badge.quick_reply { background: rgba(59, 130, 246, 0.18); color: var(--ca-blue-text, var(--ca-blue)); }


          button {
            cursor: pointer;
            border: none;
            outline: none;
            border-radius: var(--ca-r-full);
            padding: 0 16px;
            min-height: 40px;
            font-size: var(--ca-fs-sm);
            font-weight: 600;
            font-family: inherit;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            transition: transform 0.12s ease, background-color 0.15s ease, opacity 0.2s, box-shadow 0.15s ease;
            -webkit-tap-highlight-color: transparent;
          }
          button ha-icon { --mdc-icon-size: 20px; display: inline-flex; pointer-events: none; }
          button:hover:not(:disabled) { filter: brightness(1.08); }
          button:focus-visible { box-shadow: var(--ca-focus); }
          /* Keyboard focus on rows and tiles that act as buttons (D10) */
          [role="button"]:focus-visible { outline: 2px solid var(--ca-primary-text, var(--ca-primary)); outline-offset: 2px; }
          button:active:not(:disabled) { transform: scale(0.96); }
          button:disabled { opacity: 0.45; cursor: default; }

          .btn-video { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); }
          .btn-audio { background: var(--ca-surface-2); color: var(--ca-text); }
          .btn-success { background: var(--ca-green); color: var(--ca-on-accent); }
          .btn-danger { background: var(--ca-red); color: var(--ca-on-accent); }

          .call-modal {
            text-align: center;
            padding: 32px 14px;
          }

          .pulse-ring ha-icon { --mdc-icon-size: 36px; color: var(--ca-primary-text, var(--primary-color)); }
          .pulse-ring.ring-active ha-icon { color: var(--ca-green); }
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

          .call-modal-title { font-size: var(--ca-fs-lg); font-weight: 700; margin-bottom: 6px; }
          .call-modal-caller { color: var(--ca-subtext); font-size: var(--ca-fs-md); margin-bottom: 24px; }
          .consent-buttons { display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; }

          .stage {
            position: relative;
            width: 100%;
            height: 390px;
            background: #000;
            border-radius: var(--ca-r-lg);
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
            border-radius: var(--ca-r-md);
            object-fit: cover;
            border: 2px solid rgba(255, 255, 255, 0.65);
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.6);
            background: #222;
            z-index: 5;
          }

          .call-peer {
            position: absolute;
            top: 12px;
            right: 12px;
            max-width: 45%;
            display: flex;
            align-items: center;
            gap: 8px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(10px);
            padding: 5px 12px;
            border-radius: var(--ca-r-lg);
            font-size: var(--ca-fs-xs);
            color: #fff;
            z-index: 6;
          }
          .call-peer-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .call-clock { font-variant-numeric: tabular-nums; opacity: 0.85; }
          .audio-avatar {
            position: absolute;
            inset: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            pointer-events: none;
          }
          .audio-avatar-circle {
            width: 112px;
            height: 112px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #fff;
            font-size: 2.4rem;
            font-weight: 600;
            box-shadow: 0 0 0 10px rgba(255, 255, 255, 0.06), 0 0 0 22px rgba(255, 255, 255, 0.03);
          }
          .ca-dev-box { display: flex; flex-direction: column; gap: 8px; background: var(--ca-surface-2); border: 1px solid var(--ca-border); border-radius: 12px; padding: 12px; }
          .ca-dev-row { display: grid; grid-template-columns: 22px 92px 1fr; align-items: center; gap: 8px; font-size: 0.85rem; font-weight: 600; }
          .ca-dev-row[hidden] { display: none; }
          .ca-ring-row { grid-template-columns: 22px 92px 1fr 40px; }
          .ca-ring-play { width: 40px; height: 40px; border-radius: 50%; border: 1px solid var(--ca-border); background: var(--card-background-color); color: var(--primary-text-color); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; padding: 0; }
          .ca-ring-play.playing { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); border-color: transparent; }
          .ca-ring-own { display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--ca-border); padding-top: 8px; }
          .ca-ring-own-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; font-size: 0.85rem; font-weight: 600; }
          .ca-ring-own-head small { font-weight: 400; color: var(--ca-subtext); }
          .ca-ring-list { display: flex; flex-direction: column; gap: 4px; }
          .ca-ring-item { display: grid; grid-template-columns: 1fr 40px 40px; align-items: center; gap: 6px; font-size: 0.85rem; }
          .ca-ring-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .ca-ring-item .ca-ring-del { color: var(--ca-red); }
          .ca-ring-empty { font-size: 0.78rem; color: var(--ca-subtext); }
          #btnRingUpload { align-self: flex-start; }
          .ca-dev-select { min-width: 0; width: 100%; min-height: 40px; padding: 6px 8px; border-radius: 10px; border: 1px solid var(--ca-border); background: var(--card-background-color); color: var(--primary-text-color); font: inherit; font-weight: 400; }
          .ca-dev-hint { font-size: 0.75rem; color: var(--ca-subtext); }
          .ca-dev-hint[hidden] { display: none; }
          .ca-dev-preview { display: flex; flex-direction: column; gap: 8px; align-items: center; }
          .ca-dev-preview video { width: 100%; max-width: 260px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 10px; background: #000; transform: scaleX(-1); }
          .ca-dev-preview video[hidden] { display: none; }
          .ca-dev-level { width: 100%; height: 8px; border-radius: 4px; background: var(--ca-border); overflow: hidden; }
          .ca-dev-level > div { width: 0%; height: 100%; background: var(--ca-green, #22c55e); transition: width 80ms linear; }
          .ca-dev-actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; }
          @media (max-width: 420px) { .ca-dev-row { grid-template-columns: 22px 1fr; } .ca-dev-row .ca-dev-select { grid-column: 1 / -1; } }
          .ca-dev-menu { position: absolute; left: 50%; bottom: 84px; transform: translateX(-50%); z-index: 12; width: min(320px, calc(100% - 24px)); max-height: calc(100% - 110px); overflow-y: auto; padding: 6px; border-radius: 14px; background: rgba(20, 20, 24, 0.94); backdrop-filter: blur(10px); color: #fff; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4); }
          .ca-dev-head { padding: 8px 10px 4px; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; opacity: 0.7; }
          .ca-dev-item { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 6px 10px; border: none; border-radius: 10px; background: transparent; color: inherit; font: inherit; font-size: 0.85rem; text-align: left; cursor: pointer; --mdc-icon-size: 18px; }
          .ca-dev-item:hover, .ca-dev-item:focus-visible { background: rgba(255, 255, 255, 0.12); outline: none; }
          .ca-dev-item.on { font-weight: 700; }
          .stage .ca-dev-item { justify-content: flex-start; }
          .ca-dev-item:not(.on) ha-icon { visibility: hidden; }
          @media (pointer: fine) { .ca-dev-item { min-height: 34px; } }
          .ca-dev-menu.more { -webkit-mask-image: linear-gradient(#000 calc(100% - 36px), transparent); mask-image: linear-gradient(#000 calc(100% - 36px), transparent); }
          .ca-dev-offer { pointer-events: auto; cursor: pointer; min-height: 40px; display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px; border: none; background: rgba(37, 99, 235, 0.92); color: #fff; font: inherit; font-size: 13px; font-weight: 600; --mdc-icon-size: 16px; }
          .ca-addr-src { color: var(--secondary-text-color); font-weight: 400; }
          .ca-addr-url { word-break: break-all; }
          .ca-addr-note { text-transform: none; letter-spacing: normal; display: inline-flex; align-items: center; gap: 4px; font-weight: 400; color: var(--secondary-text-color); --mdc-icon-size: 14px; }
          .ca-mute-tags {
            position: absolute;
            top: 48px;
            left: 50%;
            transform: translateX(-50%);
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 6px;
            z-index: 6;
            pointer-events: none;
            max-width: calc(100% - 24px);
          }
          .ca-mute-tag, .ca-speak-hint {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 12px;
            border-radius: 999px;
            border: none;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(6px);
            color: #ffffff;
            font: inherit;
            font-size: 13px;
            font-weight: 600;
            --mdc-icon-size: 16px;
          }
          .ca-mute-tag.self { background: rgba(220, 38, 38, 0.85); }
          .ca-mute-tag[hidden], .ca-tile-mute[hidden] { display: none !important; }
          .ca-speak-hint {
            pointer-events: auto;
            cursor: pointer;
            min-height: 40px;
            background: rgba(220, 38, 38, 0.95);
            animation: ca-speak-pulse 1.2s ease-in-out infinite;
          }
          @keyframes ca-speak-pulse { 50% { transform: scale(1.04); } }
          @media (prefers-reduced-motion: reduce) { .ca-speak-hint { animation: none; } }
          .ca-tile-mute { color: #f87171; margin-left: 6px; }
          .e2ee-tag {
            position: absolute;
            top: 12px;
            left: 12px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(10px);
            padding: 5px 12px;
            border-radius: var(--ca-r-lg);
            font-size: var(--ca-fs-xs);
            color: var(--ca-green);
            display: flex;
            align-items: center;
            gap: 6px;
            z-index: 6;
          }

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
            border-radius: var(--ca-r-sm);
            font-size: var(--ca-fs-xs);
            line-height: 1.25;
            max-width: fit-content;
          }

          .transcript-line.live { opacity: 0.75; font-style: italic; }
          .transcript-status {
            align-self: flex-start;
            background: rgba(0, 0, 0, 0.6);
            color: #e5e7eb;
            padding: 3px 8px;
            border-radius: var(--ca-r-full);
            font-size: 0.7rem;
          }
          .transcript-status.error, .transcript-status.unavailable { color: #fbbf24; }
          .transcript-status.muted { color: #9ca3af; }
          .transcript-line.me { color: #60a5fa; }
          .transcript-line.peer { color: #34d399; }
          .transcript-sender { font-weight: 700; margin-right: 4px; }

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
            box-sizing: border-box;
            max-width: calc(100% - 12px);
          }
          /* Seven buttons on a phone: tighter gaps, buttons shrink a bit
             instead of being cut off at the edges (v2.29.1) */
          .action-bar .circle-btn, .action-more .circle-btn { flex: 0 1 44px; min-width: 36px; height: auto; aspect-ratio: 1; }
          .action-bar .circle-btn[hidden], .action-more .circle-btn[hidden] { display: none; }
          .circle-btn.on { background: rgba(255, 255, 255, 0.3); }
          /* Second row above the bar (v2.30.0), may cover the picture */
          .action-more {
            position: absolute;
            bottom: 76px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(22, 22, 24, 0.88);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 30px;
            padding: 6px 12px;
            display: flex;
            gap: 12px;
            z-index: 10;
            box-sizing: border-box;
            max-width: calc(100% - 12px);
          }
          .action-more[hidden] { display: none; }
          .ca-facefx-tray {
            position: absolute;
            bottom: 76px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(15, 23, 42, 0.92);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 22px;
            padding: 6px 8px;
            display: flex;
            align-items: center;
            gap: 6px;
            z-index: 12;
            max-width: calc(100% - 16px);
            overflow-x: auto;
            scrollbar-width: none;
            box-sizing: border-box;
          }
          .ca-facefx-tray::-webkit-scrollbar { display: none; }
          .ca-facefx-tray[hidden] { display: none; }
          .ca-facefx-pill {
            flex: 0 0 auto;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 2px;
            min-width: 50px;
            min-height: 46px;
            padding: 4px 8px;
            border-radius: 14px;
            border: 1px solid transparent;
            background: rgba(255, 255, 255, 0.08);
            color: #fff;
            cursor: pointer;
            font: inherit;
          }
          .ca-facefx-pill span { font-size: 1.25rem; line-height: 1.1; }
          .ca-facefx-pill small { font-size: 0.65rem; color: #e2e8f0; }
          .ca-facefx-pill.on { background: var(--primary-color, #3b82f6); border-color: rgba(255,255,255,0.45); }
          .ca-facefx-close {
            flex: 0 0 auto;
            width: 34px; height: 34px;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.12);
            color: #fff;
            display: flex; align-items: center; justify-content: center;
            border: none; cursor: pointer; padding: 0;
          }
          @media (max-width: 480px) {
            .action-bar, .action-more { gap: 6px; padding: 6px 8px; }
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
            font-size: var(--ca-fs-lg);
          }

          .circle-btn.off { background: var(--ca-amber); color: black; }
          .circle-btn.chat-btn { position: relative; }
          .chat-contact-btn { position: relative; }
          .chat-badge {
            position: absolute;
            top: -3px;
            right: -3px;
            min-width: 18px;
            height: 18px;
            padding: 0 5px;
            box-sizing: border-box;
            border-radius: 9px;
            background: var(--ca-red);
            color: white;
            font-size: 11px;
            font-weight: 700;
            line-height: 18px;
            text-align: center;
            box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.6);
          }
          .circle-btn.hangup { background: var(--ca-red); }

          .chat-drawer {
            position: absolute;
            top: 0;
            right: 0;
            width: min(290px, 100%);
            box-sizing: border-box;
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

          .standalone-chat {
            position: relative;
            min-height: min(620px, 72vh);
            overflow: hidden;
            border-radius: var(--ca-radius);
            border: 1px solid var(--ca-border);
            background: var(--ca-bg);
          }
          .standalone-chat .chat-drawer {
            position: relative;
            top: 0;
            width: 100%;
            height: min(620px, 72vh);
            transform: none;
            border: 0;
          }

          .chat-top {
            padding: 12px 16px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-weight: 600;
            font-size: var(--ca-fs-sm);
          }

          .chat-top.compact { justify-content: flex-start; gap: 6px; padding: 6px 10px 6px 4px; }
          .chat-top.compact .chat-back { background: none; color: white; min-width: 40px; min-height: 40px; padding: 0; border-radius: 50%; }
          .chat-top-title { min-width: 0; display: flex; flex-direction: column; }
          .chat-top-name { font-size: var(--ca-fs-md); font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .chat-top-sub { font-size: var(--ca-fs-xs); font-weight: 500; color: var(--ca-green); display: flex; align-items: center; gap: 3px; }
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
            border-radius: var(--ca-r-md);
            font-size: var(--ca-fs-sm);
          }

          .chat-bubble.outgoing {
            background: var(--ca-primary-fill, var(--ca-primary));
            align-self: flex-end;
            color: white;
          }

          .chat-bubble.incoming {
            background: rgba(255, 255, 255, 0.12);
            align-self: flex-start;
            color: var(--ca-text);
          }

          .chat-sender { font-size: 0.7rem; opacity: 0.7; margin-bottom: 3px; }
          .ca-msg-badge {
            display: inline-flex;
            align-items: center;
            gap: 3px;
            padding: 1px 6px;
            border-radius: var(--ca-r-full);
            font-size: 0.65rem;
            font-weight: 600;
            margin-right: 4px;
            vertical-align: middle;
          }
          .ca-badge-telegram {
            background: rgba(14, 165, 233, 0.22);
            color: var(--ca-sky);
            border: 1px solid rgba(14, 165, 233, 0.35);
          }
          .ca-badge-whatsapp {
            background: rgba(37, 211, 102, 0.22);
            color: #25D366;
            border: 1px solid rgba(37, 211, 102, 0.35);
          }
          .ca-badge-signal {
            background: rgba(58, 118, 240, 0.22);
            color: var(--ca-blue);
            border: 1px solid rgba(58, 118, 240, 0.35);
          }
          .ca-badge-system {
            background: rgba(234, 179, 8, 0.22);
            color: var(--ca-amber);
            border: 1px solid rgba(234, 179, 8, 0.35);
          }
          .chat-img { width: 100%; border-radius: var(--ca-r-sm); margin-top: 4px; cursor: zoom-in; display: block; }
          .chat-video { width: 100%; max-height: 260px; border-radius: var(--ca-r-sm); margin-top: 4px; display: block; background: #000; }
          .chat-audio { width: 100%; min-width: 200px; height: 40px; margin-top: 4px; display: block; }
          .chat-media-meta { font-size: 0.78rem; opacity: 0.85; margin-top: 2px; }
          .chat-media-note { font-size: 0.82rem; font-style: italic; opacity: 0.8; margin-top: 4px; }
          .chat-dl { display: inline-block; font-size: 0.78rem; margin-top: 4px; color: inherit; opacity: 0.85; }
          /* WhatsApp-style input row (v2.50.3) */
          .chat-bottom.wa { gap: 6px; padding: 8px; }
          .chat-bottom .chat-round {
            flex: 0 0 auto; width: 42px; height: 42px; min-width: 42px; min-height: 42px; padding: 0;
            border-radius: 999px; border: none; display: inline-flex; align-items: center; justify-content: center; gap: 4px; cursor: pointer;
          }
          .chat-bottom .chat-round.ghost { background: rgba(255, 255, 255, 0.1); color: white; }
          .chat-bottom .chat-round.main { background: var(--ca-green, #22c55e); color: white; }
          .chat-bottom .chat-round.main.rec { background: var(--error-color, #ef4444); width: auto; padding: 0 12px; }
          .chat-bottom .chat-round ha-icon { --mdc-icon-size: 22px; }
          .chat-bottom.wa.has-text:not(.recording) #btnVoice,
          .chat-bottom.wa:not(.has-text) #btnSend,
          .chat-bottom.wa.recording #btnSend { display: none; }
          .chat-field {
            flex: 1; min-width: 0; display: flex; align-items: center;
            background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 999px;
            padding-right: 4px;
          }
          .chat-field:focus-within { border-color: var(--primary-color, #3b82f6); }
          .chat-bottom .chat-field input[type="text"] { background: none; border: none; border-radius: 999px; padding: 7px 4px 7px 14px; }
          .chat-bottom .chat-field-btn {
            flex: 0 0 auto; background: none; border: none; color: rgba(255, 255, 255, 0.75);
            min-width: 36px; min-height: 36px; padding: 0; border-radius: 50%; cursor: pointer;
          }
          .chat-bottom .chat-field-btn[hidden] { display: none; }
          .chat-bottom .chat-field-btn.rec { color: var(--error-color, #ef4444); }
          .chat-plus-menu {
            display: flex; flex-direction: column; gap: 2px; margin: 0 8px 6px; padding: 6px;
            border-radius: 14px; background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14);
          }
          .chat-plus-menu[hidden] { display: none; }
          .chat-plus-menu button {
            display: flex; align-items: center; justify-content: flex-start; gap: 12px; min-height: 44px; padding: 0 12px; border: none; border-radius: 10px;
            background: none; color: white; font-size: var(--ca-fs-sm); text-align: left; cursor: pointer;
          }
          .chat-plus-menu button:hover { background: rgba(255, 255, 255, 0.08); }
          .chat-plus-menu ha-icon { color: var(--ca-primary, var(--primary-color)); }
          #btnVoice .rec-clock { font-size: 0.8rem; font-variant-numeric: tabular-nums; }
          .chat-img:focus-visible { outline: 2px solid var(--ca-primary); outline-offset: 2px; }
          .chat-failed { margin-top: 4px; font-size: var(--ca-fs-xs); color: var(--error-color, #f87171); }

          .chat-bottom {
            padding: 10px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            display: flex;
            gap: 8px;
            align-items: center;
          }

          .chat-bottom input[type="text"] {
            flex: 1;
            min-width: 0;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: var(--ca-r-lg);
            padding: 7px 12px;
            min-height: 40px;
            box-sizing: border-box;
            color: white;
            outline: none;
            font-size: var(--ca-fs-sm);
          }

          .chat-empty {
            margin: auto;
            padding: 16px;
            text-align: center;
            font-size: var(--ca-fs-sm);
            color: rgba(255, 255, 255, 0.55);
          }

          .chat-bottom input[type="text"]:focus {
            border-color: var(--primary-color, #3b82f6);
          }

          /* Touch targets in the call chat (v2.11.27) */
          .chat-top button,
          .chat-bottom button {
            min-width: 40px;
            min-height: 40px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
          }

          /* iOS zooms into inputs below 16px */
          @media (pointer: coarse) {
            .chat-bottom input[type="text"] { font-size: 16px; }
          }

          /* Multi-Party Conference Grid Layout */
          .conference-stage {
            position: relative;
            width: 100%;
            height: 560px;
            background: #0d0f12;
            border-radius: var(--ca-radius);
            overflow: hidden;
            display: flex;
            flex-direction: column;
          }
          .conference-grid {
            flex: 1;
            display: grid;
            gap: 8px;
            padding: 8px;
            box-sizing: border-box;
            width: 100%;
            height: 100%;
            /* Room for the lock tag on top and the action bar below */
            padding: 44px 8px 84px;
          }
          .conference-grid.count-1 {
            grid-template-columns: 1fr;
            grid-template-rows: 1fr;
          }
          .conference-grid.count-2 {
            grid-template-columns: 1fr 1fr;
            grid-template-rows: 1fr;
          }
          @media (max-width: 600px) {
            .conference-grid.count-2 {
              grid-template-columns: 1fr;
              grid-template-rows: 1fr 1fr;
            }
          }
          .conference-grid.count-3,
          .conference-grid.count-4 {
            grid-template-columns: 1fr 1fr;
            grid-template-rows: 1fr 1fr;
          }
          .conference-grid.count-5,
          .conference-grid.count-6 {
            grid-template-columns: 1fr 1fr 1fr;
            grid-template-rows: 1fr 1fr;
          }
          .conf-tile {
            position: relative;
            background: #14171c;
            border-radius: var(--ca-r-md);
            overflow: hidden;
            border: 1.5px solid rgba(255, 255, 255, 0.08);
            display: flex;
            align-items: center;
            justify-content: center;
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
          }
          /* The own tile is a normal grid tile, not the 1:1 call's
             corner preview (v2.11.44) */
          .conf-local-tile #localVideo {
            position: absolute;
            inset: 0;
            width: 100%;
            height: 100%;
            border: none;
            border-radius: 0;
            box-shadow: none;
          }
          .conf-diag {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            max-width: 85%;
            text-align: center;
            font-size: 11px;
            line-height: 1.35;
            white-space: pre-line;
            word-break: break-word;
            color: rgba(255, 255, 255, 0.8);
            background: rgba(0, 0, 0, 0.45);
            padding: 6px 8px;
            border-radius: 8px;
            pointer-events: none;
          }
          .conf-video {
            /* Absolute: Safari does not resolve 100% height inside grid tiles */
            position: absolute;
            inset: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
            background: #14171c;
          }
          .circle-btn.tx-on {
            background: var(--ca-primary-fill, var(--primary-color));
            color: var(--text-primary-color, #fff);
          }
          .tx-log-btn {
            position: absolute;
            top: 52px;
            right: 12px;
            z-index: 8;
            display: inline-flex;
            align-items: center;
            gap: 5px;
            min-height: 32px;
            padding: 0 12px;
            border-radius: var(--ca-r-full, 999px);
            border: 1px solid rgba(255, 255, 255, 0.25);
            background: rgba(0, 0, 0, 0.65);
            color: #fff;
            font-size: 0.8rem;
            font-weight: 600;
            cursor: pointer;
          }
          .tx-log-btn ha-icon { --mdc-icon-size: 16px; }
          .tx-rec-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ca-red); animation: tx-rec 1.6s ease-in-out infinite; }
          @keyframes tx-rec { 50% { opacity: 0.35; } }

          .tx-consent {
            position: absolute;
            left: 50%;
            top: 50%;
            transform: translate(-50%, -50%);
            z-index: 20;
            width: min(92%, 420px);
            box-sizing: border-box;
            background: rgba(20, 22, 28, 0.94);
            color: #fff;
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 16px;
            padding: 14px 16px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
            font-size: 0.9rem;
            line-height: 1.4;
          }
          .tx-consent-text { display: flex; gap: 10px; align-items: flex-start; }
          .tx-consent-actions {
            display: flex;
            justify-content: flex-end;
            gap: 10px;
            margin-top: 12px;
          }
          .tx-consent-actions button {
            min-height: 44px;
            padding: 0 18px;
            border-radius: 22px;
            border: none;
            font: inherit;
            font-weight: 600;
            cursor: pointer;
          }
          .tx-no { background: rgba(255, 255, 255, 0.12); color: #fff; }
          .tx-yes { background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); }
          .ca-unmute {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            z-index: 5;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            min-height: 44px;
            padding: 8px 16px;
            border: none;
            border-radius: 22px;
            background: rgba(0, 0, 0, 0.7);
            color: #fff;
            font: inherit;
            cursor: pointer;
          }
          .conf-tile-badge {
            position: absolute;
            bottom: 8px;
            left: 8px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(6px);
            color: #ffffff;
            font-size: var(--ca-fs-xs);
            font-weight: 600;
            padding: 3px 8px;
            border-radius: var(--ca-r-sm);
            border: 1px solid rgba(255, 255, 255, 0.12);
            pointer-events: none;
            z-index: 2;
          }
          .conf-tile-audio {
            position: absolute;
            bottom: 8px;
            right: 8px;
            display: flex;
            align-items: center;
            gap: 4px;
            padding: 2px 6px;
            border-radius: 14px;
            background: rgba(0, 0, 0, 0.65);
            backdrop-filter: blur(6px);
            border: 1px solid rgba(255, 255, 255, 0.14);
            z-index: 3;
          }
          .conf-tile-vol-btn {
            background: none;
            border: none;
            color: #fff;
            padding: 2px;
            cursor: pointer;
            display: flex;
            align-items: center;
            --mdc-icon-size: 16px;
          }
          .conf-tile-slider {
            width: 54px;
            accent-color: var(--ca-accent, #3b82f6);
            cursor: pointer;
          }
          @keyframes pulse-green-border {
            0% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.6); }
            70% { box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
            100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
          }

          /* ---------- Home layout v2.11.51 (WashData-style tabs) ---------- */
          .dnd-label { display: none; }
          .ca-tabs {
            display: flex;
            gap: 2px;
            margin: 0 -18px 14px;
            padding: 0 14px;
            border-bottom: 1px solid var(--ca-border);
            overflow-x: auto;
            scrollbar-width: none;
          }
          .ca-tabs::-webkit-scrollbar { display: none; }
          .ca-tab {
            flex: 0 0 auto;
            background: none;
            border-radius: 0;
            min-height: 42px;
            padding: 0 12px;
            color: var(--ca-subtext);
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            border-bottom: 2px solid transparent;
            white-space: nowrap;
          }
          .ca-tab ha-icon { --mdc-icon-size: 18px; }
          .ca-tab:hover:not(:disabled) { color: var(--ca-text); filter: none; }
          .ca-tab.active { color: var(--ca-primary-text, var(--ca-primary)); border-bottom-color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-tab-icon { margin-left: auto; padding: 0 10px; }
          .tab-count { display: none; }
          @container (max-width: 430px) {
            .ca-tabs { flex-wrap: nowrap; overflow-x: auto; gap: 0; margin: 0 -18px 14px; padding: 0 6px; }
            .ca-tab { position: relative; flex: 1 1 0; min-width: 34px; min-height: 44px; padding: 0; }
            .ca-tab-icon { margin-left: 0; }
            .ca-tab .tab-label {
              position: absolute;
              width: 1px;
              height: 1px;
              padding: 0;
              overflow: hidden;
              clip-path: inset(50%);
              white-space: nowrap;
            }
            .tab-count:not(:empty) {
              display: block;
              position: absolute;
              top: 2px;
              left: calc(50% + 7px);
              min-width: 14px;
              padding: 1px 3px;
              border-radius: 9px;
              background: var(--ca-red);
              color: var(--ca-on-accent);
              font-size: 0.6rem;
              line-height: 1.2;
              letter-spacing: 0;
            }
          }
          .ca-pane { display: flex; flex-direction: column; gap: 10px; }
          .ca-section-title {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 8px 2px -2px;
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: var(--ca-subtext);
          }
          .ca-link {
            background: none;
            min-height: 28px;
            padding: 0 4px;
            color: var(--ca-primary-text, var(--ca-primary));
            font-size: 0.72rem;
            letter-spacing: 0.04em;
            text-transform: none;
          }
          .ca-quick { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
          @container (max-width: 380px) {
            /* Smaller icons instead of none on phones (v2.58.5) */
            .card-box .ca-quick { gap: 8px; }
            .card-box .ca-quick-tile { grid-template-columns: 1fr; row-gap: 2px; padding: 10px 12px; align-items: start; align-content: start; }
            .card-box .ca-quick-icon { grid-row: auto; width: 32px; height: 32px; border-radius: 10px; margin-bottom: 4px; --mdc-icon-size: 20px; }
            #cardTitle { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
            .ca-title-stack { flex-direction: column; align-items: flex-start; gap: 2px; }
            .ca-version { padding: 0; background: none; font-size: 0.68rem; }
            .header { flex-wrap: nowrap; }
            .logo-wrap { font-size: var(--ca-fs-md); }
            .header-actions { flex-wrap: nowrap; }
            .station-badge { max-width: 140px; overflow: hidden; text-overflow: ellipsis; }
          }
          .ca-quick-tile {
            display: grid;
            grid-template-columns: 40px 1fr;
            grid-template-rows: auto auto;
            column-gap: 10px;
            align-items: center;
            justify-content: stretch;
            text-align: left;
            padding: 12px;
            min-height: 64px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            color: var(--ca-text);
          }
          .ca-quick-icon {
            grid-row: span 2;
            width: 40px;
            height: 40px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: color-mix(in srgb, var(--ca-primary) 18%, transparent);
            color: var(--ca-primary-text, var(--ca-primary));
          }
          .ca-quick-tile.conf .ca-quick-icon { background: color-mix(in srgb, var(--ca-green) 18%, transparent); color: var(--ca-green); }
          .ca-quick-tile.live { border-color: var(--ca-green); animation: pulse-green-border 2s infinite; }
          .ca-quick-title { font-size: 0.88rem; font-weight: 700; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .ca-quick-sub { font-size: 0.72rem; font-weight: 500; line-height: 1.3; color: var(--ca-subtext); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
          .ca-list { display: flex; flex-direction: column; gap: 8px; }
          .ca-automation-group { display: flex; flex-direction: column; gap: 8px; }
          .ca-automation-heading {
            display: flex;
            align-items: center;
            gap: 7px;
            margin: 14px 2px 0;
            color: var(--ca-text);
            font-size: 0.82rem;
            font-weight: 700;
          }
          .ca-automation-heading ha-icon { --mdc-icon-size: 17px; color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-automation-row { align-items: flex-start; flex-wrap: wrap; }
          .ca-automation-row .ca-row-main { min-width: min(250px, 100%); }
          .ca-automation-state {
            width: 9px;
            height: 9px;
            margin-top: 7px;
            border-radius: 50%;
            background: var(--ca-red);
            box-shadow: 0 0 0 4px color-mix(in srgb, var(--ca-red) 12%, transparent);
            flex-shrink: 0;
          }
          .ca-automation-state.on {
            background: var(--ca-green);
            box-shadow: 0 0 0 4px color-mix(in srgb, var(--ca-green) 12%, transparent);
          }
          .ca-automation-badges { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 5px; }
          .ca-automation-badge {
            display: inline-flex;
            align-items: center;
            min-height: 19px;
            padding: 1px 7px;
            border-radius: 999px;
            background: color-mix(in srgb, var(--ca-primary) 12%, transparent);
            color: var(--ca-primary-text, var(--ca-primary));
            font-size: 0.65rem;
            font-weight: 700;
          }
          .ca-automation-badge.off { background: var(--ca-surface-2); color: var(--ca-subtext); }
          .ca-automation-actions { display: flex; gap: 6px; margin-left: auto; flex-wrap: wrap; justify-content: flex-end; }
          .ca-automation-actions button, .ca-automation-actions a { min-height: 34px; padding: 0 10px; border-radius: 10px; font-size: 0.72rem; text-decoration: none; }
          .ca-automation-actions .edit {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: var(--ca-primary-fill, var(--ca-primary));
            color: var(--ca-on-accent);
            font-weight: 700;
          }
          .ca-automation-actions .ghost { background: var(--ca-surface-2); color: var(--ca-text); }
          .ca-automation-actions .danger { background: color-mix(in srgb, var(--ca-red) 14%, transparent); color: var(--ca-red); }
          .ca-automation-starters {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 8px;
          }
          .ca-automation-starter {
            display: grid;
            grid-template-columns: 34px 1fr;
            align-items: center;
            min-height: 58px;
            padding: 9px 11px;
            text-align: left;
            border: 1px solid var(--ca-border);
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            color: var(--ca-text);
          }
          .ca-automation-starter > ha-icon { grid-row: span 2; --mdc-icon-size: 21px; color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-automation-starter strong { font-size: 0.8rem; line-height: 1.25; }
          .ca-automation-starter small { margin-top: 2px; font-size: 0.69rem; line-height: 1.3; color: var(--ca-subtext); font-weight: 500; }
          .ca-automation-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
          .ca-automation-foot a { color: var(--ca-primary-text, var(--ca-primary)); font-size: 0.76rem; font-weight: 700; }
          @container (max-width: 520px) {
            .ca-automation-actions { width: 100%; margin-left: 21px; justify-content: flex-start; }
            .ca-automation-actions a { flex: 1; }
          }
          .ca-row {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 8px 8px 8px 14px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
          }
          .ca-row.room { border-color: rgba(168, 85, 247, 0.4); }
          .ca-row-main { flex: 1; min-width: 0; }
          .ca-row-name { font-weight: 600; font-size: 0.92rem; display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ca-row-sub { font-size: 0.74rem; color: var(--ca-subtext); margin-top: 1px; }
          .ca-row-actions { display: flex; gap: 6px; flex-shrink: 0; }
          .ca-row-more { display: none; }
          @container (max-width: 520px) {
            .ca-row-actions.collapsible > .ca-row-more { display: inline-flex; align-items: center; justify-content: center; order: 99; }
            .ca-row-actions.collapsible:not(.open) > :not(.ca-row-more) { display: none; }
            .ca-row:has(.ca-row-actions.open) { flex-wrap: wrap; }
            .ca-row-actions.open { flex-basis: 100%; justify-content: flex-end; flex-wrap: wrap; padding-top: 4px; }
          }
          .ca-icon-btn {
            width: 42px;
            height: 42px;
            min-height: 42px;
            padding: 0;
            border-radius: 50%;
            background: var(--ca-surface-2);
            color: var(--ca-text);
          }
          .ca-icon-btn.primary { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--ca-on-accent); }
          .ca-icon-btn.ghost { background: none; color: var(--ca-subtext); width: 36px; height: 36px; min-height: 36px; }
          .ca-icon-btn.ghost:hover:not(:disabled) { background: var(--ca-surface-2); color: var(--ca-text); }
          .ca-empty {
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 6px;
            padding: 28px 12px;
            text-align: center;
            color: var(--ca-subtext);
            font-size: 0.85rem;
          }
          .ca-empty ha-icon { --mdc-icon-size: 32px; opacity: 0.6; }
          .ca-empty small { font-size: 0.74rem; color: var(--ca-subtext); }
          .ca-note {
            display: flex;
            gap: 10px;
            align-items: flex-start;
            padding: 10px 12px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            font-size: 0.78rem;
            line-height: 1.4;
            color: var(--ca-subtext);
          }
          .ca-note ha-icon { --mdc-icon-size: 18px; flex-shrink: 0; color: var(--ca-primary-text, var(--ca-primary)); }
          .ca-note.warn { background: color-mix(in srgb, var(--ca-amber) 14%, transparent); color: var(--ca-text); }
          .ca-note.warn ha-icon { color: var(--ca-amber); }
          /* Chat extras (v2.50.0) */
          .chat-bubble { position: relative; }
          .chat-react-btn {
            position: absolute; top: 4px; width: 30px; height: 30px; min-width: 30px; padding: 0;
            border-radius: 50%; border: 1px solid var(--ca-border); background: var(--ca-surface, var(--card-background-color));
            color: var(--ca-muted); display: inline-flex; align-items: center; justify-content: center;
            opacity: 0; transition: opacity .15s; cursor: pointer;
          }
          .chat-react-btn ha-icon { --mdc-icon-size: 17px; }
          .chat-bubble.outgoing .chat-react-btn { left: -36px; }
          .chat-bubble.incoming .chat-react-btn { right: -36px; }
          .chat-bubble:hover .chat-react-btn, .chat-react-btn:focus-visible { opacity: 1; }
          @media (hover: none) { .chat-react-btn { opacity: .55; } }
          .chat-reactions { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
          .chat-reaction {
            border: 1px solid var(--ca-border); background: var(--ca-surface, var(--card-background-color));
            border-radius: 999px; padding: 1px 7px; font-size: .85rem; line-height: 1.4; cursor: pointer; color: var(--ca-text);
          }
          .chat-reaction span { font-size: .72rem; color: var(--ca-muted); }
          .chat-reaction.mine { border-color: var(--ca-primary-text, var(--ca-primary)); background: color-mix(in srgb, var(--ca-primary) 14%, transparent); }
          .chat-menu {
            flex-shrink: 0; width: min(280px, 92%); margin: -2px 0 8px; border-radius: 16px; overflow: hidden;
            background: var(--ca-surface, var(--card-background-color, #1f2128)); border: 1px solid var(--ca-border, rgba(255,255,255,.14));
            box-shadow: 0 8px 24px rgba(0,0,0,.35); color: var(--ca-text, white);
          }
          .chat-menu.outgoing { margin-left: auto; }
          .chat-menu-reacts { display: flex; justify-content: space-between; padding: 6px 8px; border-bottom: 1px solid var(--ca-border, rgba(255,255,255,.14)); }
          .chat-menu-reacts button { font-size: 1.35rem; min-width: 38px; min-height: 40px; border: none; background: none; border-radius: 50%; cursor: pointer; padding: 0; }
          .chat-menu-reacts button.mine, .chat-menu-reacts button:hover { background: color-mix(in srgb, var(--ca-primary, #3b82f6) 18%, transparent); }
          .chat-menu-acts { display: flex; flex-direction: column; padding: 4px; }
          .chat-menu-acts button {
            display: flex; align-items: center; justify-content: flex-start; gap: 12px; min-height: 44px; padding: 0 12px;
            border: none; background: none; color: inherit; border-radius: 10px; font-size: .92rem; text-align: left; cursor: pointer;
          }
          .chat-menu-acts button:hover, .chat-menu-acts button:focus-visible { background: rgba(127,127,127,.15); }
          .chat-menu-acts button.danger { color: var(--error-color, #ef4444); }
          .chat-menu-acts ha-icon { --mdc-icon-size: 20px; opacity: .85; }
          .chat-bubble { -webkit-touch-callout: none; }
          .chat-bubble .chat-text { -webkit-user-select: text; user-select: text; }
          .chat-bubble.flash { animation: ca-flash 1.2s ease; }
          @keyframes ca-flash { 0%, 100% { box-shadow: none; } 30% { box-shadow: 0 0 0 3px var(--ca-primary, #3b82f6); } }
          .chat-quote {
            display: flex; flex-direction: column; gap: 1px; margin: 4px 0; padding: 4px 8px; border-left: 3px solid var(--ca-primary, #3b82f6);
            border-radius: 6px; background: rgba(0,0,0,.18); font-size: .8rem; cursor: pointer; max-width: 100%;
          }
          .chat-quote b { color: var(--ca-primary, #60a5fa); font-weight: 600; }
          .chat-bubble.outgoing .chat-quote { border-left-color: rgba(255,255,255,.8); background: rgba(0,0,0,.2); }
          .chat-bubble.outgoing .chat-quote b { color: inherit; }
          .chat-quote span { opacity: .85; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
          .chat-deleted { font-style: italic; opacity: .7; display: flex; align-items: center; gap: 4px; }
          .chat-pinned {
            position: sticky; top: -12px; z-index: 3; margin: -12px -12px 4px; padding: 8px 14px; display: flex; align-items: center; gap: 8px;
            background: rgba(30, 32, 38, 0.97); border-bottom: 1px solid rgba(255,255,255,.1); font-size: .82rem; cursor: pointer; flex-shrink: 0;
          }
          .chat-pinned span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .chat-pinned ha-icon { color: var(--ca-primary, #60a5fa); }
          .chat-fwd { font-size: .72rem; font-style: italic; opacity: .7; display: flex; align-items: center; gap: 3px; }
          .chat-reply-bar {
            display: flex; align-items: center; gap: 8px; margin: 0 8px; padding: 6px 6px 6px 10px; border-left: 3px solid var(--ca-primary, #3b82f6);
            border-radius: 10px; background: rgba(255,255,255,.08); color: white;
          }
          .chat-reply-bar[hidden] { display: none; }
          .chat-reply-text { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: .8rem; }
          .chat-reply-text b { color: var(--ca-primary, #60a5fa); }
          .chat-reply-text span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; opacity: .85; }
          .chat-reply-bar button { background: none; border: none; color: inherit; min-width: 36px; min-height: 36px; border-radius: 50%; cursor: pointer; }
          .chat-react-bar {
            display: flex; gap: 2px; padding: 4px 6px; margin: -2px 0 6px; width: max-content; max-width: 100%;
            border-radius: 999px; background: var(--ca-surface, var(--card-background-color)); border: 1px solid var(--ca-border);
            box-shadow: 0 4px 14px rgba(0,0,0,.25);
          }
          .chat-react-bar.outgoing { margin-left: auto; }
          .chat-react-bar button {
            font-size: 1.35rem; min-width: 40px; min-height: 40px; border: none; background: none; border-radius: 50%; cursor: pointer; padding: 0;
          }
          .chat-react-bar button:hover, .chat-react-bar button.mine { background: color-mix(in srgb, var(--ca-primary) 18%, transparent); }
          .chat-via { --mdc-icon-size: 13px; opacity: .7; vertical-align: -1px; }
          .chat-activity { min-height: 0; padding: 0 12px; font-size: .78rem; color: var(--ca-muted); }
          .chat-activity:not(:empty) { padding: 3px 12px; }
          .chat-activity-item { display: inline-flex; align-items: center; gap: 4px; margin-right: 10px; }
          .chat-activity-item.speaking { color: var(--ca-green, var(--ca-primary)); }
          .chat-dots { display: inline-flex; gap: 2px; margin-left: 2px; }
          .chat-dots i { width: 4px; height: 4px; border-radius: 50%; background: currentColor; animation: ca-dot 1.2s infinite ease-in-out; }
          .chat-dots i:nth-child(2) { animation-delay: .2s; }
          .chat-dots i:nth-child(3) { animation-delay: .4s; }
          @keyframes ca-dot { 0%, 80%, 100% { opacity: .25; transform: translateY(0); } 40% { opacity: 1; transform: translateY(-2px); } }
          @media (prefers-reduced-motion: reduce) { .chat-dots i { animation: none; } }
          .chat-emoji-panel {
            display: grid; grid-template-columns: repeat(auto-fill, minmax(38px, 1fr)); gap: 2px;
            max-height: 168px; overflow-y: auto; padding: 6px 8px; border-top: 1px solid var(--ca-border);
          }
          .chat-emoji-panel[hidden] { display: none; }
          .chat-emoji-panel button { font-size: 1.3rem; min-height: 40px; border: none; background: none; border-radius: 8px; cursor: pointer; padding: 0; }
          .chat-emoji-panel button:hover { background: color-mix(in srgb, var(--ca-primary) 14%, transparent); }
          #btnDictate.rec { color: var(--ca-red); }
          .ca-note.subtle { background: transparent; border: 1px dashed var(--ca-border, var(--divider-color)); color: var(--ca-muted); font-size: 0.82rem; }
          .ca-note.subtle ha-icon { color: var(--ca-muted); }
          .ca-note.error { background: color-mix(in srgb, var(--ca-red) 14%, transparent); color: var(--ca-text); }
          .ca-note.error ha-icon { color: var(--ca-red); }
          /* Version notice between partners (v2.49.0) */
          .ca-ver-chip {
            display: inline-flex; align-items: center; gap: 2px;
            font-size: 0.65rem; font-weight: 600; line-height: 1;
            padding: 2px 5px; border-radius: var(--ca-r-sm);
            color: var(--ca-subtext); border: 1px solid color-mix(in srgb, var(--ca-muted) 40%, transparent);
            vertical-align: middle; cursor: help; white-space: nowrap;
          }
          .ca-ver-chip ha-icon { --mdc-icon-size: 12px; }
          .ca-ver-chip.warn { color: var(--ca-amber); border-color: color-mix(in srgb, var(--ca-amber) 50%, transparent); }
          .ca-ver-chip.critical { color: var(--ca-red); border-color: var(--ca-red); background: color-mix(in srgb, var(--ca-red) 12%, transparent); }
          .ca-row-sub.ca-ver-crit { color: var(--ca-red); }
          .ca-tx-item {
            padding: 10px 8px 10px 12px;
            border-radius: var(--ca-r-md);
            background: var(--ca-surface-1);
            border: 1px solid var(--ca-border);
            border-left: 3px solid var(--ca-primary);
            cursor: pointer;
          }
          .ca-tx-item:hover { background: var(--ca-surface-2); }
          .ca-tx-item:focus-visible { outline: none; box-shadow: var(--ca-focus); }
          .ca-tx-head { display: flex; align-items: center; gap: 10px; }
          .ca-tx-icon { color: var(--ca-primary-text, var(--ca-primary)); display: inline-flex; }
          .ca-tx-titles { flex: 1; min-width: 0; }
          .ca-tx-title { font-weight: 600; font-size: 0.9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ca-tx-meta { font-size: 0.72rem; color: var(--ca-subtext); margin-top: 1px; }
          .ca-tx-preview {
            margin: 6px 4px 0 30px;
            font-size: 0.78rem;
            line-height: 1.4;
            color: var(--ca-subtext);
            display: flex;
            flex-direction: column;
            gap: 2px;
          }
          .ca-tx-preview > div { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ca-tx-preview b { color: var(--ca-text); font-weight: 600; }
          .ca-tag { font-size: 0.66rem; font-weight: 700; padding: 1px 6px; border-radius: 6px; background: var(--ca-surface-3); color: var(--ca-subtext); vertical-align: middle; }
          .ca-search {
            width: 100%;
            box-sizing: border-box;
            min-height: 40px;
            padding: 0 14px;
            border-radius: var(--ca-r-full);
            border: 1px solid var(--ca-border);
            background: var(--ca-surface-1);
            color: var(--ca-text);
            font: inherit;
            font-size: 0.85rem;
          }
          .ca-search:focus { outline: none; box-shadow: var(--ca-focus); }
          .ca-set-group { border-radius: var(--ca-r-md); background: var(--ca-surface-1); border: 1px solid var(--ca-border); overflow: hidden; }
          .ca-set-row { display: flex; align-items: center; gap: 12px; padding: 10px 12px; min-height: 44px; }
          .ca-set-row + .ca-set-row { border-top: 1px solid var(--ca-border); }
          .ca-set-row > ha-icon { color: var(--ca-subtext); --mdc-icon-size: 20px; flex-shrink: 0; }
          .ca-set-text { flex: 1; min-width: 0; font-size: 0.88rem; font-weight: 600; }
          .ca-set-text small { display: block; font-weight: 400; font-size: 0.74rem; color: var(--ca-subtext); margin-top: 1px; overflow-wrap: anywhere; }
          .ca-set-text small.mono { font-family: monospace; }
          /* Statistics tab (v2.22.0) */
          .st-toolbar { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; margin-bottom: 12px; }
          .st-segs { display: inline-flex; background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: 999px; padding: 2px; }
          .st-seg { border: none; background: none; color: var(--ca-subtext); font: inherit; font-size: 0.8rem; font-weight: 600; padding: 6px 12px; min-height: 32px; border-radius: 999px; cursor: pointer; }
          .st-seg.on { background: var(--ca-primary-fill, var(--ca-primary)); color: var(--text-primary-color, #fff); }
          .st-seg:focus-visible, .st-call:focus-visible { outline: 2px solid var(--ca-primary); outline-offset: 2px; }
          .st-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 4px; }
          .st-kpi { background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); padding: 10px 12px; min-width: 0; }
          .st-kpi ha-icon { --mdc-icon-size: 18px; color: var(--ca-primary-text, var(--ca-primary)); }
          .st-kpi-val { font-size: 1.25rem; font-weight: 700; margin-top: 2px; }
          .st-kpi-label { font-size: 0.74rem; color: var(--ca-subtext); }
          .st-delta { font-weight: 700; }
          .st-delta.up { color: var(--ca-green); }
          .st-delta.down { color: var(--ca-red); }
          .st-list { display: flex; flex-direction: column; gap: 6px; }
          .st-prow { display: flex; align-items: center; gap: 10px; padding: 8px 10px; background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); }
          .st-rank { width: 22px; text-align: center; font-weight: 700; color: var(--ca-subtext); flex-shrink: 0; }
          .st-pmain { flex: 1; min-width: 0; }
          .st-pname { font-weight: 600; font-size: 0.88rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .st-bar { height: 6px; border-radius: 3px; background: var(--ca-border); margin: 4px 0 3px; overflow: hidden; }
          .st-bar span { display: block; height: 100%; border-radius: 3px; background: var(--ca-primary); }
          .st-psub { font-size: 0.74rem; color: var(--ca-subtext); }
          .st-call { width: 40px; height: 40px; border-radius: 50%; border: none; background: color-mix(in srgb, var(--ca-green) 18%, transparent); color: var(--ca-green); cursor: pointer; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center; }
          .st-chart { display: flex; align-items: flex-end; gap: 3px; height: 120px; padding: 8px 4px 0; background: var(--ca-surface-1); border: 1px solid var(--ca-border); border-radius: var(--ca-r-md); }
          .st-col { flex: 1; min-width: 0; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; }
          .st-colbar { width: 100%; max-width: 22px; background: var(--ca-primary); border-radius: 3px 3px 0 0; }
          .st-collabel { font-size: 0.62rem; color: var(--ca-subtext); height: 16px; line-height: 16px; overflow: hidden; }
          .st-heat { display: grid; grid-template-columns: 24px repeat(24, minmax(0, 1fr)); gap: 2px; align-items: center; }
          .st-hlabel { font-size: 0.66rem; color: var(--ca-subtext); }
          .st-hcell { aspect-ratio: 1; border-radius: 2px; background: var(--ca-primary); }
          .st-hhour { font-size: 0.62rem; color: var(--ca-subtext); }
          .st-chips { display: flex; flex-wrap: wrap; gap: 6px; }
          .st-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 0.8rem; padding: 5px 10px; border-radius: 999px; background: var(--ca-surface-1); border: 1px solid var(--ca-border); }
          .st-chip ha-icon { --mdc-icon-size: 16px; color: var(--ca-subtext); }
          .st-foot { font-size: 0.72rem; color: var(--ca-subtext); text-align: center; margin-top: 14px; }
          .st-foot.st-left { text-align: left; margin-top: 0; }
          .st-gap { margin-top: 8px; }
          .st-rank ha-icon { --mdc-icon-size: 18px; }
          .history-badge.claimed { background: var(--ca-surface-1); color: var(--ca-subtext); }
        </style>

        <div class="card-box">
          <div class="header">
            <div class="logo-wrap">
              <img src="${CA_ICON_URL}" class="header-icon" alt="ChatAssistant" />
              <span class="ca-title-stack">
                <span id="cardTitle">${this._escape(this._config.title || 'ChatAssistant')}</span>
                <span class="ca-version" title="${caT('Aktive Version von ChatAssistant')}">v${CA_VERSION}</span>
              </span>
            </div>
            <div class="header-actions">
              <button id="btnCollapseTile" class="chip-btn header-icon-btn header-close-btn" ${this._layout === 'tile' && (this._isTileExpanded || (this._call && !this._tileCollapsedInCall)) ? '' : 'hidden'} title="${caT('Zur Kachelansicht minimieren')}" aria-label="${caT('Karte minimieren')}">
                <ha-icon icon="mdi:close"></ha-icon>
              </button>
              <button id="btnToggleDnd" class="chip-btn header-icon-btn ${this._isDnd ? 'dnd-active' : ''}" title="${this._isDnd ? caT('Nicht stören an') : caT('Nicht stören aus')}" aria-label="${this._isDnd ? caT('Nicht stören an') : caT('Nicht stören aus')}">
                ${this._isDnd ? '<ha-icon icon="mdi:bell-sleep"></ha-icon>' : '<ha-icon icon="mdi:bell-ring-outline"></ha-icon>'}
              </button>
              <button class="station-badge" id="stationBadge" title="${caT('Name dieses Geräts ändern: {0}', this._escape(this._stationName))}" aria-label="${caT('Name dieses Geräts: {0}, antippen zum Ändern', this._escape(this._stationName))}"><ha-icon class="ca-i" icon="mdi:map-marker-outline"></ha-icon></button>
            </div>
          </div>

          <div id="viewContainer"></div>
        </div>
      `;
      caUiStyle(this.shadowRoot);
      this._rendered = true;
    } else {
      const titleEl = this.shadowRoot.getElementById('cardTitle');
      if (titleEl) titleEl.innerText = this._config.title || 'ChatAssistant';
      this._renderHeaderBadges();
    }

    this._updateView();
  }


  // ---------- Landline (v2.32.0) ----------
  _phoneInit() {
    if (this._phone || !this._hass) return;
    this._phone = new CaPhoneClient(this._hass, {
      onState: () => this._onPhoneState(),
      onCall: (call, ended) => this._onPhoneCall(call, ended),
      onRemoteStream: (stream) => this._phoneAudio(stream),
      shouldAcceptTransfer: () => {
        const hint = this._phoneTransferHint;
        if (!hint || Date.now() > hint.expires) return true;
        return hint.target_station_id === this._stationId;
      },
    });
    this._phone.start(CA_VERSION);
  }

  _phoneStop() {
    clearInterval(this._phoneTick);
    this._phoneTick = null;
    if (this._phone) this._phone.stop();
    this._phone = null;
    if (this._phoneTranscriber) this._phoneTranscriber.reset();
    if (this._phoneRinging) { this._audioSynth.stop(); this._phoneRinging = false; }
    const layer = this.shadowRoot && this.shadowRoot.getElementById('caPhoneLayer');
    if (layer) layer.remove();
  }

  _phoneEnabled() {
    return Boolean(this._phone && this._phone.config && this._phone.config.enabled);
  }

  _onPhoneState() {
    const had = this._phoneTabShown;
    this._phoneTabShown = this._phoneEnabled();
    // Names for incoming calls even before the tab was opened (v2.33.0)
    if (this._phoneTabShown) this._phoneLoadContacts();
    if (!this._phoneTabShown && this._currentTab === 'phone') this._currentTab = 'stations';
    if (this._call) return;
    if (had !== this._phoneTabShown || this._currentTab === 'phone') this._updateView();
  }

  _phoneLines() {
    const lines = this._phone && this._phone.config && this._phone.config.lines;
    return Array.isArray(lines) ? lines : [];
  }

  _phoneLineLabel(lineId) {
    if (!lineId || lineId === 'echo') return '';
    const norm = (lineId === 'siptrunk2' || lineId === 'line2') ? 'line2' : ((lineId === 'fritzbox' || lineId === 'siptrunk' || lineId === 'line1') ? 'line1' : lineId);
    const hit = this._phoneLines().find((l) => l.id === norm || l.trunk === lineId);
    if (hit && hit.label) return hit.label;
    if (lineId === 'fritzbox') return caT('FRITZ!Box');
    if (lineId === 'siptrunk2' || lineId === 'line2') return 'SIP 2';
    return 'SIP';
  }

  _phoneSelectedLine() {
    const lines = this._phoneLines();
    if (!lines.length) return '';
    let stored = this._phoneLine || '';
    if (!stored) {
      try { stored = localStorage.getItem('ca_phone_line') || ''; } catch (_err) { /* ignore */ }
    }
    if (stored && lines.some((l) => l.id === stored)) return stored;
    const ok = lines.find((l) => l.registered);
    return (ok || lines[0]).id;
  }

  _phoneSetLine(lineId) {
    this._phoneLine = lineId || '';
    try { localStorage.setItem('ca_phone_line', this._phoneLine); } catch (_err) { /* ignore */ }
  }

  _phoneStatus() {
    const phone = this._phone;
    const cfg = (phone && phone.config) || {};
    const lines = this._phoneLines();
    if (!cfg.connected) return { cls: 'busy', text: caT('Telefon-App nicht erreichbar') };
    if (!phone.registered) return { cls: 'offline', text: caT('Verbindet …') };
    if (lines.length >= 2) {
      const readyLines = lines.filter((l) => l.registered);
      const summary = lines.map((l) => `${l.label} (${l.registered ? caT('Bereit') : caT('Offline')})`).join(' · ');
      const warnLine = lines.find((l) => l.error);
      let warn = '';
      if (warnLine && warnLine.error === 'fritz_auth') warn = caT('Anmeldung bei {0} abgelehnt (Zugangsdaten in App „Telefon“ prüfen).', warnLine.label);
      else if (warnLine) warn = caT('{0} antwortet nicht (Host/IP oder Anbieterdaten in App „Telefon“ prüfen).', warnLine.label);
      return {
        cls: readyLines.length ? '' : 'offline',
        text: readyLines.length ? summary : caT('{0} · Echo-Test bereit', summary),
        warn,
      };
    }
    const lineTag = lines.length === 1 && lines[0].label ? ` (${lines[0].label})` : '';
    if (cfg.fritz_error === 'fritz_auth') {
      return {
        cls: 'offline',
        text: caT('FRITZ!Box{0} lehnt Anmeldung ab (Benutzer/Kennwort prüfen) · Echo-Test bereit', lineTag),
        warn: caT('Prüfe sip_username und sip_password in den Optionen der App „Telefon (ChatAssistant)“.'),
      };
    }
    if (cfg.fritz_error === 'fritz_unreachable' || cfg.fritz_reachable === false || cfg.registered !== true) {
      return {
        cls: 'offline',
        text: caT('{0} antwortet nicht · Echo-Test bereit', lines[0]?.label || caT('FRITZ!Box')),
        warn: caT('Tipp: Trage in den App-Optionen von „Telefon (ChatAssistant)“ unter fritzbox_host direkt die IP-Adresse (z. B. 192.168.178.1) statt fritz.box ein.'),
      };
    }
    return { cls: '', text: caT('Bereit · {0}', lines[0]?.label ? caT('Leitung: {0}', lines[0].label) : caT('Festnetz verbunden')) };
  }

  _onPhoneCall(call, ended) {
    if (call && (call.state === 'ringing' || call.state === 'calling')
        && this._phoneTranscriber && !this._phoneTranscriber.active
        && this._phoneTranscriber.lines) {
      this._phoneTranscriber.reset();
    }
    if (call && call.direction === 'in' && call.state === 'ringing') {
      if (this._isDnd || this._call || this._isConference) {
        this._phone.hangup(true);
        return;
      }
      if (this._phoneTransferHint && Date.now() <= this._phoneTransferHint.expires && this._phoneTransferHint.target_station_id === this._stationId) {
        call.transferredFrom = this._phoneTransferHint.from_name || '';
        this._phoneTransferHint = null;
      }
      if (!this._quiet && !this._phoneRinging) {
        this._audioSynth.playRingChime(caRingtonePref('phone'));
        this._phoneRinging = true;
      }
    } else if (this._phoneRinging) {
      this._audioSynth.stop();
      this._phoneRinging = false;
    }
    if (this._rt && this._rt.dock) {
      this._rt.dock.attachPhoneAudio(null);
    }
    if (call && call.state === 'active' && !this._phoneTick) {
      this._phoneTick = setInterval(() => this._updatePhoneTimer(), 1000);
    }
    if (call && call.state === 'active' && this._phoneTranscriber && this._phoneTranscriber.active) {
      this._phoneTranscriber.setLocalMuted(call.muted);
      this._phoneTranscriber.setStreams(this._phone.audioStreams());
    }
    if (!call) {
      if (ended && this._phoneTranscriber && (this._phoneTranscriber.active || this._phoneTranscriber.lines)) {
        const result = this._phoneTranscriber.finish();
        const transcriptCall = result.call || ended;
        if (result.entries.length && transcriptCall) {
          this._savePhoneTranscript(transcriptCall, result.entries);
        }
      }
      clearInterval(this._phoneTick);
      this._phoneTick = null;
      this._phoneKeypadOpen = false;
      this._phoneTransferOpen = false;
      if (ended && ended.direction === 'out' && !ended.answered && ended.cause && !['Canceled', 'Terminated'].includes(ended.cause)) {
        caToast(this.shadowRoot, ended.cause === 'Busy' ? caT('Besetzt.') : caT('Nicht erreicht ({0}).', ended.cause), 'info');
      }
      setTimeout(() => this._loadCallLog(), 1500);
    }
    if (this._rt) this._rt.syncDock();
    this._renderPhoneOverlay();
  }

  _phoneToggleHold() {
    if (!this._phone || !this._phone.call) return;
    const held = this._phone.toggleHold();
    if (this._rt && this._rt.dock) this._rt.dock.attachPhoneAudio(null);
    if (this._hass) {
      this._hass.callWS({ type: 'chatassistant/phone/hold', station_id: this._stationId, held }).catch(() => {});
    }
    if (this._rt) this._rt.syncDock();
  }

  async _phoneTransferTo(targetStationId, targetName) {
    if (!this._hass || !this._phone || !this._phone.call) return;
    try {
      await this._hass.callWS({
        type: 'chatassistant/phone/transfer',
        station_id: this._stationId,
        target_station_id: targetStationId,
      });
      this._phoneTransferOpen = false;
      caToast(this.shadowRoot, caT('Anruf an {0} weitergeleitet.', targetName || caT('Station')), 'success', 4000);
    } catch (err) {
      const msg = (err && err.code === 'echo_no_transfer')
        ? caT('Echo-Test kann nicht weitergeleitet werden.')
        : caT('Weiterleiten gerade nicht möglich.');
      caToast(this.shadowRoot, msg, 'error');
    }
    this._renderPhoneOverlay();
  }

  _phoneAudio(stream) {
    if (this._phoneTranscriber) this._phoneTranscriber.setRemoteStream(stream);
    if (this._rt && this._rt.dock && !this._isPreviewMode()) {
      this._rt.dock.attachPhoneAudio(stream);
      return;
    }
    const layer = this._phoneLayer();
    let audio = layer.querySelector('audio');
    if (!audio) {
      audio = document.createElement('audio');
      audio.autoplay = true;
      audio.setAttribute('playsinline', '');
      layer.appendChild(audio);
    }
    audio.srcObject = stream;
    const pref = caDevicePref('audiooutput');
    if (pref && pref.id && typeof audio.setSinkId === 'function') audio.setSinkId(pref.id).catch(() => {});
    audio.play().catch(() => {});
  }

  async _phoneToggleTranscript() {
    if (!this._phone || !this._phone.call || this._phone.call.state !== 'active') return;
    const transcriber = this._phoneTranscriber;
    if (!transcriber) return;
    if (!this._phone.config || !this._phone.config.save_transcripts) {
      caToast(this.shadowRoot, caT('Protokolle sind in ChatAssistant deaktiviert. Unter Einstellungen → Transkription zuerst „Gesprächsprotokolle speichern“ aktivieren.'), 'info', 7000);
      return;
    }
    if (transcriber.active) {
      transcriber.stop();
      caToast(this.shadowRoot, caT('Mitschrift beendet. Die vorhandenen Sätze werden beim Auflegen als Protokoll gespeichert.'), 'info', 5500);
      this._renderPhoneOverlay();
      return;
    }
    if (transcriber.lines) {
      caToast(this.shadowRoot, caT('Diese Mitschrift wurde bereits beendet. Beim Auflegen wird sie gespeichert.'), 'info');
      return;
    }
    transcriber.prime();
    const info = await transcriber.info();
    if (info && info.call_mode === 'off') {
      caToast(this.shadowRoot, caT('Anruf-Transkription ist in ChatAssistant deaktiviert. Aktivieren unter Einstellungen → Transkription.'), 'info', 7000);
      return;
    }
    if (!info || !info.available) {
      caToast(this.shadowRoot, caT('Für die Festnetz-Mitschrift ist eine Home-Assistant-STT-Engine erforderlich. Bitte zuerst in Assist/Spracherkennung einrichten.'), 'error', 7000);
      return;
    }
    const notice = await caDialog(this.shadowRoot, {
      title: caT('Telefonat als Text mitschreiben?'),
      message: caT('Bitte die Zustimmung der Gegenseite vorher einholen. Es wird nur Text gespeichert; das Audio selbst wird nicht gespeichert. Die Home-Assistant-Spracherkennung „{0}“ verarbeitet beide Gesprächsspuren; bei einer Cloud-Engine kann Audio an diesen Anbieter gehen. Der Hinweis ersetzt keine Rechtsberatung.', info.engine_name || info.engine || 'HA STT'),
      pre: caT('Vorschlag für die Ansage: „Ich möchte dieses Telefonat als Text protokollieren lassen. Bist du damit einverstanden?“'),
      confirmText: caT('Zustimmung vorhanden – Mitschreiben'),
      cancelText: caT('Nicht mitschreiben'),
    });
    if (!notice || !this._phone || !this._phone.call || this._phone.call.state !== 'active') return;
    try {
      await transcriber.start(this._phone.call, this._phone);
      caToast(this.shadowRoot, caT('Text-Mitschrift aktiv ({0}). Bitte die Mitschrift nach dem Gespräch im Protokolle-Tab prüfen.', info.engine_name || info.engine || 'Home Assistant'), 'success', 6000);
    } catch (err) {
      caToast(this.shadowRoot, caT('Mitschrift konnte nicht starten ({0}).', err && err.code ? err.code : caT('STT-Fehler')), 'error', 6500);
    }
    this._renderPhoneOverlay();
  }

  async _savePhoneTranscript(call, entries) {
    if (!this._hass || !call || !entries || !entries.length) return;
    try {
      const result = await this._hass.callWS({
        type: 'chatassistant/phone/transcript/save',
        station_id: this._stationId,
        number: call.number || '',
        direction: call.direction,
        started: call.started,
        lines: entries,
      });
      if (result && result.saved) {
        caToast(this.shadowRoot, caT('Telefonprotokoll gespeichert. Es ist im Tab „Protokolle“ verfügbar.'), 'success', 6500);
        this._transcriptsLoaded = false;
        this._loadTranscripts();
        setTimeout(() => this._loadCallLog(), 500);
      } else {
        caToast(this.shadowRoot, caT('Telefon-Mitschrift wurde nicht gespeichert, da Protokolle in ChatAssistant deaktiviert sind.'), 'info', 6500);
      }
    } catch (err) {
      console.warn('[ChatAssistant] Phone transcript save failed:', err);
      caToast(this.shadowRoot, caT('Das Telefonprotokoll konnte nicht zugeordnet oder gespeichert werden.'), 'error', 6500);
    }
  }

  _phoneLayer() {
    let layer = this.shadowRoot.getElementById('caPhoneLayer');
    if (!layer) {
      layer = document.createElement('div');
      layer.id = 'caPhoneLayer';
      layer.innerHTML = '<div class="ph-box"></div>';
      this.shadowRoot.appendChild(layer);
    }
    return layer;
  }

  _phoneCallLabel(call) {
    if (!call) return '';
    if (call.number === ((this._phone && this._phone.config && this._phone.config.echo_test) || '*43')) return caT('Echo-Test');
    return call.name || this._phoneLookup(call.number) || call.number || caT('Unbekannt');
  }

  /** FRITZ!Box phone book (v2.33.0): loaded with the landline, renewed now and then. */
  async _phoneLoadContacts(force = false) {
    if (!this._hass || !this._phoneEnabled()) return;
    const now = Date.now();
    if (!force && this._phoneContactsAt && now - this._phoneContactsAt < 10 * 60 * 1000) return;
    this._phoneContactsAt = now;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/phone/contacts' });
      this._phoneContacts = (res && res.contacts) || [];
      this._phoneBook = res || null;
      this._phoneIndex = null;
    } catch (_err) {
      this._phoneContacts = this._phoneContacts || []; // older backend
    }
  }

  _phoneLookup(number) {
    const key = caPhoneKey(number);
    if (!key) return '';
    if (this._phonePickedNames && this._phonePickedNames.has(key)) return this._phonePickedNames.get(key);
    if (!this._phoneContacts || !this._phoneContacts.length) return '';
    if (!this._phoneIndex) {
      this._phoneIndex = new Map();
      this._phoneContacts.forEach((c) => { const k = caPhoneKey(c.number); if (k && !this._phoneIndex.has(k)) this._phoneIndex.set(k, c.name); });
    }
    if (this._phoneIndex.has(key)) return this._phoneIndex.get(key);
    if (key.length < 6) return '';
    const names = new Set();
    this._phoneIndex.forEach((name, k) => { if (k.length >= 6 && (key.endsWith(k) || k.endsWith(key))) names.add(name); });
    return names.size === 1 ? [...names][0] : '';
  }

  /** Contacts matching what was typed: name parts or digits (from 2 characters). */
  _phoneSearch(query) {
    const q = String(query || '').trim().toLowerCase();
    const list = this._phoneContacts || [];
    if (q.length < 2 || !list.length) return [];
    const digits = /^[0-9+*#\s\-/()]+$/.test(q) ? caPhoneKey(q) || q.replace(/\D/g, '') : '';
    const hits = list.filter((c) => (digits
      ? caPhoneKey(c.number).includes(digits) || caPhoneNumber(c.number).includes(caPhoneNumber(q))
      : c.name.toLowerCase().split(/\s+/).some((w) => w.startsWith(q)) || c.name.toLowerCase().includes(q)));
    // Names that start with the query first
    const starts = (c) => (!digits && c.name.toLowerCase().split(/\s+/).some((w) => w.startsWith(q)) ? 0 : 1);
    return hits.sort((x, y) => starts(x) - starts(y)).slice(0, 6);
  }

  _phoneSuggestHtml(query) {
    const ready = Boolean(this._phone && this._phone.registered);
    return this._phoneSearch(query).map((c) => `
      <div class="ph-sug" role="button" tabindex="0" data-phone-pick="${caEscape(c.number)}">
        <ha-icon icon="mdi:account"></ha-icon>
        <div class="ph-sug-main"><span class="ph-sug-name">${caEscape(c.name)}</span><span class="ph-sug-num">${caEscape(c.number)}${c.book ? ` · ${caEscape(c.book)}` : ''}</span></div>
        <button class="ca-icon-btn" data-phone-dial="${caEscape(c.number)}" ${ready ? '' : 'disabled'} title="${caT('Anrufen')}" aria-label="${caT('{0} anrufen', caEscape(c.name))}"><ha-icon icon="mdi:phone"></ha-icon></button>
      </div>`).join('');
  }

  _updatePhoneTimer() {
    const call = this._phone && this._phone.call;
    if (!call || !call.answered) return;
    const text = caDuration(Math.round((Date.now() - call.answered) / 1000));
    const cards = this._rt ? this._rt.uiCards() : [this];
    for (const card of cards) {
      const el = card.shadowRoot && card.shadowRoot.getElementById('phTimer');
      if (el) el.textContent = text;
    }
  }

  _renderPhoneOverlay() {
    if (this._broadcastSync('_renderPhoneOverlay')) return;
    if (!this.shadowRoot) return;
    const call = this._phone && this._phone.call;
    const layer = this._phoneLayer();
    const box = layer.querySelector('.ph-box');
    if (!call) {
      box.innerHTML = '';
      layer.classList.remove('open');
      return;
    }
    layer.classList.add('open');
    const label = this._phoneCallLabel(call);
    const subParts = [];
    const lineName = this._phoneLineLabel(call.line);
    if (lineName) subParts.push(caT('Leitung: {0}', lineName));
    if (call.transferredFrom) subParts.push(caT('Weitergeleitet von {0}', call.transferredFrom));
    if (call.name && call.number) subParts.push(call.number);
    const sub = subParts.join(' · ');
    let state = caT('Wählt …');
    if (call.state === 'ringing') state = caT('Festnetz-Anruf');
    else if (call.state === 'active') state = '';
    const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'];
    const echoTest = (this._phone && this._phone.config && this._phone.config.echo_test) || '*43';
    const transferTargets = (this._stations || []).filter((s) => !s.is_remote && s.station_id !== this._stationId);
    const phoneTx = this._phoneTranscriber;
    const txActive = Boolean(phoneTx && phoneTx.active);
    const txFinished = Boolean(phoneTx && !phoneTx.active && phoneTx.lines);
    const txCount = phoneTx ? phoneTx.lines : 0;
    box.innerHTML = `
      <div class="ph-card" role="dialog" aria-label="${caT('Telefonat mit {0}', caEscape(label))}">
        <div class="ph-icon ${call.state === 'ringing' ? 'ring' : ''}"><ha-icon icon="mdi:phone-classic"></ha-icon></div>
        <div class="ph-name">${caEscape(label)}</div>
        ${sub ? `<div class="ph-sub">${caEscape(sub)}</div>` : ''}
        ${(call.held || call.remoteHeld) ? `<div class="ph-hold-badge"><ha-icon icon="mdi:pause"></ha-icon> ${call.held ? caT('Gehalten') : caT('Gegenstelle hält')}</div>` : ''}
        <div class="ph-state">${state || `<span id="phTimer">${caDuration(Math.round((Date.now() - (call.answered || Date.now())) / 1000))}</span>`}</div>
        ${call.state === 'active' && (txActive || txFinished) ? `<div class="ph-state tx-phone-state">${txActive ? caT('Text-Mitschrift aktiv') : caT('Text-Mitschrift beendet')} · ${txCount} Satz${txCount === 1 ? '' : 'e'}</div>` : ''}
        ${call.state === 'active' && this._phoneKeypadOpen ? `
          <div class="ph-keys small">${keys.map((k) => `<button class="ph-key" data-dtmf="${k}" aria-label="Taste ${k}">${k}</button>`).join('')}</div>` : ''}
        ${call.state === 'active' && this._phoneTransferOpen ? `
          <div class="ph-transfer-box">
            <div class="ph-transfer-title">${caT('An Station weiterleiten')}</div>
            ${transferTargets.length ? transferTargets.map((s) => `
              <button type="button" class="ph-transfer-item" data-ph-xfer="${caEscape(s.station_id)}" data-ph-xname="${caEscape(s.name)}">
                <ha-icon icon="mdi:phone-forward"></ha-icon>
                <span>${caEscape(s.name)}${s.dnd ? caT(' (Bitte nicht stören)') : ''}</span>
              </button>`).join('') : `<div class="ph-transfer-empty">${caT('Keine andere lokale Station online.')}</div>`}
          </div>` : ''}
        <div class="ph-actions">
          ${call.state === 'active' ? `
            <button class="ph-btn ${call.muted ? 'on' : ''}" id="phMute" aria-pressed="${call.muted}" title="${caT('Stumm')}"><ha-icon icon="${call.muted ? 'mdi:microphone-off' : 'mdi:microphone'}"></ha-icon><span>${call.muted ? caT('Stumm') : caT('Mikro')}</span></button>
            <button class="ph-btn ${call.held ? 'on' : ''}" id="phHold" aria-pressed="${Boolean(call.held)}" title="${call.held ? caT('Fortsetzen') : caT('Halten')}"><ha-icon icon="${call.held ? 'mdi:play' : 'mdi:pause'}"></ha-icon><span>${call.held ? caT('Weiter') : caT('Halten')}</span></button>
            <button class="ph-btn ${this._phoneKeypadOpen ? 'on' : ''}" id="phKeypad" title="${caT('Tastatur')}"><ha-icon icon="mdi:dialpad"></ha-icon><span>${caT('Tasten')}</span></button>
            ${call.number !== echoTest ? `
              <button class="ph-btn ${txActive ? 'on' : ''}" id="phTranscript" title="${txActive ? caT('Text-Mitschrift beenden') : caT('Telefonat als Text mitschreiben')}"><ha-icon icon="mdi:text-box-${txActive ? 'check' : 'outline'}"></ha-icon><span>${txActive ? caT('Protokoll an') : txFinished ? caT('Beendet') : caT('Protokoll')}</span></button>
              <button class="ph-btn ${this._phoneTransferOpen ? 'on' : ''}" id="phTransfer" title="${caT('An Station weiterleiten')}"><ha-icon icon="mdi:phone-forward"></ha-icon><span>${caT('Weiterleiten')}</span></button>` : ''}` : ''}
          ${call.state === 'ringing' ? `
            <button class="ph-btn accept" id="phAnswer" title="${caT('Annehmen')}"><ha-icon icon="mdi:phone"></ha-icon><span>${caT('Annehmen')}</span></button>` : ''}
          <button class="ph-btn hangup" id="phHangup" title="${call.state === 'ringing' ? caT('Ablehnen') : caT('Auflegen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon><span>${call.state === 'ringing' ? caT('Ablehnen') : caT('Auflegen')}</span></button>
        </div>
      </div>`;
    const on = (id, fn) => { const el = box.querySelector(`#${id}`); if (el) el.onclick = fn; };
    on('phAnswer', () => {
      this._phone.answer();
      this._hass.callWS({ type: 'chatassistant/phone/answered', station_id: this._stationId }).catch(() => {});
    });
    on('phHangup', () => this._phone.hangup());
    on('phMute', () => this._phone.toggleMute());
    on('phHold', () => this._phoneToggleHold());
    on('phKeypad', () => { this._phoneTransferOpen = false; this._phoneKeypadOpen = !this._phoneKeypadOpen; this._renderPhoneOverlay(); });
    on('phTranscript', () => this._phoneToggleTranscript());
    on('phTransfer', () => { this._phoneKeypadOpen = false; this._phoneTransferOpen = !this._phoneTransferOpen; this._renderPhoneOverlay(); });
    box.querySelectorAll('[data-dtmf]').forEach((b) => { b.onclick = () => this._phone.dtmf(b.dataset.dtmf); });
    box.querySelectorAll('[data-ph-xfer]').forEach((b) => {
      b.onclick = () => this._phoneTransferTo(b.dataset.phXfer, b.dataset.phXname);
    });
  }

  async _phoneDial(number) {
    if (!this._phone) return;
    const clean = caPhoneNumber(number);
    if (!CA_PHONE_NUMBER_RE.test(clean)) {
      caToast(this.shadowRoot, caT('Bitte eine Nummer eingeben (Ziffern, +, * oder #).'), 'error');
      return;
    }
    if (this._call || this._isConference) {
      caToast(this.shadowRoot, caT('Erst das laufende Gespräch beenden.'), 'error');
      return;
    }
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
    }
    const line = this._phoneSelectedLine();
    try {
      await this._hass.callWS({ type: 'chatassistant/phone/dialing', station_id: this._stationId, number: clean, line });
    } catch (_err) { /* the call log just lacks the station */ }
    try {
      this._phone.dial(clean, line);
      this._phoneNumber = '';
    } catch (err) {
      const text = { offline: caT('Das Telefon ist gerade nicht verbunden.'), busy: caT('Es läuft schon ein Telefonat.') }[err.message] || caT('Wählen ging nicht.');
      caToast(this.shadowRoot, text, 'error');
    }
  }

  _phoneRecent() {
    const records = ((this._callLog && this._callLog.records) || []).filter((r) => r.kind === 'phone');
    return records.slice(0, 30).map((r) => {
      const peer = (r.participants || []).find((p) => String(p.id).startsWith('tel:')) || {};
      const number = peer.number || '';
      const known = peer.name && peer.name !== number && peer.name !== 'Unbekannt' && peer.name !== caT('Unbekannt') ? peer.name : '';
      return { id: r.id, name: known || this._phoneLookup(number) || number || caT('Unbekannt'), number, direction: r.direction, status: r.status, started: r.started, talk: r.talk_s || 0 };
    });
  }

  _phoneTabHtml() {
    const st = this._phoneStatus();
    const keys = [['1', ''], ['2', 'ABC'], ['3', 'DEF'], ['4', 'GHI'], ['5', 'JKL'], ['6', 'MNO'], ['7', 'PQRS'], ['8', 'TUV'], ['9', 'WXYZ'], ['*', ''], ['0', '+'], ['#', '']];
    const ready = Boolean(this._phone && this._phone.registered);
    const statusLabel = { answered: caT('Angenommen'), missed: caT('Verpasst'), declined: caT('Abgelehnt'), no_answer: caT('Nicht erreicht') };
    const recent = this._phoneRecent();
    const canPickContact = typeof navigator !== 'undefined' && navigator.contacts && typeof navigator.contacts.select === 'function';
    const bookCount = (this._phoneContacts || []).length;
    const lines = this._phoneLines();
    const selLine = this._phoneSelectedLine();
    const lineLabel = (l) => `${l.label}${l.registered ? caT(' (Bereit)') : (l.registered === false ? ' (Offline)' : '')}`;
    const selectedLine = lines.find((l) => l.id === selLine);
    const lineSelectorHtml = lines.length >= 2 ? `
        <details class="ph-line-row" id="phLine">
          <summary class="ph-line-summary"><span class="ph-line-lbl"><ha-icon class="ca-i" icon="mdi:phone-settings-outline"></ha-icon> ${caT('Leitung')}</span><span class="ph-line-current">${caEscape(selectedLine ? lineLabel(selectedLine) : '')}</span><ha-icon class="ca-i ph-line-chevron" icon="mdi:chevron-down"></ha-icon></summary>
          <div class="ph-line-menu" role="menu" aria-label="${caT('Leitung auswählen')}">
            ${lines.map((l) => `<button type="button" class="ph-line-option" role="menuitemradio" aria-checked="${l.id === selLine}" data-line-id="${caEscape(l.id)}" data-line-label="${caEscape(lineLabel(l))}"><span class="ph-line-option-text"><span class="ph-line-option-name">${caEscape(l.label)}</span>${l.registered == null ? '' : `<span class="ph-line-option-status">${l.registered ? caT('Bereit') : caT('Offline')}</span>`}</span><ha-icon class="ca-i ph-line-option-check" icon="mdi:check"></ha-icon></button>`).join('')}
          </div>
        </details>` : '';
    return `
      <div class="ca-row phone-status"><div class="indicator ${st.cls}"></div><div class="ca-row-main"><div class="ca-row-name">${caT('Festnetz')}</div><div class="ca-row-sub">${caEscape(st.text)}${bookCount ? caT(' · {0} Kontakte', bookCount) : ''}</div></div>${(this._phoneBook && this._phoneBook.enabled) ? `<button class="ca-icon-btn" id="phRefreshBook" title="${caT('Telefonbuch aktualisieren')}" aria-label="${caT('Telefonbuch aktualisieren')}"><ha-icon icon="mdi:refresh"></ha-icon></button>` : ''}</div>
      ${st.warn ? `<div class="ca-hint" style="margin:6px 0 2px;">${caEscape(st.warn)}</div>` : ''}
      <div class="ph-dial">
        ${lineSelectorHtml}
        <div class="ph-input-row">
          <input id="phNumber" class="ph-input" type="text" autocomplete="off" placeholder="${bookCount ? caT('Nummer oder Name') : caT('Nummer')}" aria-label="${caT('Telefonnummer oder Name aus dem Telefonbuch')}" value="${caEscape(this._phoneNumber || '')}" />
          ${canPickContact ? `<button class="ca-icon-btn" id="phPickContact" title="${caT('Kontakt vom Smartphone wählen')}" aria-label="${caT('Kontakt vom Smartphone wählen')}"><ha-icon icon="mdi:account-box-outline"></ha-icon></button>` : ''}
          <button class="ca-icon-btn" id="phBack" title="${caT('Löschen')}" aria-label="${caT('Letzte Ziffer löschen')}"><ha-icon icon="mdi:backspace-outline"></ha-icon></button>
        </div>
        <div class="ph-input-name" id="phName">${caEscape(this._phoneLookup(this._phoneNumber || ''))}</div>
        <div class="ph-suggest" id="phSuggest">${this._phoneSuggestHtml(this._phoneNumber || '')}</div>
        <div class="ph-keys">${keys.map(([k, l]) => `<button class="ph-key" data-key="${k}" aria-label="${k}">${k}<small>${l}</small></button>`).join('')}</div>
        <div class="ph-dial-actions">
          <button class="ph-call-btn" id="phDial" ${ready ? '' : 'disabled'}><ha-icon icon="mdi:phone"></ha-icon> ${caT('Anrufen')}</button>
          <button class="chip-btn" id="phEcho" ${ready ? '' : 'disabled'} title="${caT('Ruft den Echo-Test der App an: du hörst dich selbst')}"><ha-icon icon="mdi:headset"></ha-icon> ${caT('Echo-Test')}</button>
        </div>
      </div>
      <div class="ca-section-title"><span>${caT('Letzte Festnetz-Anrufe')}</span><span>${recent.length}</span></div>
      <div class="ca-list">
        ${recent.length ? recent.map((r) => {
          const d = new Date(r.started * 1000);
          const icon = r.direction === 'out' ? 'mdi:phone-outgoing' : (r.status === 'answered' ? 'mdi:phone-incoming' : 'mdi:phone-missed');
          return `<div class="ca-row">
            <div class="indicator ${r.status === 'answered' ? '' : (r.status === 'missed' ? 'busy' : 'offline')}"></div>
            <div class="ca-row-main">
              <div class="ca-row-name"><ha-icon class="ca-i" icon="${icon}"></ha-icon> ${caEscape(r.name)}</div>
              <div class="ca-row-sub">${caMsgDayLabel(d)} ${caFmt({ hour: '2-digit', minute: '2-digit' }).format(d)} · ${statusLabel[r.status] || r.status}${r.talk ? ` · ${caDuration(Math.round(r.talk))}` : ''}${r.name !== r.number && r.number ? ` · ${caEscape(r.number)}` : ''}</div>
            </div>
            ${r.number ? `<div class="ca-row-actions"><button class="ca-icon-btn" data-phone-dial="${caEscape(r.number)}" ${ready ? '' : 'disabled'} title="${caT('Zurückrufen')}" aria-label="${caT('{0} anrufen', caEscape(r.name))}"><ha-icon icon="mdi:phone"></ha-icon></button></div>` : ''}
          </div>`;
        }).join('') : `<div class="ca-empty"><ha-icon icon="mdi:phone-classic"></ha-icon><div>${caT('Noch keine Festnetz-Anrufe.')}</div></div>`}
      </div>`;
  }

  _bindPhoneTab(container) {
    const input = container.querySelector('#phNumber');
    if (!input) return;
    const lineSel = container.querySelector('#phLine');
    if (lineSel) {
      const summary = lineSel.querySelector('summary');
      const current = lineSel.querySelector('.ph-line-current');
      const options = [...lineSel.querySelectorAll('.ph-line-option')];
      options.forEach((option) => {
        option.onclick = () => {
          this._phoneSetLine(option.dataset.lineId);
          current.textContent = option.dataset.lineLabel;
          options.forEach((item) => item.setAttribute('aria-checked', String(item === option)));
          lineSel.open = false;
          summary.focus();
        };
      });
      lineSel.onfocusout = (ev) => {
        if (ev.relatedTarget && !lineSel.contains(ev.relatedTarget)) lineSel.open = false;
      };
      const pane = lineSel.closest('.ca-pane');
      if (pane) pane.onpointerdown = (ev) => {
        if (!lineSel.contains(ev.target)) lineSel.open = false;
      };
      lineSel.onkeydown = (ev) => {
        if (ev.key === 'Escape' && lineSel.open) {
          ev.preventDefault();
          lineSel.open = false;
          summary.focus();
        } else if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(ev.key)) {
          ev.preventDefault();
          lineSel.open = true;
          const index = options.indexOf(ev.target);
          const next = ev.key === 'Home' ? 0 : ev.key === 'End' ? options.length - 1
            : index < 0 ? options.findIndex((item) => item.getAttribute('aria-checked') === 'true')
              : (index + (ev.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
          options[Math.max(0, next)].focus();
        }
      };
    }
    if (!this._phoneContactsAt) this._phoneLoadContacts().then(() => { if (this._currentTab === 'phone' && !this._call) this._updateView(); });
    else this._phoneLoadContacts();
    const suggest = container.querySelector('#phSuggest');
    const nameEl = container.querySelector('#phName');
    // Typed a name: Enter / Anrufen takes the first hit
    const target = () => {
      const value = input.value;
      if (CA_PHONE_NUMBER_RE.test(caPhoneNumber(value))) return value;
      const hit = this._phoneSearch(value)[0];
      return hit ? hit.number : value;
    };
    const bindSuggest = () => {
      if (!suggest) return;
      suggest.querySelectorAll('[data-phone-pick]').forEach((row) => {
        const pick = () => { input.value = row.dataset.phonePick; changed(); };
        row.onclick = (ev) => { if (!ev.target.closest('[data-phone-dial]')) pick(); };
        row.onkeydown = (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); pick(); } };
      });
      suggest.querySelectorAll('[data-phone-dial]').forEach((b) => { b.onclick = (ev) => { ev.stopPropagation(); this._phoneDial(b.dataset.phoneDial); }; });
    };
    const changed = () => {
      this._phoneNumber = input.value;
      if (nameEl) nameEl.textContent = this._phoneLookup(input.value);
      if (suggest) {
        const exact = Boolean(this._phoneLookup(input.value)) && CA_PHONE_NUMBER_RE.test(caPhoneNumber(input.value));
        suggest.innerHTML = exact ? '' : this._phoneSuggestHtml(input.value);
        bindSuggest();
      }
    };
    bindSuggest();
    input.oninput = changed;
    input.onkeydown = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); this._phoneDial(target()); } };
    container.querySelectorAll('[data-key]').forEach((b) => {
      b.onclick = () => { input.value += b.dataset.key; changed(); };
    });
    const back = container.querySelector('#phBack');
    if (back) back.onclick = () => { input.value = input.value.slice(0, -1); changed(); };
    const pickContactBtn = container.querySelector('#phPickContact');
    if (pickContactBtn && navigator.contacts && navigator.contacts.select) {
      pickContactBtn.onclick = async () => {
        try {
          const picks = await navigator.contacts.select(['name', 'tel'], { multiple: false });
          const picked = picks && picks[0];
          const tel = picked && picked.tel && picked.tel[0];
          if (!tel) {
            caToast(this.shadowRoot, caT('Im gewählten Kontakt war keine Rufnummer.'), 'info');
            return;
          }
          const clean = caPhoneNumber(tel);
          const cname = (picked.name && picked.name[0]) || '';
          if (cname) {
            if (!this._phonePickedNames) this._phonePickedNames = new Map();
            const k = caPhoneKey(clean);
            if (k) this._phonePickedNames.set(k, cname);
          }
          input.value = clean;
          changed();
        } catch (err) {
          if (err && err.name !== 'AbortError') {
            caToast(this.shadowRoot, caT('Kontakt konnte nicht übernommen werden.'), 'error');
          }
        }
      };
    }
    const refreshBookBtn = container.querySelector('#phRefreshBook');
    if (refreshBookBtn) {
      refreshBookBtn.onclick = async () => {
        refreshBookBtn.disabled = true;
        try {
          await this._hass.callWS({ type: 'chatassistant/phone/contacts_refresh' }).catch(() => null);
          await this._phoneLoadContacts(true);
          this._updateView();
        } finally {
          refreshBookBtn.disabled = false;
        }
      };
    }
    const dial = container.querySelector('#phDial');
    if (dial) dial.onclick = () => this._phoneDial(target());
    const echo = container.querySelector('#phEcho');
    if (echo) echo.onclick = () => this._phoneDial((this._phone.config && this._phone.config.echo_test) || '*43');
    container.querySelectorAll('.ca-list [data-phone-dial]').forEach((b) => { b.onclick = () => this._phoneDial(b.dataset.phoneDial); });
  }

  /** "Zurückrufen" in the missed landline push opens ?ca_dial=<number>. */
  _handleDialLink() {
    let params;
    try {
      params = new URLSearchParams(window.location.search);
    } catch (_err) {
      return;
    }
    const number = caPhoneNumber(params.get('ca_dial'));
    if (!number) return;
    params.delete('ca_dial');
    const rest = params.toString();
    try {
      window.history.replaceState(window.history.state, '', window.location.pathname + (rest ? `?${rest}` : '') + window.location.hash);
    } catch (_err) { /* harmless */ }
    if (!CA_PHONE_NUMBER_RE.test(number)) return;
    // Prefilled, not dialled: one tap on "Anrufen" calls back
    this._phoneNumber = number;
    this._currentTab = 'phone';
    if (!this._call) this._updateView();
  }

  // ---------- Home (v2.11.51): WashData-like tabs, few buttons ----------
  _homeTabs() {
    const txCount = (this._transcripts || []).length;
    const isAdmin = Boolean(this._hass && this._hass.user && this._hass.user.is_admin);
    const tabs = [
      { id: 'stations', el: 'tabStations', icon: 'mdi:phone-outline', label: caT('Start') },
      { id: 'transcripts', el: 'tabTranscripts', icon: 'mdi:text-box-multiple-outline', label: txCount ? caT('Protokolle ({0})', txCount) : caT('Protokolle'), count: txCount },
      { id: 'history', el: 'tabHistory', icon: 'mdi:history', label: caT('Anrufe') },
    ];
    if (this._phoneEnabled()) tabs.splice(1, 0, { id: 'phone', el: 'tabPhone', icon: 'mdi:phone-classic', label: caT('Telefon') });
    if (isAdmin) tabs.push({ id: 'automations', el: 'tabAutomations', icon: 'mdi:robot-outline', label: caT('Automationen') });
    if (this._statsAvailable()) tabs.push({ id: 'stats', el: 'tabStats', icon: 'mdi:chart-bar', label: caT('Statistik') });
    if (this._messengerAvailable) {
      for (const t of this._messengerTabs || []) {
        tabs.push({ id: `chat:${t.key}`, el: this._chatTabEl(t.key), icon: CA_MESSENGER_TAB_ICONS[t.key] || 'mdi:chat-outline', label: this._chatsTabLabel(t), count: (this._messengerUnread || {})[t.key] || 0 });
      }
    }
    return `<div class="ca-tabs" role="tablist">
      ${tabs.map((t) => `<button class="ca-tab ${this._currentTab === t.id ? 'active' : ''}" id="${t.el}" role="tab" aria-selected="${this._currentTab === t.id}" title="${caEscape(t.label)}"><ha-icon icon="${t.icon}"></ha-icon><span class="tab-label">${caEscape(t.label)}</span><span class="tab-count" aria-hidden="true">${caEscape(String(t.count || ''))}</span></button>`).join('')}
      <button class="ca-tab ca-tab-icon ${this._currentTab === 'settings' ? 'active' : ''}" id="tabSettings" role="tab" aria-selected="${this._currentTab === 'settings'}" title="${caT('Einstellungen')}" aria-label="${caT('Einstellungen')}"><ha-icon icon="mdi:cog-outline"></ha-icon></button>
    </div>`;
  }

  _homeHtml(localStations, remoteStations) {
    const tab = this._currentTab;
    if (tab === 'automations' && (!this._hass || !this._hass.user || !this._hass.user.is_admin)) {
      this._currentTab = 'stations';
    }
    let body;
    if (tab.startsWith('chat:') && this._messengerAvailable) {
      if (this._messengerEl) this._messengerEl.module = tab.slice(5);
      body = '<div id="caMessengerSlot"></div>';
    }
    else if (tab === 'transcripts') body = this._transcriptsTabHtml();
    else if (tab === 'history') body = this._historyTabHtml();
    else if (tab === 'phone' && this._phoneEnabled()) body = this._phoneTabHtml();
    else if (tab === 'automations' && this._hass && this._hass.user && this._hass.user.is_admin) body = this._automationsTabHtml();
    else if (tab === 'stats' && this._statsAvailable()) body = this._statsTabHtml();
    else if (tab === 'settings') body = this._settingsTabHtml(remoteStations);
    else body = this._startTabHtml(localStations);
    return `${this._homeTabs()}<div class="ca-pane" role="tabpanel">${body}</div>`;
  }

  _automationRelativeTime(value) {
    if (!value) return caT('noch nicht ausgelöst');
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return caT('Zeitpunkt unbekannt');
    return caFmt({ dateStyle: 'short', timeStyle: 'short' }).format(date);
  }

  _automationMatchLabel(value) {
    return {
      label: caT('Label'),
      category: caT('Kategorie'),
      related: 'HA-Beziehung',
      event: caT('Event'),
      service: caT('Dienst'),
      entity: caT('Entität'),
    }[value] || value;
  }

  _automationsTabHtml() {
    const loading = Boolean(this._automationsLoading);
    const list = Array.isArray(this._automations) ? this._automations : [];
    const starters = Array.isArray(this._automationStarters) ? this._automationStarters : [];
    const groups = list.reduce((out, item) => {
      const key = CA_AUTOMATION_GROUPS[item.group] ? item.group : 'other';
      if (!out[key]) out[key] = [];
      out[key].push(item);
      return out;
    }, {});
    const rows = Object.entries(CA_AUTOMATION_GROUPS).map(([key, meta]) => {
      const items = groups[key] || [];
      if (!items.length) return '';
      return `<div class="ca-automation-group">
        <div class="ca-automation-heading"><ha-icon icon="${meta.icon}"></ha-icon>${caEscape(meta.label)} · ${items.length}</div>
        <div class="ca-list">${items.map((item) => {
          const name = caEscape(item.name || item.entity_id);
          const id = caEscape(item.id || '');
          const edit = item.editable ? `<a class="edit" href="/config/automation/edit/${encodeURIComponent(item.id)}" target="_top">${caT('Bearbeiten')}</a>` : '';
          const badges = (item.matched_by || []).map((source) => `<span class="ca-automation-badge">${caEscape(this._automationMatchLabel(source))}</span>`).join('');
          return `<div class="ca-row ca-automation-row">
            <span class="ca-automation-state ${item.enabled ? 'on' : ''}" title="${item.enabled ? caT('Aktiv') : caT('Inaktiv')}"></span>
            <div class="ca-row-main">
              <div class="ca-row-name">${name}</div>
              <div class="ca-row-sub">${caEscape(this._automationRelativeTime(item.last_triggered))}</div>
              <div class="ca-automation-badges">${item.marked ? `<span class="ca-automation-badge">ChatAssistant</span>` : ''}${item.enabled ? '' : `<span class="ca-automation-badge off">${caT('Inaktiv')}</span>`}${badges}</div>
            </div>
            <div class="ca-automation-actions">
              ${edit}
              <button type="button" class="ghost" data-auto-toggle="${caEscape(item.entity_id)}" data-auto-enabled="${item.enabled ? '1' : '0'}">${item.enabled ? caT('Deaktivieren') : caT('Aktivieren')}</button>
              <button type="button" class="ghost" data-auto-mark="${caEscape(item.entity_id)}" data-auto-marked="${item.marked ? '1' : '0'}">${item.marked ? caT('Markierung entfernen') : caT('Markieren')}</button>
              ${item.editable ? `<button type="button" class="danger" data-auto-delete="${id}" data-auto-name="${name}">${caT('Löschen')}</button>` : ''}
            </div>
          </div>`;
        }).join('')}</div>
      </div>`;
    }).join('');
    const listBlock = list.length ? rows : `<div class="ca-empty"><ha-icon icon="${loading ? 'mdi:progress-clock' : 'mdi:robot-off-outline'}"></ha-icon><strong>${loading ? caT('Automationen werden geprüft …') : caT('Noch keine ChatAssistant-Automationen erkannt')}</strong><small>${caT('Bestehende Regeln werden über Label, Kategorie, HA-Beziehungen und exakte ChatAssistant-Trigger/Dienste gefunden.')}</small></div>`;
    const starterBlock = starters.map((starter) => `<button type="button" class="ca-automation-starter" data-auto-starter="${caEscape(starter.id)}" ${this._automationCreating ? 'disabled' : ''}>
      <ha-icon icon="${caEscape(starter.icon || 'mdi:robot-outline')}"></ha-icon>
      <strong>${caEscape(starter.name)}</strong>
      <small>${caEscape(starter.description)}</small>
    </button>`).join('');
    const allHref = `/config/automation/dashboard${this._automationLabelId ? `?historyBack=1&label=${encodeURIComponent(this._automationLabelId)}` : ''}`;
    return `
      <div class="ca-section-title"><span>${caT('ChatAssistant-Automationen')}</span><button class="ca-link" id="btnAutomationRefresh"><ha-icon class="ca-i" icon="mdi:refresh"></ha-icon> ${caT('Aktualisieren')}</button></div>
      <div class="ca-note"><ha-icon icon="mdi:shield-account-outline"></ha-icon><span>${caT('Nur für Administratoren. ChatAssistant führt keine Regeln selbst aus und verändert keine bestehenden Automationen automatisch.')}</span></div>
      ${this._automationsError ? `<div class="ca-note warn"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><span>${caEscape(this._automationsError)}</span></div>` : ''}
      ${listBlock}
      <div class="ca-section-title"><span>${caT('Neue Automation starten')}</span><span>${starters.length}</span></div>
      <div class="ca-note"><ha-icon icon="mdi:open-in-new"></ha-icon><span>${caT('Der sichere Trigger wird vorbereitet; Bedingungen und Aktionen ergänzt du anschließend im nativen Home-Assistant-Editor.')}</span></div>
      ${this._automationDoorbellProfiles && this._automationDoorbellProfiles.length ? `<label class="dsp-row"><span class="dsp-label">${caT('Türklingelprofil für neue Klingel-Automation')}</span><select id="autoDoorbellProfile" class="form-input"><option value="">${caT('Alle Profile')}</option>${this._automationDoorbellProfiles.map((profile) => `<option value="${caEscape(profile.id)}">${caEscape(profile.name)}</option>`).join('')}</select></label>` : ''}
      <div class="ca-automation-starters">${starterBlock || `<div class="ca-empty"><small>${caT('Starternachrichten werden geladen …')}</small></div>`}</div>
      <div class="ca-automation-foot">
        <small class="ca-subtext">${caT('Neu erstellte Automationen erhalten Label und Kategorie „ChatAssistant“.')}</small>
        <a href="${caEscape(allHref)}" target="_top">${caT('Alle ChatAssistant-Automationen in HA')}</a>
      </div>`;
  }

  async _loadAutomations(force = false) {
    if (!this._hass || !this._hass.user || !this._hass.user.is_admin || (this._automationLoading && !force)) return;
    this._automationLoading = true;
    this._automationsError = '';
    if (this._currentTab === 'automations') this._updateView();
    try {
      const result = await this._hass.callWS({ type: 'chatassistant/automations/list' });
      this._automations = result.automations || [];
      this._automationStarters = result.starters || [];
      this._automationDoorbellProfiles = result.doorbell_profiles || [];
      this._automationLabelId = result.label_id || '';
    } catch (err) {
      if (err && (err.code === 'unknown_command' || /unknown command/i.test(String(err.message || '')))) {
        await this._loadAutomationsFallback();
      } else {
        this._automations = [];
        this._automationStarters = CA_AUTOMATION_STARTERS;
        this._automationsError = err && err.message ? caT('Automationen konnten nicht geladen werden: {0}', err.message) : caT('Automationen konnten nicht geladen werden.');
      }
    } finally {
      this._automationLoading = false;
      if (!this._call && this._currentTab === 'automations') this._updateView();
    }
  }

  async _loadAutomationsFallback() {
    const events = new Set(['chatassistant_ai_summary_ready', 'chatassistant_call_event', 'chatassistant_door_unlock_requested', 'chatassistant_doorbell_event', 'chatassistant_phone_event']);
    const services = new Set(['chatassistant.call', 'chatassistant.generate_summary', 'chatassistant.send_broadcast_message', 'chatassistant.set_dnd', 'chatassistant.set_presence', 'chatassistant.set_quiet', 'chatassistant.transcribe']);
    const registry = this._hass.entities || {};
    const devices = this._hass.devices || {};
    const states = this._hass.states || {};
    const chatEntities = new Set(Object.entries(registry).filter(([, entry]) => entry && entry.platform === 'chatassistant').map(([entityId]) => entityId));
    const deviceIds = new Set();
    const configEntryIds = new Set();
    Object.entries(registry).forEach(([entityId, entry]) => {
      if (!entry || !chatEntities.has(entityId)) return;
      if (entry.device_id) deviceIds.add(entry.device_id);
    });
    Object.entries(devices).forEach(([deviceId, device]) => {
      if (!device) return;
      const chatDevice = deviceIds.has(deviceId) || (device.identifiers || []).some((identifier) => Array.isArray(identifier) && identifier[0] === 'chatassistant');
      if (!chatDevice) return;
      (device.config_entries || []).forEach((entryId) => configEntryIds.add(entryId));
    });

    const [labels, categories] = await Promise.all([
      this._hass.callWS({ type: 'config/label_registry/list' }).catch(() => []),
      this._hass.callWS({ type: 'config/category_registry/list', scope: 'automation' }).catch(() => []),
    ]);
    const label = (labels || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    const category = (categories || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    this._automationLabelId = label ? label.label_id : '';
    const related = new Set();
    const relationRequests = [];
    configEntryIds.forEach((entryId) => relationRequests.push(this._hass.callWS({ type: 'search/related', item_type: 'config_entry', item_id: entryId })));
    deviceIds.forEach((deviceId) => relationRequests.push(this._hass.callWS({ type: 'search/related', item_type: 'device', item_id: deviceId })));
    await Promise.allSettled(relationRequests).then((results) => {
      results.forEach((result) => {
        const automation = result.status === 'fulfilled' && result.value && result.value.automation;
        if (Array.isArray(automation)) automation.forEach((entityId) => related.add(entityId));
      });
    });

    const automationStates = Object.entries(states).filter(([entityId]) => entityId.startsWith('automation.'));
    const scans = [];
    for (let index = 0; index < automationStates.length; index += 16) {
      const batch = automationStates.slice(index, index + 16);
      const loaded = await Promise.all(batch.map(async ([entityId, state]) => {
        const configResult = await this._hass.callWS({ type: 'automation/config', entity_id: entityId }).catch(() => null);
        const config = configResult && configResult.config ? configResult.config : {};
        const matched = new Set();
        const matchedBy = new Set();
        const visit = (value) => {
          if (Array.isArray(value)) return value.forEach(visit);
          if (!value || typeof value !== 'object') return;
          Object.entries(value).forEach(([key, child]) => {
            const values = Array.isArray(child) ? child : [child];
            if (key === 'event_type') values.forEach((item) => { if (events.has(item)) { matchedBy.add('event'); matched.add(item); } });
            if (key === 'action' || key === 'service') values.forEach((item) => { if (services.has(item)) { matchedBy.add('service'); matched.add(item); } });
            if (key === 'entity_id' || key === 'entity_ids') values.forEach((item) => { if (chatEntities.has(item)) { matchedBy.add('entity'); matched.add(item); } });
            visit(child);
          });
        };
        visit(config);
        const regEntry = registry[entityId] || {};
        if (related.has(entityId)) matchedBy.add('related');
        if (label && (regEntry.labels || []).includes(label.label_id)) matchedBy.add('label');
        if (category && regEntry.categories && regEntry.categories.automation === category.category_id) matchedBy.add('category');
        if (!matchedBy.size) return null;
        let group = 'other';
        if ([...matched].some((item) => String(item).includes('phone'))) group = 'phone';
        else if ([...matched].some((item) => item.includes('ai_summary') || item.includes('generate_summary') || item.includes('transcribe') || item.includes('transcript'))) group = 'ai';
        else if ([...matched].some((item) => item.includes('door'))) group = 'doorbell';
        else if ([...matched].some((item) => item.includes('call') || item.includes('broadcast'))) group = 'calls';
        return {
          id: String(state.attributes.id || ''),
          entity_id: entityId,
          name: state.attributes.friendly_name || entityId,
          enabled: state.state === 'on',
          last_triggered: state.attributes.last_triggered || null,
          matched_by: [...matchedBy],
          matched_items: [...matched],
          group,
          marked: matchedBy.has('label') || matchedBy.has('category'),
          editable: Boolean(state.attributes.id),
        };
      }));
      scans.push(...loaded);
    }
    this._automations = scans.filter(Boolean).sort((a, b) => a.group.localeCompare(b.group) || a.name.localeCompare(b.name));
    this._automationStarters = CA_AUTOMATION_STARTERS;
    this._automationDoorbellProfiles = [];
  }

  _localAutomationPrepare(starter, profileId = '') {
    const found = CA_AUTOMATION_STARTERS.find((item) => item.id === starter);
    if (!found) throw new Error(caT('Unbekannter Automation-Schnellstart.'));
    const event = (eventType, eventData = null) => {
      const result = { trigger: 'event', event_type: eventType };
      if (eventData) result.event_data = eventData;
      return result;
    };
    let triggers = [];
    if (starter === 'call_incoming') triggers = [event('chatassistant_call_event', { action: 'incoming_call' }), event('chatassistant_call_event', { action: 'broadcast_incoming_call' })];
    else if (starter === 'call_ended') triggers = [event('chatassistant_call_event', { action: 'call_ended' })];
    else if (starter === 'phone_incoming') triggers = [event('chatassistant_phone_event', { action: 'incoming' })];
    else if (starter === 'phone_missed') triggers = [event('chatassistant_phone_event', { action: 'ended', status: 'missed' })];
    else if (starter === 'phone_connection') triggers = [event('chatassistant_phone_event', { action: 'fritz_unreachable' }), event('chatassistant_phone_event', { action: 'fritz_recovered' })];
    else if (starter === 'ai_summary') triggers = [event('chatassistant_ai_summary_ready')];
    else if (starter === 'transcript_saved') triggers = [event('chatassistant_call_event', { action: 'transcript_saved' })];
    else if (starter === 'doorbell_ring') triggers = [event('chatassistant_doorbell_event', profileId ? { action: 'ring', profile_id: profileId } : { action: 'ring' })];
    else if (starter === 'door_unlock') triggers = [event('chatassistant_door_unlock_requested')];
    const id = `chatassistant_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    return {
      id,
      config: {
        id,
        alias: `ChatAssistant: ${found.name}`,
        description: caT('Von ChatAssistant vorbereitet. Bedingungen und Aktionen im Home-Assistant-Automation-Editor ergänzen.'),
        mode: 'single',
        triggers,
        conditions: [],
        actions: [],
      },
    };
  }

  async _setAutomationMark(entityId, marked) {
    try {
      return await this._hass.callWS({ type: 'chatassistant/automations/mark', entity_id: entityId, marked });
    } catch (err) {
      if (!err || (err.code !== 'unknown_command' && !/unknown command/i.test(String(err.message || '')))) throw err;
    }
    const labels = await this._hass.callWS({ type: 'config/label_registry/list' });
    const categories = await this._hass.callWS({ type: 'config/category_registry/list', scope: 'automation' });
    let label = (labels || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    let category = (categories || []).find((item) => String(item.name || '').toLowerCase() === 'chatassistant');
    if (marked && !label) label = await this._hass.callWS({ type: 'config/label_registry/create', name: 'ChatAssistant', icon: 'mdi:account-voice', color: '#16a34a' });
    if (marked && !category) category = await this._hass.callWS({ type: 'config/category_registry/create', scope: 'automation', name: 'ChatAssistant', icon: 'mdi:account-voice' });
    const current = (this._hass.entities && this._hass.entities[entityId]) || {};
    const nextLabels = new Set(current.labels || []);
    const nextCategories = { ...(current.categories || {}) };
    if (marked) {
      if (label) nextLabels.add(label.label_id);
      if (category) nextCategories.automation = category.category_id;
    } else {
      if (label) nextLabels.delete(label.label_id);
      if (category && nextCategories.automation === category.category_id) delete nextCategories.automation;
    }
    await this._hass.callWS({ type: 'config/entity_registry/update', entity_id: entityId, labels: [...nextLabels], categories: nextCategories });
    return { entity_id: entityId, marked };
  }

  async _waitAutomationEntity(id) {
    const until = Date.now() + 6000;
    while (Date.now() < until) {
      for (const [entityId, state] of Object.entries((this._hass && this._hass.states) || {})) {
        if (entityId.startsWith('automation.') && state.attributes && state.attributes.id === id) return entityId;
      }
      await new Promise((resolve) => setTimeout(resolve, 150));
    }
    return null;
  }

  _navigateAutomation(path) {
    try {
      window.history.pushState(null, '', path);
      window.dispatchEvent(new Event('location-changed'));
    } catch (err) {
      window.location.assign(path);
    }
  }

  async _createAutomation(starter) {
    if (!this._hass || this._automationCreating) return;
    this._automationCreating = starter;
    this._updateView();
    try {
      const profileSelect = this.shadowRoot.getElementById('autoDoorbellProfile');
      const profileId = starter === 'doorbell_ring' && profileSelect ? profileSelect.value : '';
      let prepared;
      try {
        prepared = await this._hass.callWS({ type: 'chatassistant/automations/prepare', starter, ...(profileId ? { profile_id: profileId } : {}) });
      } catch (err) {
        if (!err || (err.code !== 'unknown_command' && !/unknown command/i.test(String(err.message || '')))) throw err;
        prepared = this._localAutomationPrepare(starter, profileId);
      }
      await this._hass.callApi('POST', `config/automation/config/${encodeURIComponent(prepared.id)}`, prepared.config);
      const entityId = await this._waitAutomationEntity(prepared.id);
      if (entityId) {
        try {
          await this._setAutomationMark(entityId, true);
        } catch (err) {
          caToast(this.shadowRoot, caT('Automation wurde erstellt, Label oder Kategorie konnten aber nicht gesetzt werden.'), 'warning', 7000);
        }
      } else {
        caToast(this.shadowRoot, caT('Automation wurde erstellt, konnte aber noch nicht eindeutig geladen werden.'), 'warning', 7000);
      }
      this._navigateAutomation(`/config/automation/edit/${encodeURIComponent(prepared.id)}`);
    } catch (err) {
      const detail = err && (err.message || err.body && err.body.message);
      caToast(this.shadowRoot, (detail ? caT('Automation konnte nicht erstellt werden: {0}', detail) : caT('Automation konnte nicht erstellt werden.')), 'error', 7000);
    } finally {
      this._automationCreating = null;
      if (this._currentTab === 'automations') this._updateView();
    }
  }

  async _toggleAutomation(entityId, enabled) {
    try {
      await this._hass.callService('automation', enabled ? 'turn_off' : 'turn_on', { entity_id: entityId });
      await this._loadAutomations(true);
    } catch (err) {
      caToast(this.shadowRoot, caT('Automation konnte nicht umgeschaltet werden.'), 'error');
    }
  }

  async _markAutomation(entityId, marked) {
    try {
      await this._setAutomationMark(entityId, !marked);
      await this._loadAutomations(true);
    } catch (err) {
      caToast(this.shadowRoot, caT('ChatAssistant-Markierung konnte nicht geändert werden.'), 'error');
    }
  }

  async _deleteAutomation(id, name) {
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Automation löschen?'),
      message: caT('„{0}“ wird endgültig aus Home Assistant gelöscht.', name),
      confirmText: caT('Löschen'),
      danger: true,
    });
    if (!ok) return;
    try {
      await this._hass.callApi('DELETE', `config/automation/config/${encodeURIComponent(id)}`);
      caToast(this.shadowRoot, caT('Automation gelöscht.'));
      await this._loadAutomations(true);
    } catch (err) {
      const detail = err && (err.message || err.body && err.body.message);
      caToast(this.shadowRoot, (detail ? caT('Automation konnte nicht gelöscht werden: {0}', detail) : caT('Automation konnte nicht gelöscht werden.')), 'error');
    }
  }

  _contactChatBtn(targetId, name, { room = false, disabled = false } = {}) {
    const unread = this._chatThreadUnread(targetId);
    const label = unread
      ? (unread > 1 ? caT('Chat mit {0} – {1} neue Nachrichten', name, unread) : caT('Chat mit {0} – 1 neue Nachricht', name))
      : caT('Chat mit {0}', name);
    return `<button class="ca-icon-btn chat-contact-btn${unread ? ' has-unread' : ''}" data-chat="${this._escape(targetId)}" data-name="${this._escape(name)}" data-chat-room="${room ? '1' : '0'}" ${disabled ? 'disabled' : ''} title="${this._escape(label)}" aria-label="${this._escape(label)}"><ha-icon icon="mdi:chat-outline"></ha-icon>${unread ? `<span class="chat-badge" aria-hidden="true">${unread > 9 ? '9+' : unread}</span>` : ''}</button>`;
  }

  _startTabHtml(localStations) {
    const n = this._activeConferenceParticipants || 0;
    const plain = this._stations.filter((s) => !s.friend_id);
    const friends = this._stations.filter((s) => s.friend_id);
    const roomSaved = this._roomFriends().some((f) => f.room_id === this._roomId);
    const roomVer = this._roomVersionCompat();
    const roomCrit = Boolean(roomVer && roomVer.level === 'critical');
    const roomPartner = this._roomId && !roomSaved ? `
      <div class="ca-row room">
        <div class="indicator ${this._roomPartnerOnline ? '' : (this._roomRelayBroken ? 'busy' : 'offline')}"></div>
        <div class="ca-row-main">
          <div class="ca-row-name">${this._escape(this._roomName || caT('Kumpel (Raum)'))} <span class="room-pill"><ha-icon class="ca-i" icon="mdi:key-variant"></ha-icon> ${caT('Raum')}</span>${caVersionChip(roomVer)}</div>
          <div class="ca-row-sub${roomCrit ? ' ca-ver-crit' : ''}">${roomCrit ? caT('Version passt nicht, Update nötig') : (this._roomPartnerOnline ? caT('Im Raum und bereit') : (this._roomRelayBroken ? caT('Vermittlung gestört') : caT('Wartet auf den Partner …')))}</div>
        </div>
        <div class="ca-row-actions${this._rowMoreCls('room')}">${this._rowMoreBtn('room', this._roomName || caT('Kumpel (Raum)'))}
          ${this._contactChatBtn('room_partner', this._roomName || caT('Kumpel (Raum)'), { room: true, disabled: !this._roomPartnerOnline || !(this._roomClient && this._roomClient._partnerPublicKey) })}
          <button class="ca-icon-btn" id="btnCallRoomAudio" ${roomCrit ? 'disabled' : ''} title="${caT('Sprachanruf')}" aria-label="${caT('Sprachanruf an {0}', this._escape(this._roomName || caT('Kumpel')))}"><ha-icon icon="mdi:phone"></ha-icon></button>
          <button class="ca-icon-btn primary" id="btnCallRoomVideo" ${roomCrit ? 'disabled' : ''} title="${caT('Videoanruf')}" aria-label="${caT('Videoanruf an {0}', this._escape(this._roomName || caT('Kumpel')))}"><ha-icon icon="mdi:video"></ha-icon></button>
          <button class="ca-icon-btn" id="btnSaveRoomFriend" title="${caT('Als Freund speichern')}" aria-label="${caT('{0} als Freund speichern', this._escape(this._roomName || caT('Kumpel')))}"><ha-icon icon="mdi:star-outline"></ha-icon></button>
        </div>
      </div>` : '';
    let rejoinBanner = '';
    if (!this._call && n > 0) {
      try {
        const saved = JSON.parse(sessionStorage.getItem('chatassistant_rejoin_conf') || 'null');
        if (saved && saved.ts && Date.now() - Number(saved.ts) < 20000) {
          rejoinBanner = `
            <div class="ca-note" style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;">
              <span><ha-icon icon="mdi:account-group"></ha-icon> ${caT('Laufende Hauskonferenz fortsetzen')}</span>
              <button class="chip-btn" id="btnRejoinConf">${caT('Wieder beitreten')}</button>
            </div>`;
        }
      } catch (_e) {}
    }
    return `
      ${window.isSecureContext === false ? `
        <div class="ca-note warn"><ha-icon icon="mdi:lock-alert-outline"></ha-icon><span>${caT('Ohne HTTPS geöffnet: Der Browser sperrt Mikrofon und Kamera. Hier geht nur Zuhören und Zusehen.')}</span></div>
      ` : ''}
      ${this._selfVersionNote()}
      ${rejoinBanner}
      <div class="ca-quick">
        <button class="ca-quick-tile conf ${n > 0 ? 'live' : ''}" id="btnJoinHauskonferenz">
          <span class="ca-quick-icon"><ha-icon icon="mdi:account-group"></ha-icon></span>
          <span class="ca-quick-title">${caT('Hauskonferenz')}</span>
          <span class="ca-quick-sub" id="confBannerSub">${n > 0 ? caT('{0} im Gespräch · beitreten', n) : caT('Alle Stationen zusammen')}</span>
        </button>
        ${localStations.length >= 2 ? `
          <button class="ca-quick-tile ring" id="btnBroadcastCall">
            <span class="ca-quick-icon"><ha-icon icon="mdi:bullhorn-outline"></ha-icon></span>
            <span class="ca-quick-title">${caT('Rundruf')}</span>
            <span class="ca-quick-sub">${caT('Alle Stationen klingeln')}</span>
          </button>
        ` : ''}
      </div>
      <div class="ca-section-title"><span>${caT('Stationen')}</span><span>${plain.length + (roomPartner ? 1 : 0)}</span></div>
      <div class="ca-list">
        ${roomPartner}
        ${plain.length === 0 && !roomPartner ? `
          <div class="ca-empty"><ha-icon icon="mdi:tablet-cellphone"></ha-icon>
            <div>${caT('Noch keine weitere Station online.')}</div>
            <small>${caT('Öffne das Dashboard auf einem zweiten Gerät; es erscheint dann hier.')}</small></div>
        ` : plain.map((s) => {
          const st = this._stationState(s);
          const busy = s.status !== 'idle';
          const muted = this._isContactMuted(s.station_id);
          const ver = this._stationVersionCompat(s);
          return `
          <div class="ca-row">
            <div class="indicator ${st.cls}"></div>
            <div class="ca-row-main">
              <div class="ca-row-name">${this._escape(s.name)}${muted ? ` <ha-icon class="ca-i" icon="mdi:bell-off-outline" title="${caT('Stummgeschaltet')}"></ha-icon>` : ''}${s.is_remote ? ' <span class="remote-pill"><ha-icon class="ca-i" icon="mdi:web"></ha-icon> Remote</span>' : ''}${caVersionChip(ver)}</div>
              <div class="ca-row-sub">${st.text}</div>
            </div>
            <div class="ca-row-actions${this._rowMoreCls(s.station_id)}">${this._rowMoreBtn(s.station_id, s.name)}
              <button class="ca-icon-btn" data-contact-mute="${this._escape(s.station_id)}" data-name="${this._escape(s.name)}" title="${muted ? caT('Stummschaltung bearbeiten') : caT('Kontakt stummschalten')}" aria-label="${caT('Stummschaltung für {0}', this._escape(s.name))}"><ha-icon icon="mdi:${muted ? 'bell-off-outline' : 'bell-outline'}"></ha-icon></button>
              ${this._contactChatBtn(s.station_id, s.name, { disabled: !s.public_key })}
              <button class="ca-icon-btn" data-audio="${this._escape(s.station_id)}" data-name="${this._escape(s.name)}" ${busy ? 'disabled' : ''} title="${caT('Sprachanruf')}" aria-label="${caT('Sprachanruf an {0}', this._escape(s.name))}"><ha-icon icon="mdi:phone"></ha-icon></button>
              <button class="ca-icon-btn primary" data-video="${this._escape(s.station_id)}" data-name="${this._escape(s.name)}" ${busy ? 'disabled' : ''} title="${caT('Videoanruf')}" aria-label="${caT('Videoanruf an {0}', this._escape(s.name))}"><ha-icon icon="mdi:video"></ha-icon></button>
            </div>
          </div>`;
        }).join('')}
      </div>
      ${this._friendsHtml(friends)}
      ${this._lastTranscriptHtml()}`;
  }

  // Narrow screens: one ⋮ per contact row unfolds its buttons (v2.50.1)
  _rowMoreCls(key) {
    return ` collapsible${this._openRow === String(key) ? ' open' : ''}`;
  }

  _rowMoreBtn(key, name) {
    const open = this._openRow === String(key);
    return `<button class="ca-icon-btn ca-row-more" data-row-more="${this._escape(String(key))}" aria-expanded="${open}" title="${open ? caT('Weniger') : caT('Aktionen')}" aria-label="${caT('{0} für {1}', open ? caT('Aktionen schließen') : caT('Aktionen'), this._escape(name || ''))}"><ha-icon icon="mdi:${open ? 'close' : 'dots-vertical'}"></ha-icon></button>`;
  }

  // Friends: other Home Assistants saved by invite code (v2.14.0)
  _inviteableFriends() {
    return (this._stations || []).filter((st) => st.friend_id && st.online !== false);
  }

  async _inviteFriendToConference() {
    const root = this.shadowRoot;
    const friends = this._inviteableFriends();
    if (!friends.length) return;
    const pick = await caDialog(root, {
      title: caT('Freund einladen'),
      message: caT('Bei deinem Freund klingelt es. Nimmt er an, ist er als Gast in dieser Konferenz dabei (höchstens drei Freunde).'),
      confirmText: caT('Einladen'),
      options: friends.map((st) => ({ value: st.friend_id, label: st.name })),
    });
    if (!pick || !this._isConference) return;
    const st = friends.find((f) => f.friend_id === pick);
    try {
      await this._hass.callWS({ type: 'chatassistant/conference/invite_friend', station_id: this._stationId, friend_id: pick });
      caToast(root, caT('Einladung an {0} ist raus.', st ? st.name : caT('deinen Freund')), 'success');
    } catch (err) {
      caToast(root, (err && err.message) || caT('Die Einladung hat nicht geklappt.'), 'error', 7000);
    }
  }

  async _onConferenceInvite(event) {
    const root = this.shadowRoot;
    if (this._call || this._confInvite) return;
    if (!this._isDnd && !this._quiet) this._audioSynth.playRingChime(caRingtonePref('call'));
    const invite = { friend_id: event.friend_id, back: null, timer: null };
    this._confInvite = invite;
    const shown = caDialog(root, {
      title: caT('Einladung zur Konferenz'),
      message: caT('{0} ({1}) lädt dich in die {2} ein. Du bist dann mit Kamera und Mikrofon dabei.', event.inviter_name, event.friend_name, event.conference || caT('Hauskonferenz')),
      confirmText: caT('Beitreten'),
      cancelText: caT('Ablehnen'),
    });
    const backs = root.querySelectorAll('.ca-dialog-backdrop');
    invite.back = backs[backs.length - 1] || null;
    // The invite runs out after 90 s on both sides
    invite.timer = setTimeout(() => this._closeConferenceInvite(event.friend_id), 85000);
    const ok = await shown;
    clearTimeout(invite.timer);
    this._audioSynth.stop();
    if (this._confInvite === invite) this._confInvite = null;
    if (ok && !this._call) {
      this._startConference('hauskonferenz', { friend_id: event.friend_id, name: event.friend_name });
    } else if (!ok && !invite.closed) {
      // Declined here: the other devices stop ringing and the friend hears it (v2.18.1)
      this._hass.callWS({ type: 'chatassistant/conference/decline_friend', station_id: this._stationId, friend_id: event.friend_id }).catch(() => {});
    }
  }

  _closeConferenceInvite(friendId) {
    const invite = this._confInvite;
    if (!invite || invite.friend_id !== friendId) return;
    invite.closed = true;
    const cancel = invite.back && invite.back.querySelector('[data-act="cancel"]');
    if (cancel) cancel.click();
  }

  _roomFriends() {
    return (this._friendList || []).filter((f) => f.kind === 'room');
  }

  async _loadFriends() {
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/friends/list' });
      this._friendList = res.friends || [];
    } catch (err) {
      this._friendList = [];
    }
    if (!this._call && this._currentTab === 'stations') this._queueView();
  }

  _roomFriendHtml(f) {
    const active = this._roomId === f.room_id;
    const name = this._escape(f.name);
    let cls = 'offline';
    let text = caT('Tippe auf „Verbinden“');
    const ver = active ? this._roomVersionCompat() : null;
    const crit = Boolean(ver && ver.level === 'critical');
    if (active) {
      cls = this._roomPartnerOnline ? '' : (this._roomRelayBroken ? 'busy' : 'offline');
      text = this._roomPartnerOnline ? caT('Im Raum und bereit') : (this._roomRelayBroken ? caT('Vermittlung gestört') : caT('Wartet auf den Partner …'));
      if (crit) text = caT('Version passt nicht, Update nötig');
    }
    const actions = active ? `
      ${this._contactChatBtn('room_partner', f.name, { room: true, disabled: !this._roomPartnerOnline || !(this._roomClient && this._roomClient._partnerPublicKey) })}
      <button class="ca-icon-btn" data-room-call="audio" data-name="${name}" ${crit ? 'disabled' : ''} title="${caT('Sprachanruf')}" aria-label="${caT('Sprachanruf an {0}', name)}"><ha-icon icon="mdi:phone"></ha-icon></button>
      <button class="ca-icon-btn primary" data-room-call="video" data-name="${name}" ${crit ? 'disabled' : ''} title="${caT('Videoanruf')}" aria-label="${caT('Videoanruf an {0}', name)}"><ha-icon icon="mdi:video"></ha-icon></button>`
      : `<button class="ca-icon-btn" data-room-connect="${this._escape(f.friend_id)}" title="${caT('Verbinden')}" aria-label="${caT('Mit {0} verbinden', name)}"><ha-icon icon="mdi:link-variant"></ha-icon></button>`;
    return `
      <div class="ca-row room">
        <div class="indicator ${cls}"></div>
        <div class="ca-row-main">
          <div class="ca-row-name">${name} <span class="room-pill"><ha-icon class="ca-i" icon="mdi:key-variant"></ha-icon> ${caT('Raum{0}', f.shared ? caT(' · gemeinsam') : '')}</span>${caVersionChip(ver)}</div>
          <div class="ca-row-sub${crit ? ' ca-ver-crit' : ''}">${text}</div>
        </div>
        <div class="ca-row-actions${this._rowMoreCls('rf_' + f.friend_id)}">${this._rowMoreBtn('rf_' + f.friend_id, f.name)}
          ${actions}
          <button class="ca-icon-btn" data-friend-menu="${this._escape(f.friend_id)}" title="${caT('Mehr')}" aria-label="${caT('Mehr zu {0}', name)}"><ha-icon icon="mdi:dots-vertical"></ha-icon></button>
        </div>
      </div>`;
  }

  _connectRoomFriend(friendId) {
    const f = this._roomFriends().find((x) => x.friend_id === friendId);
    if (!f || this._call) return;
    this._roomId = f.room_id;
    this._roomName = f.name;
    safeSetStorage('chatassistant_room_id', this._roomId);
    safeSetStorage('chatassistant_room_name', this._roomName);
    this._roomPartnerOnline = false;
    this._roomRelayBroken = false;
    this._initRoomClient();
    this._updateView();
  }

  async _saveRoomFriend() {
    const root = this.shadowRoot;
    const name = await caDialog(root, {
      title: caT('Als Freund speichern'),
      message: caT('Unter diesem Namen steht der Raum-Partner bei deinen Freunden. Später reicht ein Tipp zum Verbinden.'),
      confirmText: caT('Weiter'),
      input: { value: this._roomPartnerName || this._roomName || '' },
    });
    if (!name) return;
    const scope = await caDialog(root, {
      title: caT('Für wen?'),
      message: caT('Eigene Freunde siehst nur du, auf allen deinen Geräten. Gemeinsame Kontakte sehen alle im Haus.'),
      confirmText: caT('Speichern'),
      options: [
        { value: 'me', label: caT('Nur für mich') },
        { value: 'shared', label: caT('Gemeinsame Kontakte') },
      ],
    });
    if (!scope) return;
    try {
      await this._hass.callWS({ type: 'chatassistant/friends/add_room', room_id: this._roomId, name, shared: scope === 'shared' });
      this._roomName = name;
      safeSetStorage('chatassistant_room_name', name);
      caToast(root, caT('{0} ist jetzt dein Freund.', name), 'success');
      await this._loadFriends();
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  _isContactMuted(targetId) {
    if (!targetId || !this._userMutes || !this._userMutes.contacts) return false;
    if (!(targetId in this._userMutes.contacts)) return false;
    const until = this._userMutes.contacts[targetId];
    return until === null || until === undefined || until > (Date.now() / 1000);
  }

  async _muteContactPrompt(targetId, displayName) {
    if (!this._hass || !targetId) return;
    const muted = this._isContactMuted(targetId);
    const options = [
      { value: '8h', label: caT('8 Stunden stummschalten') },
      { value: '1w', label: caT('1 Woche stummschalten') },
      { value: 'always', label: caT('Immer stummschalten') },
    ];
    if (muted) options.unshift({ value: 'off', label: caT('Stummschaltung aufheben') });
    const duration = await caDialog(this.shadowRoot, {
      title: caT('Kontakt „{0}“ stummschalten', displayName || targetId),
      message: caT('Stummgeschaltete Kontakte zeigen 🔕 in der Liste und klingeln ohne Klingelton/Push-Ton für dein Konto.'),
      confirmText: caT('Speichern'),
      options,
    });
    if (!duration) return;
    try {
      const mutes = await this._hass.callWS({
        type: 'chatassistant/mutes/set',
        kind: 'contacts',
        target: targetId,
        duration,
      });
      this._userMutes = mutes || this._userMutes;
      this._updateView();
      caToast(this.shadowRoot, duration === 'off' ? caT('Stummschaltung aufgehoben.') : caT('Kontakt stummgeschaltet.'), 'success', 3000);
    } catch (_err) {
      caToast(this.shadowRoot, caT('Stummschaltung konnte nicht gespeichert werden.'), 'error');
    }
  }

  _friendsHtml(friends) {
    const roomRows = this._roomFriends().map((f) => this._roomFriendHtml(f)).join('');
    const rows = roomRows + friends.map((s) => {
      const st = this._stationState(s);
      const ver = this._stationVersionCompat(s);
      const crit = Boolean(ver && ver.level === 'critical');
      const off = s.status !== 'idle' || !s.online || crit;
      const name = this._escape(s.name);
      const muted = this._isContactMuted(s.station_id);
      return `
        <div class="ca-row">
          <div class="indicator ${st.cls}"></div>
          <div class="ca-row-main">
            <div class="ca-row-name">${name}${muted ? ` <ha-icon class="ca-i" icon="mdi:bell-off-outline" title="${caT('Stummgeschaltet')}"></ha-icon>` : ''} <span class="remote-pill"><ha-icon class="ca-i" icon="mdi:${s.shared ? 'account-group' : 'account'}"></ha-icon> ${s.shared ? caT('Gemeinsam') : caT('Nur ich')}</span>${caVersionChip(ver)}</div>
            <div class="ca-row-sub${crit ? ' ca-ver-crit' : ''}">${crit ? caT('Version passt nicht, Update nötig') : st.text}</div>
          </div>
          <div class="ca-row-actions${this._rowMoreCls(s.station_id)}">${this._rowMoreBtn(s.station_id, s.name)}
            ${this._contactChatBtn(s.station_id, s.name, { disabled: !s.online })}
            <button class="ca-icon-btn" data-audio="${this._escape(s.station_id)}" data-name="${name}" ${off ? 'disabled' : ''} title="${caT('Sprachanruf')}" aria-label="${caT('Sprachanruf an {0}', name)}"><ha-icon icon="mdi:phone"></ha-icon></button>
            <button class="ca-icon-btn primary" data-video="${this._escape(s.station_id)}" data-name="${name}" ${off ? 'disabled' : ''} title="${caT('Videoanruf')}" aria-label="${caT('Videoanruf an {0}', name)}"><ha-icon icon="mdi:video"></ha-icon></button>
            <button class="ca-icon-btn" data-friend-menu="${this._escape(s.friend_id)}" title="${caT('Mehr')}" aria-label="${caT('Mehr zu {0}', name)}"><ha-icon icon="mdi:dots-vertical"></ha-icon></button>
          </div>
        </div>`;
    }).join('');
    return `
      <div class="ca-section-title"><span>${caT('Freunde')}</span><button class="ca-link" id="btnAddFriend"><ha-icon class="ca-i" icon="mdi:account-plus-outline"></ha-icon> ${caT('Hinzufügen')}</button></div>
      <div class="ca-list">
        ${rows || `<div class="ca-empty"><ha-icon icon="mdi:account-heart-outline"></ha-icon>
          <div>${caT('Noch keine Freunde.')}</div>
          <small>${caT('Lade jemanden mit einem eigenen Home Assistant und ChatAssistant ein. Danach reicht ein Tipp zum Anrufen.')}</small></div>`}
      </div>`;
  }

  async _addFriend() {
    const root = this.shadowRoot;
    const what = await caDialog(root, {
      title: caT('Freund hinzufügen'),
      message: caT('Einer von euch erstellt einen Einladungscode, der andere gibt ihn ein. Der Code gilt 24 Stunden und nur einmal.'),
      confirmText: caT('Weiter'),
      options: [
        { value: 'invite', label: caT('Einladungscode erstellen') },
        { value: 'accept', label: caT('Einladungscode eingeben') },
        ...(caCanScanQr() ? [{ value: 'scan', label: caT('QR-Code scannen') }] : []),
      ],
    });
    if (!what) return;
    const scope = await caDialog(root, {
      title: caT('Für wen?'),
      message: caT('Eigene Freunde siehst nur du, auf allen deinen Geräten. Gemeinsame Kontakte sehen alle im Haus.'),
      confirmText: caT('Weiter'),
      options: [
        { value: 'me', label: caT('Nur für mich') },
        { value: 'shared', label: caT('Gemeinsame Kontakte') },
      ],
    });
    if (!scope) return;
    const shared = scope === 'shared';
    try {
      if (what === 'invite') {
        const res = await this._hass.callWS({ type: 'chatassistant/friends/invite', shared });
        const pinHint = res.pin ? caT('\n\nEinmal-PIN (am besten getrennt mitteilen): {0}', res.pin) : '';
        const copy = await caDialog(root, {
          title: caT('Einladungscode'),
          message: (res.qr
            ? caT('Dein Freund scannt den QR-Code in seiner ChatAssistant-Karte (Freunde → Hinzufügen → „QR-Code scannen“), oder du schickst ihm den Code, z. B. per Messenger.')
            : caT('Schick diesen Code deinem Freund (z. B. per Messenger). Er gibt ihn in seiner ChatAssistant-Karte unter Freunde → Hinzufügen → „Einladungscode eingeben“ ein.')) + pinHint,
          image: res.qr && res.qr.startsWith('data:image/svg+xml') ? res.qr : null,
          pre: res.code,
          confirmText: caT('Code kopieren'),
          cancelText: caT('Schließen'),
        });
        if (copy) await caCopy(root, res.code, caT('Einladungscode'));
      } else {
        const code = what === 'scan' ? await caScanQr(root) : await caDialog(root, {
          title: caT('Einladungscode eingeben'),
          confirmText: caT('Weiter'),
          input: { placeholder: caT('CAF2.… (oder CAF1.…)') },
        });
        if (!code) return;
        let pin;
        if (String(code).trim().startsWith('CAF2.')) {
          pin = await caDialog(root, {
            title: caT('Einmal-PIN eingeben'),
            message: caT('Dieser Einladungscode schützt die Verbindungsadresse. Gib den 6-stelligen PIN deines Freundes ein:'),
            confirmText: caT('Freund speichern'),
            input: { placeholder: '6-stelliger PIN' },
          });
          if (!pin) return;
        }
        const res = await this._hass.callWS({ type: 'chatassistant/friends/accept', code, shared, ...(pin ? { pin } : {}) });
        caToast(root, caT('{0} ist jetzt dein Freund.', res.friend.name), 'success');
      }
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  async _friendMenu(friendId) {
    const root = this.shadowRoot;
    const room = this._roomFriends().find((f) => f.friend_id === friendId);
    const st = this._stations.find((s) => s.friend_id === friendId) || (room && { name: room.name, device_name: room.name, shared: room.shared });
    if (!st) return;
    const options = [{ value: 'rename', label: caT('Umbenennen') }];
    if (!room && !st.shared) options.push({ value: 'share', label: caT('In gemeinsame Kontakte verschieben') });
    if (!room) options.push({ value: 'visibility', label: caT('Online-Status für diesen Freund') });
    if (st.station_id || (!room && friendId)) options.push({ value: 'mute', label: caT('🔕 Stummschalten / Benachrichtigungen') });
    options.push({ value: 'remove', label: caT('Entfernen') });
    const act = await caDialog(root, { title: st.name, confirmText: caT('Weiter'), options });
    if (!act) return;
    try {
      if (act === 'rename') {
        const name = await caDialog(root, { title: caT('Umbenennen'), confirmText: caT('Speichern'), input: { value: st.device_name || st.name } });
        if (name) await this._hass.callWS({ type: 'chatassistant/friends/update', friend_id: friendId, name });
      } else if (act === 'share') {
        if (await caDialog(root, { title: caT('Gemeinsam nutzen?'), message: caT('{0} sehen dann alle im Haus, und Anrufe klingeln überall. Zurück geht es nicht.', st.name), confirmText: caT('Verschieben') })) {
          await this._hass.callWS({ type: 'chatassistant/friends/update', friend_id: friendId, shared: true });
        }
      } else if (act === 'visibility') {
        const vis = await caDialog(root, {
          title: caT('Sichtbarkeit für {0}', st.name),
          message: caT('Lege fest, ob dieser Freund deinen Online-Status sehen darf.'),
          options: [
            { value: 'follow_hub', label: caT('Wie Haus-Einstellung (Standard)') },
            { value: 'hide', label: caT('👻 Online-Status immer verbergen') },
            { value: 'allow', label: caT('🟢 Immer erlauben (außer bei global Unsichtbar)') },
          ],
          confirmText: caT('Speichern'),
        });
        if (vis) {
          await this._hass.callWS({ type: 'chatassistant/friends/update', friend_id: friendId, visibility: vis });
          caToast(root, caT('Sichtbarkeit gespeichert.'), 'success');
        }
      } else if (act === 'mute') {
        const target = st.station_id || `friend_${friendId}`;
        await this._muteContactPrompt(target, st.name);
      } else if (act === 'remove') {
        const msg = room
          ? caT('{0} wird aus deinen Freunden gelöscht. Der Raum-Code bleibt auf diesem Gerät, bis du den Raum verlässt.', st.name)
          : caT('{0} wird hier und beim anderen Home Assistant gelöscht. Für neue Anrufe braucht ihr wieder einen Einladungscode.', st.name);
        if (await caDialog(root, { title: caT('Freund entfernen?'), message: msg, confirmText: caT('Entfernen'), danger: true })) {
          await this._hass.callWS({ type: 'chatassistant/friends/remove', friend_id: friendId });
        }
      }
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  _txTitle(item) {
    return String((item && item.title) || caT('Gespräch')).replace(/^Gespräch\s+/, '');
  }

  _txWhen(item) {
    const t = Number(item && item.started) || 0;
    if (!t) return '';
    const d = new Date(t > 1e12 ? t : t * 1000);
    return `${caMsgDayLabel(d)}, ${caFmt({ hour: '2-digit', minute: '2-digit' }).format(d)}`;
  }

  _txDuration(item) {
    const a = Number(item && item.started) || 0;
    const b = Number(item && item.ended) || 0;
    return a && b > a ? caDuration(Math.round(b - a)) : '';
  }

  _txItemHtml(item, compact = false) {
    const meta = [this._txWhen(item), this._txDuration(item), `${item.lines || 0} ${item.lines === 1 ? caT('Zeile') : caT('Zeilen')}`].filter(Boolean).join(' · ');
    const preview = (item.preview || []).slice(0, compact ? 2 : 3);
    return `
      <div class="ca-tx-item" data-file="${this._escape(item.filename)}" role="button" tabindex="0" aria-label="${caT('Protokoll {0} öffnen', this._escape(this._txTitle(item)))}">
        <div class="ca-tx-head">
          <span class="ca-tx-icon"><ha-icon icon="${item.conference ? 'mdi:account-group' : 'mdi:text-box-outline'}"></ha-icon></span>
          <div class="ca-tx-titles">
            <div class="ca-tx-title">${this._escape(this._txTitle(item))}</div>
            <div class="ca-tx-meta">${item.partial ? '<span class="ca-tag">Teil</span> ' : ''}${item.test ? '<span class="ca-tag">Test</span> ' : ''}${item.brainstorm ? `<span class="ca-tag" title="${caT('In Brainstorm übernommen')}">💡 ${Number(item.brainstorm)}</span> ` : ''}${this._escape(meta)}</div>
          </div>
          <button class="ca-icon-btn ghost ca-tx-dl" data-file="${this._escape(item.filename)}" title="${caT('Herunterladen')}" aria-label="${caT('Protokoll herunterladen')}"><ha-icon icon="mdi:download"></ha-icon></button>
          ${!compact && this._hass && this._hass.user && this._hass.user.is_admin ? `<button class="ca-icon-btn ghost ca-tx-del" data-file="${this._escape(item.filename)}" title="${caT('Löschen')}" aria-label="${caT('Protokoll löschen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>` : ''}
        </div>
        ${preview.length ? `<div class="ca-tx-preview">${preview.map((line) => {
          const i = line.indexOf(': ');
          return i > 0 ? `<div><b>${this._escape(line.slice(0, i))}:</b> ${this._escape(line.slice(i + 2))}</div>` : `<div>${this._escape(line)}</div>`;
        }).join('')}</div>` : ''}
      </div>`;
  }

  _lastTranscriptHtml() {
    const last = (this._transcripts || [])[0];
    if (!last) return '';
    return `<div class="ca-section-title"><span>${caT('Letztes Protokoll')}</span><button class="ca-link" id="btnAllTranscripts">${caT('Alle anzeigen')}</button></div>${this._txItemHtml(last, true)}`;
  }

  _transcriptsTabHtml() {
    const all = this._transcripts || [];
    const q = (this._txFilter || '').trim().toLowerCase();
    const list = q ? all.filter((t) => [t.title, ...(t.names || []), ...(t.preview || [])].join(' ').toLowerCase().includes(q)) : all;
    return `
      <div class="ca-note"><ha-icon icon="mdi:closed-caption-outline"></ha-icon><span>${caT('Im Gespräch auf')} <b>CC</b> ${caT('tippen: Nach Zustimmung aller wird mitgeschrieben. Jedes Protokoll lässt sich hier ansehen, herunterladen (Text, Markdown, Untertitel) und vom KI-Assistenten auswerten.')}</span></div>
      ${all.length > 4 ? `<input type="search" class="ca-search" id="txSearch" placeholder="${caT('Protokolle durchsuchen …')}" aria-label="${caT('Protokolle durchsuchen')}" value="${this._escape(this._txFilter || '')}" />` : ''}
      <div class="ca-list">
        ${this._transcriptsLoaded === false ? `<div class="ca-empty"><ha-icon icon="mdi:timer-sand"></ha-icon><div>${caT('Lädt …')}</div></div>` : ''}
        ${list.length ? list.map((t) => this._txItemHtml(t)).join('') : (this._transcriptsLoaded !== false ? `<div class="ca-empty"><ha-icon icon="mdi:text-box-outline"></ha-icon><div>${q ? caT('Nichts gefunden.') : caT('Noch keine Protokolle.')}</div></div>` : '')}
      </div>`;
  }

  _historyTabHtml() {
    const server = Boolean(this._callLog && this._callLog.enabled);
    // A long call log costs seconds on a phone; show it in steps (D9)
    const all = this._historyItems();
    const shown = Math.min(this._historyShown || 50, 1000);
    const list = all.slice(0, shown);
    const count = list.length;
    const more = all.length > shown;
    const title = server ? (this._callLog.everything ? caT('Anrufe im Haushalt') : caT('Deine Anrufe auf allen Geräten')) : caT('Anrufe auf diesem Gerät');
    return `
      <div class="ca-section-title"><span>${title}</span>${count && !server ? `<button class="ca-link" id="btnClearHistory">${caT('Leeren')}</button>` : ''}</div>
      <div class="station-list">
            ${count === 0 ? `
              <div class="ca-empty"><ha-icon icon="mdi:phone-clock"></ha-icon><div>${caT('Noch keine Anrufe.')}</div></div>
            ` : list.map((h) => {
              const d = new Date(h.timestamp);
              const dateStr = caFmt({ hour: '2-digit', minute: '2-digit' }).format(d);
              const dayStr = caMsgDayLabel(d);
              let statusLabel = caT('Angenommen');
              if (h.status === 'missed') statusLabel = caT('Verpasst');
              else if (h.status === 'rejected') statusLabel = caT('Abgelehnt');
              else if (h.status === 'no_answer') statusLabel = caT('Nicht erreicht');
              else if (h.status === 'quick_reply') statusLabel = caT('Schnellantwort');
              else if (h.status === 'claimed') statusLabel = caT('Anderswo angenommen');

              const hasSnap = Boolean(h.snapshotUrl || h.snapshotData);
              const snapSrc = this._snapshotSrc(h);

              return `
                <div class="history-item" data-id="${this._escape(h.id)}" style="flex-direction: column; align-items: stretch; gap: 6px;">
                  <div class="hist-row">
                    <div class="hist-main">
                      ${hasSnap ? `
                        <div class="history-thumb-wrap" data-snap-id="${this._escape(h.id)}" title="${caT('Klicken für Großansicht')}">
                          ${snapSrc ? `<img src="${snapSrc}" class="history-thumb" alt="${caT('Schnappschuss')}" />` : ''}
                          <div class="thumb-badge"><ha-icon class="ca-i" icon="mdi:magnify"></ha-icon></div>
                        </div>
                      ` : `
                        <div class="history-icon-circle ${h.mode}">
                          <ha-icon icon="${h.conference ? 'mdi:account-group' : (h.phone ? 'mdi:phone-classic' : (h.mode === 'video' ? 'mdi:video' : 'mdi:microphone'))}"></ha-icon>
                        </div>
                      `}
                      <div class="hist-text">
                        <div class="hist-name">
                          ${this._escape(h.peerName)}
                        </div>
                        <div class="hist-when">
                          ${caT('{0} um {1}', dayStr, dateStr)} ${h.duration > 0 ? `• ${caDuration(h.duration)}` : ''}
                        </div>
                      </div>
                    </div>
                    <div class="hist-meta">
                      <span class="history-badge ${h.status}">
                        ${statusLabel}
                      </span>
                      ${h.transcriptFile ? `
                        <button class="chip-btn btn-transcript" data-id="${this._escape(h.id)}" title="${caT('Gesprächsprotokoll öffnen')}">
                          <ha-icon icon="mdi:text-box-outline"></ha-icon> ${caT('Protokoll{0}', h.transcriptPartial ? ' (Teil)' : '')}
                        </button>
                      ` : ''}
                      ${hasSnap ? `
                        <button class="btn-snap-view" data-snap-id="${this._escape(h.id)}" title="${caT('Großansicht öffnen')}" style="background: none; border: none; cursor: pointer; font-size: 0.95rem; padding: 3px 6px; color: var(--ca-subtext);" aria-label="${caT('Großansicht öffnen')}">
                          <ha-icon icon="mdi:image-outline"></ha-icon>
                        </button>
                      ` : ''}
                      ${server && h.ownRecord && h.recordId ? `
                        <button class="btn-del-log" data-rec-id="${this._escape(h.recordId)}" title="${caT('Eigenen Eintrag löschen (DSGVO Art. 17)')}" style="background: none; border: none; cursor: pointer; font-size: 0.92rem; padding: 3px 6px; color: var(--ca-subtext);" aria-label="${caT('Eigenen Eintrag löschen')}">
                          <ha-icon icon="mdi:delete-outline"></ha-icon>
                        </button>
                      ` : ''}
                    </div>
                  </div>
                  ${h.summary ? `
                    <div class="ca-summary-box">
                      <div class="ca-summary-header">
                        <span class="ca-summary-badge"><ha-icon class="ca-i" icon="mdi:creation"></ha-icon> ${caT('KI-Zusammenfassung')}</span>
                      </div>
                      <div class="ca-summary-text">${this._escape(h.summary)}</div>
                    </div>
                  ` : ''}
                </div>
              `;
            }).join('')}
      </div>
      ${more ? `<button class="ca-link" id="btnHistoryMore" style="display:block;margin:10px auto;">${caT('Ältere Anrufe anzeigen ({0} weitere)', Math.min(all.length - shown, 100))}</button>` : ''}`;
  }

  _settingsTabHtml(remoteStations) {
    const remote = remoteStations[0];
    return `
      <div class="ca-section-title"><span>${caT('Dieses Gerät')}</span></div>
      <div class="ca-set-group">
        <div class="ca-set-row">
          <ha-icon icon="mdi:map-marker-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Name')}</div><small>${this._escape(this._stationName)}</small></div>
          <button class="chip-btn" id="btnRenameSettings">${caT('Ändern')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="${this._presenceIcon(this._presence)}"></ha-icon>
          <div class="ca-set-text"><div>${caT('Präsenzstatus (Dieses Gerät)')}</div><small>${this._escape(this._presenceLabel(this._presence))}${this._presenceUntil ? ` ${caUntilLabel(this._presenceUntil)}` : ''}</small></div>
          <button class="chip-btn" id="btnPresenceSettings">${caT('Ändern')}</button>
        </div>
        ${this._hass && this._hass.user && this._hass.user.is_admin ? `
          <div class="ca-set-row">
            <ha-icon icon="${this._presenceIcon(this._hubPresence)}"></ha-icon>
            <div class="ca-set-text"><div>${caT('Präsenzstatus nach außen (Hub)')}</div><small>${this._escape(this._presenceLabel(this._hubPresence))}${this._hubPresenceUntil ? ` ${caUntilLabel(this._hubPresenceUntil)}` : ''}</small></div>
            <button class="chip-btn" id="btnHubPresenceSettings">${caT('Ändern')}</button>
          </div>` : ''}
        <div class="ca-set-row">
          <ha-icon icon="${this._isDnd ? 'mdi:bell-sleep' : 'mdi:bell-ring-outline'}"></ha-icon>
          <div class="ca-set-text"><div>${caT('Nicht stören')}</div><small>${this._isDnd ? caT('An {0} – Anrufe erreichen dieses Gerät nicht', caUntilLabel(this._dndUntil)) : caT('Aus')}</small></div>
          <button class="chip-btn ${this._isDnd ? 'dnd-active' : ''}" id="btnDndSettings" aria-pressed="${this._isDnd}">${this._isDnd ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="${this._quiet ? 'mdi:bell-off-outline' : 'mdi:bell-outline'}"></ha-icon>
          <div class="ca-set-text"><div>${caT('Lautlos')}</div><small>${this._quiet ? caT('An {0} – Anrufe kommen ohne Ton an', caUntilLabel(this._quietUntil)) : caT('Aus – Anrufe klingeln, Echo sagt an, Push mit Ton')}</small></div>
          <button class="chip-btn ${this._quiet ? 'dnd-active' : ''}" id="btnQuietSettings" aria-pressed="${this._quiet}">${this._quiet ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:tune-vertical"></ha-icon>
          <div class="ca-set-text"><div>${caT('Mikrofon & Ton')}</div><small>${caT('Klingeltöne, Echo- und Rauschunterdrückung, Mikrofontest')}</small></div>
          <button class="chip-btn" id="btnOpenAudioModal">${caT('Öffnen')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:account-voice"></ha-icon>
          <div class="ca-set-text"><div>${caT('Transkription testen')}</div><small>${caT('Sprechen oder tippen, zwischen bis zu 3 Personen wechseln und als Protokoll speichern')}</small></div>
          <button class="chip-btn" id="btnTxTest">${caT('Öffnen')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:monitor-dashboard"></ha-icon>
          <div class="ca-set-text"><div>${caT('Türklingel auf allen HA-Seiten')}</div><small>${caGlobalDoorbellEnabled(this._stationId) ? caT('Aktiv – das Vollbild-Overlay öffnet auch außerhalb von ChatAssistant') : caT('Aus – Overlay nur, solange ChatAssistant geöffnet ist')}</small></div>
          <button class="chip-btn ${caGlobalDoorbellEnabled(this._stationId) ? 'dnd-active' : ''}" id="btnGlobalDoorbell" aria-pressed="${caGlobalDoorbellEnabled(this._stationId)}">${caGlobalDoorbellEnabled(this._stationId) ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:phone-ring-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Anruf auf anderen Seiten')}</div><small>${caRingStyle() === 'full' ? caT('Vollbild – der Anruf deckt die Seite ab, bis du reagierst') : caT('Kleine Karte oben rechts – die Seite bleibt bedienbar')}</small></div>
          <button class="chip-btn" id="btnRingStyle">${caRingStyle() === 'full' ? caT('Kleine Karte') : caT('Vollbild')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:account-circle-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Profilbild beim Anruf')}</div><small>${caRingPhotoEnabled() ? caT('An – das Bild der HA-Person des Anrufers, sonst Initialen') : caT('Aus – immer Initialen')}</small></div>
          <button class="chip-btn ${caRingPhotoEnabled() ? 'dnd-active' : ''}" id="btnRingPhoto" aria-pressed="${caRingPhotoEnabled()}">${caRingPhotoEnabled() ? caT('Ausschalten') : caT('Einschalten')}</button>
        </div>
        <div class="ca-set-row">
          <ha-icon icon="mdi:shield-account-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('🛡️ Datenschutz & Transparenz')}</div><small>${caT('Aktive Dienste, Speicherfristen & DSGVO-Datenexport')}</small></div>
          <button class="chip-btn" id="btnOpenPrivacyModal">${caT('Öffnen')}</button>
        </div>
        ${this._statsBackendOn() ? `
          <div class="ca-set-row">
            <ha-icon icon="mdi:chart-bar"></ha-icon>
            <div class="ca-set-text"><div>${caT('Reiter „Statistik“')}</div><small>${this._showStatsTab ? caT('Wird auf diesem Gerät angezeigt') : caT('Auf diesem Gerät ausgeblendet')}</small></div>
            <button class="chip-btn" id="btnStatsTab" aria-pressed="${this._showStatsTab}">${this._showStatsTab ? caT('Ausblenden') : caT('Anzeigen')}</button>
          </div>` : ''}
      </div>
      <div class="ca-section-title"><span>${caT('Freunde & Remote')}</span></div>
      <div class="ca-set-group">
        <div class="ca-set-row">
          <ha-icon icon="mdi:shield-key-outline"></ha-icon>
          <div class="ca-set-text"><div>${caT('Raum-Code')}</div><small>${this._roomId ? `${this._escape(this._roomName || caT('Kumpel'))} · ${this._roomPartnerOnline ? 'verbunden' : (this._roomRelayBroken ? caT('Vermittlung gestört') : 'wartet')}` : caT('Anonym mit Freunden verbinden, ohne URL oder IP')}</small></div>
          <button class="chip-btn" id="btnOpenRoomModal">${this._roomId ? caT('Verwalten') : caT('Einrichten')}</button>
        </div>
        ${remote ? `
          <div class="ca-set-row">
            <ha-icon icon="mdi:web"></ha-icon>
            <div class="ca-set-text"><div>${this._escape(remote.name)}</div><small>${this._escape(this._stationState(remote).text)}</small></div>
            <button class="chip-btn" id="btnPingRemote">${caT('Prüfen')}</button>
          </div>
        ` : `
          <div class="ca-set-row">
            <ha-icon icon="mdi:web"></ha-icon>
            <div class="ca-set-text"><div>${caT('Kumpel über Home Assistant')}</div><small>${caT('Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren')}</small></div>
          </div>
        `}
      </div>
      ${this._myAddressesHtml()}`;
  }

  // ---------- Own addresses (v2.28.0) ----------
  // Nabu Casa, Tailscale, Cloudflare, DuckDNS … of this Home Assistant. Only
  // its own users see them; nothing goes to partners or friends.
  _myAddressesHtml() {
    if (!this._hass || !this._hass.user || !this._hass.user.is_admin) return '';
    if (this._myAddresses === undefined || this._myAddresses === null) this._loadMyAddresses();
    const KIND = {
      nabu_casa: ['mdi:cloud-outline', caT('Nabu Casa')],
      tailscale: ['mdi:vpn', caT('Tailscale')],
      cloudflare: ['mdi:cloud-lock-outline', caT('Cloudflare-Tunnel')],
      duckdns: ['mdi:dns-outline', 'DuckDNS'],
      custom: ['mdi:link-variant', caT('Eigene Adresse')],
      local: ['mdi:home-outline', caT('Im Heimnetz')],
    };
    const SOURCE = { manual: caT('selbst eingetragen'), external_url: caT('aus den Netzwerk-Einstellungen') };
    const list = Array.isArray(this._myAddresses) ? this._myAddresses : null;
    let rows;
    if (!list) {
      rows = `<div class="ca-set-row"><ha-icon icon="mdi:magnify"></ha-icon><div class="ca-set-text"><div>${caT('Adressen werden gesucht …')}</div></div></div>`;
    } else if (!list.length) {
      rows = `<div class="ca-set-row"><ha-icon icon="mdi:link-off"></ha-icon><div class="ca-set-text"><div>${caT('Keine Adresse gefunden')}</div><small>${caT('Eigene Adressen unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Remote eintragen')}</small></div></div>`;
    } else {
      rows = list.map((a, i) => {
        const [icon, label] = KIND[a.kind] || KIND.custom;
        const extra = SOURCE[a.source] ? ` · ${SOURCE[a.source]}` : '';
        return `
          <div class="ca-set-row">
            <ha-icon icon="${icon}"></ha-icon>
            <div class="ca-set-text"><div>${this._escape(label)}<span class="ca-addr-src">${this._escape(extra)}</span></div><small class="mono ca-addr-url">${this._escape(a.url)}</small></div>
            <button class="chip-btn" data-copy-addr="${i}" aria-label="${caT('{0} kopieren', this._escape(label))}">${caT('Kopieren')}</button>
          </div>`;
      }).join('');
    }
    return `
      <div class="ca-section-title"><span>${caT('Deine Adressen')}</span><small class="ca-addr-note"><ha-icon icon="mdi:eye-lock-outline"></ha-icon> ${caT('nur für dich sichtbar')}</small></div>
      <div class="ca-set-group" id="myAddresses">${rows}</div>`;
  }

  async _loadMyAddresses() {
    if (!this._hass || !this._hass.user || !this._hass.user.is_admin) return;
    if (this._myAddressesLoading || !this._hass || !this._hass.connection) return;
    this._myAddressesLoading = true;
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: 'chatassistant/my_addresses' });
      this._myAddresses = (res && res.addresses) || [];
    } catch (err) {
      if (!err || err.code !== 'unauthorized') {
        console.warn('[ChatAssistant] Addresses not available');
      }
      this._myAddresses = this._myNabuUrl ? [{ kind: 'nabu_casa', source: '', url: this._myNabuUrl }] : [];
    } finally {
      this._myAddressesLoading = false;
    }
    const box = this.shadowRoot && this.shadowRoot.getElementById('myAddresses');
    if (box) {
      const tpl = document.createElement('template');
      tpl.innerHTML = this._myAddressesHtml();
      const fresh = tpl.content.getElementById('myAddresses');
      if (fresh) box.replaceWith(fresh);
      this._bindMyAddresses();
    }
  }

  _bindMyAddresses() {
    this.shadowRoot.querySelectorAll('[data-copy-addr]').forEach((btn) => {
      btn.onclick = () => {
        const a = (this._myAddresses || [])[Number(btn.dataset.copyAddr)];
        if (a) caCopy(this.shadowRoot, a.url, caT('Adresse'));
      };
    });
  }

  _privacyModalHtml() {
    const ov = this._privacyOverview;
    const iceLabels = {
      no_google: caT('Ohne Google STUN (nur Cloudflare & HA-TURN)'),
      local_or_own_turn: caT('Nur lokales LAN & eigener TURN (kein öffentliches STUN)'),
      all: caT('Alle STUN/TURN-Server (inkl. Google STUN)'),
    };
    const ret = (ov && ov.retention) || {};
    const tog = (ov && ov.privacy_toggles) || {};
    const svcs = (ov && ov.external_services) || [];
    const days = (v) => (v === 0 ? caT('Unbegrenzt') : caT('{0} Tage', v));
    return `
      <div class="modal-backdrop" id="privacyModalBackdrop">
        <div class="modal-box">
          <div class="modal-title">
            <span><ha-icon class="ca-i" icon="mdi:shield-account-outline"></ha-icon> ${caT('Datenschutz & Transparenz')}</span>
            <button id="btnClosePrivacyModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
          <div class="modal-desc">
            ${caT('Übersicht der aktiven Dienste, Löschfristen und DSGVO-Rechte auf dieser Home-Assistant-Instanz (ohne Klartext-URLs).')}
          </div>
          ${!ov ? `
            <div class="ca-empty" style="padding: 18px;"><ha-icon icon="mdi:timer-sand"></ha-icon><div>${caT('Lädt Übersicht …')}</div></div>
          ` : `
            <div class="ca-dev-box">
              <div class="dsp-label"><ha-icon class="ca-i" icon="mdi:clock-outline"></ha-icon> ${caT('Speicherfristen & Automatik')}</div>
              <div style="font-size: 0.78rem; color: var(--ca-subtext); line-height: 1.55;">
                ${caT('• WebRTC ICE/STUN:')} <b>${this._escape(iceLabels[ov.ice_privacy_mode] || ov.ice_privacy_mode)}</b><br>
                ${caT('• Präsenz (Hub / Abwesend):')} <b>${this._escape(ov.presence_mode || 'online')}</b> (${this._escape(ov.away_behavior || 'ring_silent')})<br>
                ${caT('• Anrufbuch:')} <b>${days(ret.call_log_days ?? 90)}</b> ${caT('· Schnappschüsse:')} <b>${days(ret.snapshot_retention_days ?? 14)}</b> ${caT('· Protokolle:')} <b>${days(ret.transcript_retention_days ?? 30)}</b><br>
                ${caT('• Auto-Schnappschuss:')} <b>${ret.auto_snapshot_on_call ? caT('An') : caT('Aus')}</b> ${caT('· Lesebestätigungen:')} <b>${tog.messenger_send_read_receipts ? caT('An') : caT('Aus')}</b> · Sensor-Schutz: <b>${tog.summary_sensor_privacy ? caT('An') : caT('Aus')}</b> · Anonymisierte Hinweise: <b>${tog.anonymize_notifications ? caT('An') : caT('Aus')}</b>
              </div>
            </div>
            <div class="ca-dev-box">
              <div class="dsp-label"><ha-icon class="ca-i" icon="mdi:server-network-outline"></ha-icon> ${caT('Aktive Verbindungen & Module')}</div>
              <div style="font-size: 0.78rem; color: var(--ca-subtext); line-height: 1.55;">
                ${svcs.map((s) => `• <b>${this._escape(s.name)}</b>: ${s.active ? caT('Aktiv') : caT('Aus')}${s.providers && s.providers.length ? ` (${this._escape(s.providers.join(', '))})` : ''}${s.friend_count != null ? caT(' · {0} Kontakte (URLs verschlüsselt)', s.friend_count) : ''}`).join('<br>')}
              </div>
            </div>
          `}
          <div style="display: flex; flex-direction: column; gap: 8px; margin-top: 4px;">
            <button id="btnExportMyData" class="btn-success" style="width: 100%; justify-content: center; font-size: 0.82rem;">
              <ha-icon icon="mdi:download-outline"></ha-icon> ${caT('Meine Daten herunterladen (DSGVO Art. 15)')}
            </button>
            ${this._hass && this._hass.user && this._hass.user.is_admin ? `
              <button id="btnDownloadDiagnostics" class="chip-btn" style="width: 100%; justify-content: center; font-size: 0.8rem;">
                <ha-icon icon="mdi:bug-check-outline"></ha-icon> ${caT('Diagnose-Paket (anonymisiert) herunterladen')}
              </button>
            ` : ''}
            <button id="btnClearLocalData" class="chip-btn" style="width: 100%; justify-content: center; font-size: 0.8rem; color: var(--ca-red);">
              <ha-icon icon="mdi:delete-sweep-outline"></ha-icon> ${caT('Lokale Gerätedaten (Browser) löschen')}
            </button>
          </div>
          <div style="font-size: 0.72rem; color: var(--ca-subtext); margin-top: 6px; text-align: center;">
            ${caT('Administratoren können Speicherfristen & STUN/TURN unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Datenschutz anpassen.')}
          </div>
        </div>
      </div>`;
  }

  async _loadPrivacyOverview() {
    if (!this._hass) return;
    try {
      this._privacyOverview = await this._hass.callWS({ type: 'chatassistant/privacy/overview' });
    } catch (err) {
      this._privacyOverview = { error: true, retention: {}, privacy_toggles: {}, external_services: [] };
    }
    if (this._isPrivacyModalOpen) this._updateView();
  }

  _bindPrivacyModal() {
    const closeBtn = this.shadowRoot.getElementById('btnClosePrivacyModal');
    if (closeBtn) closeBtn.onclick = () => { this._isPrivacyModalOpen = false; this._updateView(); };
    const backdrop = this.shadowRoot.getElementById('privacyModalBackdrop');
    if (backdrop) {
      backdrop.onclick = (e) => {
        if (e.target === backdrop) { this._isPrivacyModalOpen = false; this._updateView(); }
      };
    }
    const exportBtn = this.shadowRoot.getElementById('btnExportMyData');
    if (exportBtn) {
      exportBtn.onclick = async () => {
        if (!this._hass) return;
        exportBtn.disabled = true;
        try {
          const data = await this._hass.callWS({ type: 'chatassistant/privacy/export_my_data' });
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `chatassistant-dsgvo-export-${new Date().toISOString().slice(0, 10)}.json`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
          caToast(this.shadowRoot, caT('DSGVO-Datenexport heruntergeladen.'), 'success', 3500);
        } catch (err) {
          caToast(this.shadowRoot, caT('Export fehlgeschlagen.'), 'error');
        } finally {
          exportBtn.disabled = false;
        }
      };
    }
    const diagBtn = this.shadowRoot.getElementById('btnDownloadDiagnostics');
    if (diagBtn) {
      diagBtn.onclick = async () => {
        if (!this._hass) return;
        diagBtn.disabled = true;
        try {
          const data = await this._hass.callWS({ type: 'chatassistant/privacy/diagnostics' });
          const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `chatassistant-diagnostics-anonym-${new Date().toISOString().slice(0, 10)}.json`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
          caToast(this.shadowRoot, caT('Anonymisiertes Diagnose-Paket heruntergeladen.'), 'success', 3500);
        } catch (err) {
          caToast(this.shadowRoot, caT('Diagnose-Export fehlgeschlagen.'), 'error');
        } finally {
          diagBtn.disabled = false;
        }
      };
    }
    const clearBtn = this.shadowRoot.getElementById('btnClearLocalData');
    if (clearBtn) {
      clearBtn.onclick = async () => {
        const ok = await caDialog(this.shadowRoot, {
          title: caT('Lokale Gerätedaten löschen?'),
          message: caT('Entfernt gespeicherte Verlaufs-, Audio- und Gerätedaten aus diesem Browser (Home Assistant bleibt unberührt).'),
          confirmText: caT('Löschen'),
          danger: true,
        });
        if (!ok) return;
        try {
          const keys = Object.keys(window.localStorage || {}).filter((k) => k.startsWith('chatassistant_') || k.startsWith('ca_'));
          keys.forEach((k) => window.localStorage.removeItem(k));
        } catch (_err) { /* ignore storage restrictions */ }
        this._callHistory = [];
        this._isPrivacyModalOpen = false;
        this._updateView();
        caToast(this.shadowRoot, caT('Lokale Browser-Daten gelöscht.'), 'success', 3500);
      };
    }
  }

  // ---------- Call log & statistics (v2.22.0) ----------
  // Call log or messenger counter switched on in the integration options
  _statsBackendOn() {
    return Boolean(this._callLog && (this._callLog.enabled || (this._callLog.messages && this._callLog.messages.enabled)));
  }

  _statsAvailable() {
    return this._statsBackendOn() && this._showStatsTab;
  }

  _callLogMe() {
    return {
      stationId: this._stationId,
      userId: this._hass && this._hass.user ? this._hass.user.id : null,
      everything: Boolean(this._callLog && this._callLog.everything),
    };
  }

  async _loadCallLog() {
    if (!this._hass || this._callLogLoading) return;
    this._callLogLoading = true;
    const before = this._callLogKey();
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/call_log/list', station_id: this._stationId, limit: 10000 });
      this._callLog = res || { enabled: false, records: [] };
      if (this._callLog.enabled) await this._importCallHistoryOnce();
    } catch (err) {
      // Older backend or the station is not registered yet
      if (!this._callLog) this._callLog = { enabled: false, records: [] };
    } finally {
      this._callLogLoading = false;
    }
    if (this._currentTab === 'stats' && !this._statsAvailable()) this._currentTab = 'stations';
    // Opening a tab already drew the list; draw again only if the log changed (D9)
    const changed = this._callLogKey() !== before;
    if (changed && !this._call && ['history', 'stats', 'stations', 'phone'].includes(this._currentTab)) this._queueView();
  }

  // Data that arrives in the background (stations, call log, friends,
  // transcripts) is drawn once per frame instead of once per answer (D9)
  _queueView() {
    if (this._viewQueued) return;
    this._viewQueued = true;
    requestAnimationFrame(() => {
      this._viewQueued = false;
      // A call may have started meanwhile; its view must not be rebuilt
      if (!this._call) this._updateView();
    });
  }

  _callLogKey() {
    const log = this._callLog;
    if (!log) return '';
    const recs = log.records || [];
    const first = recs[0] || {};
    const last = recs[recs.length - 1] || {};
    return [log.enabled, log.everything, recs.length, first.id, first.ended, first.transcript_file, last.id].join('|');
  }

  // The calls this browser remembered before v2.22.0 go to Home Assistant once
  async _importCallHistoryOnce() {
    const flag = `chatassistant_call_log_imported_${this._stationId}`;
    if (safeGetStorage(flag, '') === '1') return;
    const items = (this._callHistory || [])
      .filter((h) => h.status !== 'quick_reply' && h.timestamp)
      .map((h) => ({
        // Local entries carry the end of the call
        timestamp: h.timestamp - (h.duration || 0) * 1000,
        peerName: h.peerName,
        mode: h.mode,
        status: h.status,
        duration: h.duration || 0,
      }));
    try {
      if (items.length) {
        const res = await this._hass.callWS({ type: 'chatassistant/call_log/add', station_id: this._stationId, items: items.slice(0, 200) });
        if (res && res.added) {
          const again = await this._hass.callWS({ type: 'chatassistant/call_log/list', station_id: this._stationId, limit: 10000 });
          if (again) this._callLog = again;
        }
      }
      safeSetStorage(flag, '1');
    } catch (err) {
      // Try again on the next load
    }
  }

  // Call list: the call log from Home Assistant, completed with what only
  // this device has (snapshots, transcript links, AI summaries)
  _historyItems() {
    if (!this._callLog || !this._callLog.enabled) return this._callHistory || [];
    const me = this._callLogMe();
    const local = [...(this._callHistory || [])];
    const items = (this._callLog.records || []).map((r) => {
      const v = caCallView(r, me);
      const ownRecord = Boolean(r.participants && r.participants.some((p) => !p.remote && (p.id === me.stationId || (me.userId && p.user_id === me.userId))));
      const end = (r.ended || r.started) * 1000;
      const idx = local.findIndex((h) => Math.abs((h.timestamp || 0) - end) < 15000);
      if (idx >= 0) {
        const h = local.splice(idx, 1)[0];
        return { ...v, id: h.id, recordId: r.id, ownRecord, snapshotUrl: h.snapshotUrl, snapshotData: h.snapshotData, transcriptFile: r.transcript_file || h.transcriptFile, transcriptLines: r.transcript_lines || h.transcriptLines || 0, transcriptPartial: h.transcriptPartial, summary: h.summary };
      }
      return { ...v, recordId: r.id, ownRecord };
    });
    const rest = local.filter((h) => h.status === 'quick_reply');
    return [...items, ...rest].sort((a, b) => b.timestamp - a.timestamp);
  }

  _statsTabHtml() {
    const me = this._callLogMe();
    const callsOn = Boolean(this._callLog.enabled);
    if (!callsOn) me.everything = false;
    const scope = me.everything ? this._statsScope : 'me';
    const st = caCallStats(callsOn ? (this._callLog.records || []) : [], me, this._statsPeriod, scope);
    const messages = this._statsMessagesHtml();
    const callable = (id) => this._stations.some((s) => s.station_id === id && s.status !== 'offline');
    const periodBtns = CA_STATS_PERIODS.map((p) => `<button class="st-seg ${p.id === st.period.id ? 'on' : ''}" data-period="${p.id}" aria-pressed="${p.id === st.period.id}">${p.label}</button>`).join('');
    const scopeBtns = me.everything ? `<div class="st-segs st-scope">
        <button class="st-seg ${scope === 'me' ? 'on' : ''}" data-scope="me" aria-pressed="${scope === 'me'}">Ich</button>
        <button class="st-seg ${scope === 'house' ? 'on' : ''}" data-scope="house" aria-pressed="${scope === 'house'}">${caT('Haushalt')}</button>
      </div>` : '';
    const head = `<div class="st-toolbar"><div class="st-segs" role="group" aria-label="${caT('Zeitraum')}">${periodBtns}</div>${scopeBtns}</div>`;
    if (!callsOn) return `${head}${messages || `<div class="ca-empty"><ha-icon icon="mdi:message-text-outline"></ha-icon><div>${caT('Noch keine Nachrichten gezählt.')}</div></div>`}`;
    if (st.empty) {
      return `${head}<div class="ca-empty"><ha-icon icon="mdi:chart-bar"></ha-icon><div>${caT('Im gewählten Zeitraum gab es keine Anrufe.')}</div></div>${this._statsQuietHtml(st, callable)}${messages}`;
    }
    const delta = st.delta == null ? '' : `<span class="st-delta ${st.delta >= 0 ? 'up' : 'down'}">${st.delta >= 0 ? '+' : ''}${st.delta} %</span>`;
    const kpi = (icon, label, value, sub = '') => `<div class="st-kpi"><ha-icon icon="${icon}"></ha-icon><div class="st-kpi-val">${value}</div><div class="st-kpi-label">${label}${sub}</div></div>`;
    const kpis = `<div class="st-kpis">
        ${kpi('mdi:timer-outline', caT('Gesprächszeit'), caTalk(st.total), delta ? ` ${delta}` : '')}
        ${kpi('mdi:phone-check-outline', caT('Gespräche'), st.calls, st.calls ? ` · Ø ${caTalk(st.avg)}` : '')}
        ${kpi('mdi:phone-missed-outline', caT('Verpasst'), st.missed, st.rate != null ? caT(' · {0} % angenommen', st.rate) : '')}
        ${kpi('mdi:bell-ring-outline', caT('Ø bis zur Annahme'), st.ring ? `${Math.round(st.ring)} s` : '–')}
      </div>`;
    const maxP = st.partners.length ? st.partners[0].seconds : 1;
    const partners = st.partners.length ? `<div class="ca-section-title"><span>${caT('Mit wem du sprichst')}</span></div>
      <div class="st-list">${st.partners.slice(0, 8).map((p, i) => `
        <div class="st-prow">
          <div class="st-rank">${i + 1}</div>
          <div class="st-pmain">
            <div class="st-pname">${this._escape(p.name)}</div>
            <div class="st-bar"><span style="width:${Math.max(3, Math.round((p.seconds / maxP) * 100))}%"></span></div>
            <div class="st-psub">${caTalk(p.seconds)} · ${p.calls} ${p.calls === 1 ? caT('Gespräch') : caT('Gespräche')}${p.missed ? caT(' · {0} verpasst', p.missed) : ''}</div>
          </div>
          ${callable(p.id) ? `<button class="st-call" data-call="${this._escape(p.id)}" data-name="${this._escape(p.name)}" title="${caT('{0} anrufen', this._escape(p.name))}" aria-label="${caT('{0} anrufen', this._escape(p.name))}"><ha-icon icon="mdi:phone"></ha-icon></button>` : ''}
        </div>`).join('')}</div>` : '';
    const maxB = Math.max(1, ...st.buckets.map((b) => b.seconds));
    const chart = `<div class="ca-section-title"><span>${caT('Gesprächszeit {0}', st.period.days && st.period.days <= 60 ? caT('pro Tag') : caT('pro Monat'))}</span></div>
      <div class="st-chart" role="img" aria-label="${caT('Gesprächszeit im Verlauf')}">${st.buckets.map((b) => `
        <div class="st-col" title="${this._escape(b.title || b.key)}: ${caTalk(b.seconds)}"><div class="st-colbar" style="height:${b.seconds ? Math.max(4, Math.round((b.seconds / maxB) * 100)) : 0}%"></div><div class="st-collabel">${this._escape(b.label)}</div></div>`).join('')}
      </div>`;
    const maxH = Math.max(1, ...st.heat.flat());
    const dayNames = caIsGerman() ? ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'] : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const heat = `<div class="ca-section-title"><span>${caT('Wann telefoniert wird')}</span></div>
      <div class="st-heat" role="img" aria-label="${caT('Gesprächszeit nach Wochentag und Uhrzeit')}">
        ${st.heat.map((row, d) => `<div class="st-hlabel">${dayNames[d]}</div>${row.map((sec, h) => `<div class="st-hcell" style="opacity:${sec ? 0.25 + 0.75 * (sec / maxH) : 0.07}" title="${caT('{0} {1}–{2} Uhr: {3}', dayNames[d], h, h + 1, caTalk(sec))}"></div>`).join('')}`).join('')}
        <div></div>${[0, 6, 12, 18].map((h) => `<div class="st-hhour" style="grid-column: span 6">${caT('{0} Uhr', h)}</div>`).join('')}
      </div>`;
    const kindLabels = { video: ['mdi:video', caT('Video')], audio: ['mdi:phone', caT('Audio')], conference: ['mdi:account-group', caT('Konferenz')], broadcast: ['mdi:bullhorn-outline', caT('Rundumruf')], remote: ['mdi:web', caT('Freunde & Remote')] };
    const kindTotal = Object.values(st.kinds).reduce((a, b) => a + b, 0) || 1;
    const kinds = `<div class="ca-section-title"><span>Anrufarten</span></div><div class="st-chips">${Object.entries(st.kinds).filter(([, n]) => n).map(([k, n]) => `<span class="st-chip"><ha-icon icon="${kindLabels[k][0]}"></ha-icon>${kindLabels[k][1]} <b>${Math.round((n / kindTotal) * 100)} %</b></span>`).join('')}</div>`;
    const devices = st.stations.length > 1 ? `<div class="ca-section-title"><span>${caT('Geräte')}</span></div><div class="st-chips">${st.stations.map((s) => `<span class="st-chip"><ha-icon icon="mdi:tablet"></ha-icon>${this._escape(s.name)} <b>${caTalk(s.seconds)}</b></span>`).join('')}</div>` : '';
    const records = [];
    if (st.longest) records.push(['mdi:trophy-outline', caT('Längstes Gespräch'), `${caTalk(st.longest.duration)} mit ${this._escape(st.longest.peerName)}`, new Date(st.longest.timestamp).toLocaleDateString(caLocale())]);
    if (st.streak > 1) records.push(['mdi:fire', caT('Längste Serie'), caT('{0} Tage am Stück telefoniert', st.streak), '']);
    if (st.biggest) records.push(['mdi:account-group', caT('Größte Konferenz'), caT('{0} Teilnehmer', st.biggest.record.participants.length), new Date(st.biggest.timestamp).toLocaleDateString(caLocale())]);
    const recordsHtml = records.length ? `<div class="ca-section-title"><span>Rekorde</span></div><div class="ca-set-group">${records.map(([icon, title, text, when]) => `
        <div class="ca-set-row"><ha-icon icon="${icon}"></ha-icon><div class="ca-set-text"><div>${title}</div><small>${text}${when ? ` · ${when}` : ''}</small></div></div>`).join('')}</div>` : '';
    return `${head}${kpis}${this._statsQuietHtml(st, callable)}${partners}${chart}${heat}${kinds}${devices}${messages}${recordsHtml}
      <div class="st-foot">${caT('Gespeichert in Home Assistant{0}.', this._callLog.retention_days ? caT(' für {0} Tage', this._callLog.retention_days) : '')}</div>`;
  }

  // Messenger counter, administrators only (v2.23.0)
  _statsMessagesHtml() {
    const info = this._callLog && this._callLog.messages;
    if (!info || !info.enabled) return '';
    const ms = caMsgStats(info.days, this._statsPeriod);
    const title = `<div class="ca-section-title"><span>${caT('Nachrichten (alle Messenger)')}</span></div>`;
    if (ms.empty) return `${title}<div class="st-foot st-left">${caT('Im gewählten Zeitraum wurden keine Nachrichten gezählt. Gezählt wird ab dem Einschalten.')}</div>`;
    const delta = ms.delta == null ? '' : ` <span class="st-delta ${ms.delta >= 0 ? 'up' : 'down'}">${ms.delta >= 0 ? '+' : ''}${ms.delta} %</span>`;
    const fmt = (n) => Number(n).toLocaleString(caLocale());
    const max = ms.chats.length ? ms.chats[0].total : 1;
    const label = (m) => (CA_MESSENGER_MODULES[m] && CA_MESSENGER_MODULES[m].label) || m;
    return `${title}
      <div class="st-kpis">
        <div class="st-kpi"><ha-icon icon="mdi:message-text-outline"></ha-icon><div class="st-kpi-val">${fmt(ms.total)}</div><div class="st-kpi-label">${caT('Nachrichten{0}', delta)}</div></div>
        <div class="st-kpi"><ha-icon icon="mdi:swap-vertical"></ha-icon><div class="st-kpi-val">${fmt(ms.received)} / ${fmt(ms.sent)}</div><div class="st-kpi-label">${caT('Empfangen / gesendet')}</div></div>
      </div>
      <div class="st-list">${ms.chats.slice(0, 6).map((c) => `
        <div class="st-prow">
          <div class="st-rank"><ha-icon icon="${CA_MESSENGER_TAB_ICONS[c.module] || 'mdi:message-outline'}" title="${this._escape(label(c.module))}"></ha-icon></div>
          <div class="st-pmain">
            <div class="st-pname">${this._escape(c.name)}</div>
            <div class="st-bar"><span style="width:${Math.max(3, Math.round((c.total / max) * 100))}%"></span></div>
            <div class="st-psub">${caT('{0} empfangen · {1} gesendet', fmt(c.in), fmt(c.out))}</div>
          </div>
        </div>`).join('')}</div>
      ${Object.keys(ms.modules).length > 1 ? `<div class="st-chips st-gap">${Object.entries(ms.modules).sort((a, b) => b[1] - a[1]).map(([m, n]) => `<span class="st-chip"><ha-icon icon="${CA_MESSENGER_TAB_ICONS[m] || 'mdi:message-outline'}"></ha-icon>${this._escape(label(m))} <b>${fmt(n)}</b></span>`).join('')}</div>` : ''}`;
  }

  _statsQuietHtml(st, callable) {
    if (!st.quiet.length) return '';
    const days = (ts) => Math.floor((Date.now() - ts) / 86400e3);
    return `<div class="ca-section-title"><span>${caT('Lange nicht gesprochen')}</span></div><div class="ca-set-group">${st.quiet.slice(0, 5).map((p) => `
      <div class="ca-set-row">
        <ha-icon icon="mdi:account-clock-outline"></ha-icon>
        <div class="ca-set-text"><div>${this._escape(p.name)}</div><small>Zuletzt vor ${days(p.last)} Tagen</small></div>
        ${callable(p.id) ? `<button class="chip-btn" data-call="${this._escape(p.id)}" data-name="${this._escape(p.name)}"><ha-icon class="ca-i" icon="mdi:phone"></ha-icon> ${caT('Anrufen')}</button>` : ''}
      </div>`).join('')}</div>`;
  }

  _bindStats(container) {
    container.querySelectorAll('[data-period]').forEach((btn) => {
      btn.onclick = () => {
        this._statsPeriod = btn.dataset.period;
        safeSetStorage('chatassistant_stats_period', this._statsPeriod);
        this._updateView();
      };
    });
    container.querySelectorAll('[data-scope]').forEach((btn) => {
      btn.onclick = () => { this._statsScope = btn.dataset.scope; this._updateView(); };
    });
    container.querySelectorAll('[data-call]').forEach((btn) => {
      btn.onclick = () => this._startCall(btn.dataset.call, btn.dataset.name, 'video');
    });
  }

  async _loadTranscripts() {
    if (!this._signaling || this._txLoading) return;
    this._txLoading = true;
    try {
      const res = await this._signaling.listTranscripts();
      this._transcripts = (res && res.transcripts) || [];
    } catch (err) {
      // Older backend: what this device's call history knows
      this._transcripts = (this._callHistory || []).filter((h) => h.transcriptFile).map((h) => ({
        filename: h.transcriptFile, title: h.peerName, started: (h.timestamp || 0) / 1000,
        lines: h.transcriptLines || 0, partial: Boolean(h.transcriptPartial), conference: Boolean(h.conference), preview: [],
      }));
    } finally {
      this._txLoading = false;
      this._transcriptsLoaded = true;
    }
    if (!this._call) this._queueView();
  }

  async _fetchTranscriptText(filename) {
    const res = await this._hass.callWS({ type: 'chatassistant/transcript/get', filename });
    return (res && res.text) || '';
  }

  _openTranscriptItem(item) {
    if (!item) return;
    this._openTranscript({
      transcriptFile: item.filename,
      peerName: this._txTitle(item),
      timestamp: (Number(item.started) || 0) * 1000 || Date.now(),
      transcriptPartial: Boolean(item.partial),
    });
  }

  async _downloadTranscriptItem(item) {
    try {
      const text = await this._fetchTranscriptText(item.filename);
      this._downloadText(text, `Gespraech_${this._fileStamp((Number(item.started) || 0) * 1000)}.txt`);
    } catch (err) {
      caToast(this.shadowRoot, caT('Protokoll konnte nicht geladen werden.'), 'error');
    }
  }

  async _deleteTranscriptItem(item) {
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Protokoll löschen?'),
      message: caT('„{0}“ wird für alle Geräte endgültig gelöscht.', this._txTitle(item)),
      confirmText: caT('Löschen'),
      danger: true,
    });
    if (!ok) return;
    try {
      await this._hass.callWS({ type: 'chatassistant/transcript/delete', filename: item.filename });
      this._transcripts = (this._transcripts || []).filter((t) => t.filename !== item.filename);
      this._updateView();
    } catch (err) {
      caToast(this.shadowRoot, caT('Löschen ging nicht (nur für Administratoren).'), 'error');
    }
  }

  _bindHome(container) {
    if (this._currentTab === 'stats') this._bindStats(container);
    const go = (tab) => {
      this._currentTab = tab;
      if (tab === 'transcripts') this._loadTranscripts();
      if (tab === 'history' || tab === 'stats' || tab === 'phone') this._loadCallLog();
      if (tab === 'automations') this._loadAutomations();
      this._updateView();
      // Opening a messenger tab always shows the newest message (v2.56.1)
      if (tab.startsWith('chat:') && this._messengerEl) this._messengerEl.showLatest();
    };
    if (this._currentTab === 'phone') this._bindPhoneTab(container);
    [['tabStations', 'stations'], ['tabPhone', 'phone'], ['tabTranscripts', 'transcripts'], ['tabHistory', 'history'], ['tabAutomations', 'automations'], ['tabStats', 'stats'], ['tabSettings', 'settings'],
      ...(this._messengerTabs || []).map((t) => [this._chatTabEl(t.key), `chat:${t.key}`])]
      .forEach(([id, tab]) => {
        const el = this.shadowRoot.getElementById(id);
        if (el) el.onclick = () => go(tab);
      });
    const all = this.shadowRoot.getElementById('btnAllTranscripts');
    if (all) all.onclick = () => go('transcripts');
    const find = (file) => (this._transcripts || []).find((t) => t.filename === file);
    container.querySelectorAll('.ca-tx-item').forEach((el) => {
      const open = () => this._openTranscriptItem(find(el.dataset.file));
      el.onclick = open;
      el.onkeydown = (ev) => { if ((ev.key === 'Enter' || ev.key === ' ') && ev.target === el) { ev.preventDefault(); open(); } };
    });
    container.querySelectorAll('.ca-tx-dl').forEach((btn) => {
      btn.onclick = (ev) => { ev.stopPropagation(); const it = find(btn.dataset.file); if (it) this._downloadTranscriptItem(it); };
    });
    container.querySelectorAll('.ca-tx-del').forEach((btn) => {
      btn.onclick = (ev) => { ev.stopPropagation(); const it = find(btn.dataset.file); if (it) this._deleteTranscriptItem(it); };
    });
    const automationRefresh = container.querySelector('#btnAutomationRefresh');
    if (automationRefresh) automationRefresh.onclick = () => this._loadAutomations(true);
    container.querySelectorAll('[data-auto-starter]').forEach((button) => {
      button.onclick = () => this._createAutomation(button.dataset.autoStarter);
    });
    container.querySelectorAll('[data-auto-toggle]').forEach((button) => {
      button.onclick = () => this._toggleAutomation(button.dataset.autoToggle, button.dataset.autoEnabled === '1');
    });
    container.querySelectorAll('[data-auto-mark]').forEach((button) => {
      button.onclick = () => this._markAutomation(button.dataset.autoMark, button.dataset.autoMarked === '1');
    });
    container.querySelectorAll('[data-auto-delete]').forEach((button) => {
      button.onclick = () => this._deleteAutomation(button.dataset.autoDelete, button.dataset.autoName);
    });
    const search = this.shadowRoot.getElementById('txSearch');
    if (search) {
      search.oninput = () => {
        this._txFilter = search.value;
        const pos = search.selectionStart;
        this._updateView();
        const again = this.shadowRoot.getElementById('txSearch');
        if (again) { again.focus(); again.setSelectionRange(pos, pos); }
      };
    }
    const rename = this.shadowRoot.getElementById('btnRenameSettings');
    if (rename) rename.onclick = () => this._startRename();
    const dnd = this.shadowRoot.getElementById('btnDndSettings');
    if (dnd) dnd.onclick = () => this._toggleDnd();
    const presenceBtn = this.shadowRoot.getElementById('btnPresenceSettings');
    if (presenceBtn) presenceBtn.onclick = () => this._changePresence('station');
    const hubPresenceBtn = this.shadowRoot.getElementById('btnHubPresenceSettings');
    if (hubPresenceBtn) hubPresenceBtn.onclick = () => this._changePresence('hub');
    const quiet = this.shadowRoot.getElementById('btnQuietSettings');
    if (quiet) quiet.onclick = () => this._toggleQuiet();
    const statsTab = this.shadowRoot.getElementById('btnStatsTab');
    if (statsTab) {
      statsTab.onclick = () => {
        this._showStatsTab = !this._showStatsTab;
        safeSetStorage('chatassistant_stats_tab', this._showStatsTab ? '1' : '0');
        this._updateView();
      };
    }
  }

  // Transcript as a file: plain text, Markdown or WebVTT subtitles
  _transcriptExport(text, fmt, title) {
    const rows = String(text || '').split('\n');
    const parsed = rows.map((r) => r.match(/^\[(\d\d:\d\d:\d\d|--:--:--)\] ([^:]+): (.*)$/)).filter(Boolean)
      .map((m) => ({ clock: m[1], who: m[2], text: m[3] }));
    if (fmt === 'md') {
      return `# ${rows[0] || title}\n\n${parsed.map((p) => `**${p.who}** _(${p.clock})_: ${p.text}`).join('\n\n')}\n`;
    }
    if (fmt === 'vtt') {
      const secs = (c) => { const [h, m, s2] = c.split(':').map(Number); return h * 3600 + m * 60 + s2; };
      const fmtT = (v) => { const h = Math.floor(v / 3600); const m = Math.floor((v % 3600) / 60); const s2 = v % 60; return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s2).padStart(2, '0')}.000`; };
      const timed = parsed.filter((p) => p.clock !== '--:--:--');
      if (!timed.length) return 'WEBVTT\n';
      const t0 = secs(timed[0].clock);
      const cues = timed.map((p, i) => {
        let a = secs(p.clock) - t0; if (a < 0) a += 86400;
        let b = i + 1 < timed.length ? secs(timed[i + 1].clock) - t0 : a + 4; if (b < 0) b += 86400;
        if (b <= a) b = a + 2;
        return `${i + 1}\n${fmtT(a)} --> ${fmtT(Math.min(b, a + 10))}\n<v ${p.who}>${p.text}`;
      });
      return `WEBVTT\n\n${cues.join('\n\n')}\n`;
    }
    return text;
  }

  _updateView() {
    if (this._broadcastSync('_updateView')) return;
    const container = this.shadowRoot && this.shadowRoot.getElementById('viewContainer');
    if (!container) return;
    // The messenger keeps its DOM between renders; remember the focused input
    this._messengerFocus = this._messengerEl && this._messengerEl.isConnected
      ? this._messengerEl.shadowRoot.activeElement
      : null;

    const cardBox = this.shadowRoot.querySelector('.card-box');
    const isTileMode = this._layout === 'tile' && !this._isTileExpanded && (!this._call || this._tileCollapsedInCall);
    if (cardBox) {
      cardBox.classList.toggle('is-tile', isTileMode);
      cardBox.classList.toggle('is-panel', this._layout === 'panel');
    }
    this._renderHeaderBadges();

    if (isTileMode) {
      const onlineCount = (this._stations || []).filter((s) => s.status !== 'offline').length;
      const inCallLabel = this._call
        ? (this._isConference ? caT('Hauskonferenz aktiv · minimiert') : caT('{0} aktiv · minimiert', this._call.peerName || caT('Gespräch')))
        : '';
      const onlineLabel = inCallLabel || (onlineCount > 0 ? (onlineCount > 1 ? caT('{0} Stationen online', onlineCount) : caT('1 Station online')) : caT('Station bereit'));

      container.innerHTML = `
          <div class="ca-tile" id="tileCardRoot">
            <div class="ca-tile-icon ${this._isDnd ? 'dnd' : (onlineCount > 0 || this._call ? 'online' : 'idle')}">
              ${this._isDnd ? '<ha-icon class="ca-i" icon="mdi:bell-sleep"></ha-icon>' : '<img src="' + CA_ICON_URL + '" style="width: 24px; height: 24px; border-radius: 6px; object-fit: contain;" alt="ChatAssistant" />'}
              ${onlineCount > 0 || this._call ? '<div class="ca-status-dot"></div>' : ''}
            </div>
            <div class="ca-tile-info" id="tileCardBody">
              <div class="ca-tile-title">
                ${this._escape(this._config.title || this._stationName || 'ChatAssistant')}
              </div>
              <div class="ca-tile-subtitle">
                ${this._isDnd && !this._call ? `
                  <span style="color: var(--ca-purple);"><ha-icon class="ca-i" icon="mdi:bell-sleep"></ha-icon> ${caT('Ruhemodus')}</span>
                ` : this._quiet && !this._call ? `
                  <span><ha-icon class="ca-i" icon="mdi:bell-off-outline"></ha-icon> ${caT('Lautlos · {0}', onlineLabel)}</span>
                ` : `
                  <span>${onlineLabel}</span>
                `}
                ${(this._callHistory || []).length > 0 && !this._call ? `
                  <span class="ca-tile-pill"><ha-icon class="ca-i" icon="mdi:history"></ha-icon> ${(this._callHistory || []).length}</span>
                ` : ''}
              </div>
            </div>
            <div class="ca-tile-actions">
              <button class="ca-tile-btn ${this._isDnd ? 'active' : ''}" id="tileBtnDnd" title="${caT('Ruhemodus (DND) umschalten')}" aria-label="${caT('Ruhemodus (DND) umschalten')}">
                <ha-icon icon="mdi:bell-sleep"></ha-icon>
              </button>
              <button class="ca-tile-btn primary" id="tileBtnCall" title="${this._call ? caT('Zum Gespräch öffnen') : caT('Schnellruf / Rundumruf')}" aria-label="${this._call ? caT('Zum Gespräch öffnen') : caT('Schnellruf / Rundumruf')}">
                <ha-icon icon="mdi:${this._call ? 'phone-in-talk' : 'phone'}"></ha-icon>
              </button>
              <button class="ca-tile-btn" id="tileBtnExpand" title="${caT('Gegensprechanlage öffnen')}" aria-label="${caT('Gegensprechanlage öffnen')}">
                <ha-icon icon="mdi:arrow-expand"></ha-icon>
              </button>
            </div>
          </div>
        `;

      const tileDnd = this.shadowRoot.getElementById('tileBtnDnd');
      if (tileDnd) {
        tileDnd.onclick = (e) => {
          e.stopPropagation();
          this._toggleDnd();
        };
      }
      const expandFromTile = () => {
        this._isTileExpanded = true;
        this._tileCollapsedInCall = false;
        this._rendered = false;
        this._render();
        if (this._rt) this._rt.syncDock(true);
      };
      const tileCall = this.shadowRoot.getElementById('tileBtnCall');
      if (tileCall) {
        tileCall.onclick = (e) => {
          e.stopPropagation();
          if (this._call) expandFromTile();
          else this._startCall('all', caT('Alle Stationen (Rundumruf)'), 'video');
        };
      }
      const tileExpand = this.shadowRoot.getElementById('tileBtnExpand');
      if (tileExpand) {
        tileExpand.onclick = (e) => {
          e.stopPropagation();
          expandFromTile();
        };
      }
      const tileBody = this.shadowRoot.getElementById('tileCardBody');
      if (tileBody) {
        tileBody.onclick = () => expandFromTile();
      }
      return;
    }

    if (!this._call && this._directChat) {
      this._chat.activate(this._directChat.id);
      container.innerHTML = `
        <div class="standalone-chat">
          ${this._chatDrawerHtml({
            title: this._directChat.name,
            placeholder: caT('Nachricht an {0} …', this._directChat.name),
            standalone: true,
          })}
        </div>`;
      this._bindChatControls();
      this._updateChatList();
      return;
    }

    if (!this._call) {
      if (this._phone && this._phone.call) this._renderPhoneOverlay();

      const localStations = this._stations.filter((s) => !s.is_remote);
      const remoteStations = this._stations.filter((s) => s.is_remote && !s.friend_id);

      container.innerHTML = `
        ${this._homeHtml(localStations, remoteStations)}

        ${this._isRoomModalOpen ? `
          <div class="modal-backdrop" id="roomModalBackdrop">
            <div class="modal-box">
              <div class="modal-title">
                <span><ha-icon class="ca-i" icon="mdi:shield-key-outline"></ha-icon> ${caT('Freunde per Raum-Code')}</span>
                <button id="btnCloseRoomModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              </div>
              <div class="modal-desc">
                ${caT('Die Verbindung wird anonym über den weltweiten WebRTC-Signaling-Broker (0.peerjs.com) vermittelt. Weder deine Nabu Casa URL noch deine IP-Adresse werden weitergegeben.')}
              </div>

              <div class="form-group">
                <label class="form-label">${caT('Geheimer Raum-Code:')}</label>
                <div style="display: flex; gap: 6px;">
                  <input type="text" id="inputRoomId" class="form-input" style="flex: 1;" placeholder="${caT('z. B. kumpel-chat-2026')}" value="${this._escape(this._roomId)}" />
                  <button id="btnGenerateRoomId" class="chip-btn" style="padding: 6px 10px;" title="${caT('Zufälligen Code generieren')}"><ha-icon icon="mdi:dice-5-outline"></ha-icon> Neu</button>
                </div>
              </div>

              <div class="form-group">
                <label class="form-label">${caT('Name des Partners (Anzeige im Chat):')}</label>
                <input type="text" id="inputRoomName" class="form-input" placeholder="${caT('z. B. Stefan (Büro)')}" value="${this._escape(this._roomName || caT('Kumpel (Raum)'))}" />
              </div>

              <div class="form-group">
                <label class="form-label">${caT('Deine Seite im Raum:')}</label>
                <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; background: var(--ca-surface-2); padding: 8px 12px; border-radius: 10px;">
                  <span style="font-size: 0.82rem;">${(() => { const r = this._roomClient ? this._roomClient._role : safeGetStorage(`ca_role_${this._roomId}`, '1'); return `${caT('Du: Seite')} <strong>${r}</strong> ${caT('· Kumpel: Seite')} <strong>${r === '1' ? '2' : '1'}</strong>`; })()}</span>
                  <button id="btnModalSwitchRole" class="chip-btn" style="padding: 4px 8px;"><ha-icon icon="mdi:swap-horizontal"></ha-icon> ${caT('Tauschen')}</button>
                </div>
              </div>

              <div style="display: flex; gap: 8px; margin-top: 6px;">
                <button id="btnCopyInvite" class="btn-audio" style="flex: 1; justify-content: center; font-size: 0.8rem;">
                  <ha-icon icon="mdi:content-copy"></ha-icon> ${caT('Einladung kopieren')}
                </button>
                <button id="btnSaveRoom" class="btn-success" style="flex: 1; justify-content: center; font-size: 0.8rem;">
                  <ha-icon icon="mdi:content-save-outline"></ha-icon> ${caT('Speichern & Verbinden')}
                </button>
              </div>

              ${this._roomId ? `
                <div style="text-align: center; margin-top: 4px;">
                  <button id="btnLeaveRoom" style="background: none; border: none; color: var(--ca-red); font-size: 0.75rem; cursor: pointer; text-decoration: underline;">
                    <ha-icon icon="mdi:delete-outline"></ha-icon> ${caT('Raum verlassen & Trennen')}
                  </button>
                </div>
              ` : ''}
            </div>
          </div>
        ` : ''}
        ${this._isAudioModalOpen ? `
          <div class="modal-backdrop" id="audioModalBackdrop">
            <div class="modal-box">
              <div class="modal-title">
                <span><ha-icon class="ca-i" icon="mdi:tune-vertical"></ha-icon> ${caT('Mikrofon & Ton einstellen')}</span>
                <button id="btnCloseAudioModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              </div>
              <div class="modal-desc">
                ${caT('Wähle Mikrofon, Kamera, Lautsprecher und Klingeltöne für dieses Gerät, passe die Audioverarbeitung an und teste dein Mikrofon.')}
              </div>

              <div class="ca-dev-box">
                <label class="ca-dev-row"><ha-icon icon="mdi:microphone"></ha-icon><span>${caT('Mikrofon')}</span><select id="selMic" class="ca-dev-select"><option value="">${caT('Standard des Systems')}</option></select></label>
                <label class="ca-dev-row"><ha-icon icon="mdi:webcam"></ha-icon><span>${caT('Kamera')}</span><select id="selCam" class="ca-dev-select"><option value="">${caT('Standard des Systems')}</option></select></label>
                <label class="ca-dev-row" id="devOutRow"><ha-icon icon="mdi:headphones"></ha-icon><span>${caT('Lautsprecher')}</span><select id="selOut" class="ca-dev-select"><option value="">${caT('Standard des Systems')}</option></select></label>
                <div class="ca-dev-hint" id="devLabelHint" hidden>${caT('Gerätenamen zeigt der Browser erst nach der Freigabe: tippe auf „Vorschau“.')}</div>
                <div class="ca-dev-preview">
                  <video id="devPreviewVideo" autoplay playsinline muted hidden></video>
                  <div class="ca-dev-level" aria-hidden="true"><div id="devLevel"></div></div>
                  <div class="ca-dev-actions">
                    <button type="button" class="chip-btn" id="btnDevPreview"><ha-icon icon="mdi:play"></ha-icon> ${caT('Vorschau')}</button>
                    <button type="button" class="chip-btn" id="btnTestTone"><ha-icon icon="mdi:volume-high"></ha-icon> ${caT('Testton')}</button>
                  </div>
                  <div class="ca-dev-hint" id="devPreviewStatus" role="status"></div>
                </div>
              </div>

              <div class="ca-dev-box ca-ring-box">
                <div class="dsp-label"><ha-icon class="ca-i" icon="mdi:bell-ring-outline"></ha-icon> ${caT('Klingeltöne auf diesem Gerät')}</div>
                <label class="ca-dev-row ca-ring-row"><ha-icon icon="mdi:phone-in-talk"></ha-icon><span>${caT('Anrufe')}</span><select id="selRingCall" class="ca-ring-select ca-dev-select"></select><button type="button" class="ca-ring-play" data-ring-play="selRingCall" title="${caT('Probehören')}" aria-label="${caT('Klingelton für Anrufe probehören')}"><ha-icon icon="mdi:play"></ha-icon></button></label>
                <label class="ca-dev-row ca-ring-row"><ha-icon icon="mdi:phone-classic"></ha-icon><span>${caT('Festnetz')}</span><select id="selRingPhone" class="ca-ring-select ca-dev-select"></select><button type="button" class="ca-ring-play" data-ring-play="selRingPhone" title="${caT('Probehören')}" aria-label="${caT('Klingelton für Festnetz probehören')}"><ha-icon icon="mdi:play"></ha-icon></button></label>
                <div class="ca-ring-own">
                  <div class="ca-ring-own-head"><span>${caT('Eigene Töne')}</span><small>${caT('für alle Geräte in diesem Home Assistant')}</small></div>
                  <div id="ringList" class="ca-ring-list"></div>
                  <input type="file" id="ringFile" accept="audio/*,.mp3,.m4a,.wav,.ogg,.aac,.flac" hidden>
                  <button type="button" class="chip-btn" id="btnRingUpload"><ha-icon icon="mdi:upload"></ha-icon> ${caT('Ton hochladen')}</button>
                  <div class="ca-dev-hint" id="ringStatus" role="status">${caT('MP3, M4A, WAV, OGG oder FLAC, höchstens 3 MB.')}</div>
                </div>
              </div>

              <div style="display: flex; flex-direction: column; gap: 6px;">
                <div class="dsp-row">
                  <div>
                    <div class="dsp-label">${caT('Akustische Echounterdrückung (AEC)')}</div>
                    <div class="dsp-desc">${caT('Verhindert Rückkopplungen bei Lautsprechern')}</div>
                  </div>
                  <input type="checkbox" id="checkAec" ${this._audioEchoCancellation ? 'checked' : ''} style="transform: scale(1.3); cursor: pointer;" />
                </div>

                <div class="dsp-row">
                  <div>
                    <div class="dsp-label">${caT('Rauschunterdrückung (Noise Suppression)')}</div>
                    <div class="dsp-desc">${caT('Filtert Hintergrund- und Lüftergeräusche')}</div>
                  </div>
                  <input type="checkbox" id="checkNs" ${this._audioNoiseSuppression ? 'checked' : ''} style="transform: scale(1.3); cursor: pointer;" />
                </div>

                <div class="dsp-row">
                  <div>
                    <div class="dsp-label">${caT('Automatische Pegelanpassung (AGC)')}</div>
                    <div class="dsp-desc">${caT('Hält die Lautstärke von leisen und lauten Stimmen konstant')}</div>
                  </div>
                  <input type="checkbox" id="checkAgc" ${this._audioAutoGain ? 'checked' : ''} style="transform: scale(1.3); cursor: pointer;" />
                </div>
              </div>

              <div style="background: var(--ca-surface-2); border: 1px solid var(--ca-border); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-weight: 600; font-size: 0.85rem; margin-bottom: 4px;"><ha-icon class="ca-i" icon="mdi:microphone"></ha-icon> ${caT('4-Sekunden-Echoprobe (Loopback)')}</div>
                <div style="font-size: 0.75rem; color: var(--ca-subtext); margin-bottom: 10px;">
                  ${caT('Nimmt 4s Sprache auf und spielt sie dir sofort vor, um Klang & Lautstärke zu prüfen.')}
                </div>
                <button id="btnStartLoopback" class="btn-video" style="margin: 0 auto; justify-content: center; font-size: 0.82rem; padding: 8px 16px;">
                  <ha-icon icon="mdi:microphone"></ha-icon> ${caT('Mikrofontest starten')}
                </button>
                <div id="loopbackStatusText" class="loopback-status" role="status">${this._loopbackStatus || ''}</div>
              </div>

              <div style="display: flex; gap: 8px; margin-top: 6px;">
                <button id="btnSaveAudioDsp" class="btn-success" style="width: 100%; justify-content: center; font-size: 0.82rem;">
                  <ha-icon icon="mdi:content-save-outline"></ha-icon> ${caT('Einstellungen speichern & Schließen')}
                </button>
              </div>
            </div>
          </div>
        ` : ''}

        ${this._isPrivacyModalOpen ? this._privacyModalHtml() : ''}

        ${this._activeSnapshotModal ? `
          <div class="modal-backdrop" id="snapshotModalBackdrop">
            <div class="modal-box" style="max-width: 520px;">
              <div class="modal-title">
                <span><ha-icon class="ca-i" icon="mdi:camera-iris"></ha-icon> ${caT('Besucher-Schnappschuss')}</span>
                <button id="btnCloseSnapshotModal" class="modal-close" title="${caT('Schließen')}" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
              </div>
              <div style="font-size: 0.82rem; color: var(--ca-subtext); margin-top: -6px;">
                ${this._escape(this._activeSnapshotModal.peerName)} • ${new Date(this._activeSnapshotModal.timestamp).toLocaleString([], { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
              </div>

              <div style="width: 100%; border-radius: 12px; overflow: hidden; background: #000; display: flex; justify-content: center; align-items: center; max-height: 380px; border: 1px solid rgba(255, 255, 255, 0.1);">
                <img src="${this._snapshotSrc(this._activeSnapshotModal)}" style="max-width: 100%; max-height: 380px; object-fit: contain;" alt="${caT('Schnappschuss')}" />
              </div>

              <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 4px;">
                <span class="history-badge ${this._activeSnapshotModal.status}">
                  ${this._activeSnapshotModal.status === 'missed' ? caT('Verpasst') : this._activeSnapshotModal.status === 'no_answer' ? caT('Nicht erreicht') : (this._activeSnapshotModal.status === 'rejected' ? caT('Abgelehnt') : (this._activeSnapshotModal.status === 'quick_reply' ? caT('Schnellantwort') : caT('Angenommen')))}
                  ${this._activeSnapshotModal.duration > 0 ? ` (${caDuration(this._activeSnapshotModal.duration)})` : ''}
                </span>
                <div style="display: flex; gap: 8px;">
                  <a href="${this._snapshotSrc(this._activeSnapshotModal)}" download="visitor_${Number(this._activeSnapshotModal.timestamp) || 0}.jpg" class="chip-btn" style="text-decoration: none; display: inline-flex; align-items: center; gap: 4px; padding: 6px 12px;">
                    ${caT('⬇️ Speichern')}
                  </a>
                  <button id="btnDeleteSnapshotModal" class="chip-btn" style="background: rgba(239, 68, 68, 0.2); border-color: rgba(239, 68, 68, 0.4); color: var(--ca-red); padding: 6px 12px;">
                    <ha-icon icon="mdi:delete-outline"></ha-icon> ${caT('Löschen')}
                  </button>
                </div>
              </div>
            </div>
          </div>
        ` : ''}
      `;

      const messengerSlot = this.shadowRoot.getElementById('caMessengerSlot');
      if (messengerSlot && this._messengerEl) {
        messengerSlot.replaceWith(this._messengerEl);
        if (this._messengerFocus) this._messengerFocus.focus();
      }
      this._messengerFocus = null;
      this._bindHome(container);
      // Keep the active tab visible in the scrolling tab row, without moving the page
      const activeTab = this.shadowRoot.querySelector('.ca-tab.active');
      const tabRow = activeTab && activeTab.parentElement;
      if (tabRow && (activeTab.offsetLeft < tabRow.scrollLeft || activeTab.offsetLeft + activeTab.offsetWidth > tabRow.scrollLeft + tabRow.clientWidth)) {
        tabRow.scrollLeft = activeTab.offsetLeft - (tabRow.clientWidth - activeTab.offsetWidth) / 2;
      }

      const btnBc = this.shadowRoot.getElementById('btnBroadcastCall');
      if (btnBc) {
        btnBc.onclick = () => this._startCall('all', caT('Alle Stationen (Rundumruf)'), 'video');
      }

      const confBtn = this.shadowRoot.getElementById('btnJoinHauskonferenz');
      if (confBtn) {
        confBtn.onclick = () => this._startConference('hauskonferenz');
      }
      const reloadBtn = this.shadowRoot.getElementById('btnReloadCard');
      if (reloadBtn) reloadBtn.onclick = () => window.location.reload();
      const rejoinBtn = this.shadowRoot.getElementById('btnRejoinConf');
      if (rejoinBtn) {
        rejoinBtn.onclick = () => {
          let cid = 'hauskonferenz';
          try {
            const parsed = JSON.parse(sessionStorage.getItem('chatassistant_rejoin_conf') || '{}');
            if (parsed && parsed.conferenceId) cid = parsed.conferenceId;
            sessionStorage.removeItem('chatassistant_rejoin_conf');
          } catch (_e) {}
          this._startConference(cid);
        };
      }

      const btnMore = this.shadowRoot.getElementById('btnHistoryMore');
      if (btnMore) {
        btnMore.onclick = () => {
          this._historyShown = (this._historyShown || 50) + 100;
          this._updateView();
        };
      }

      const btnClr = this.shadowRoot.getElementById('btnClearHistory');
      if (btnClr) {
        btnClr.onclick = () => this._clearCallHistory();
      }

      container.querySelectorAll('.btn-del-log').forEach((btn) => {
        btn.onclick = async (e) => {
          e.stopPropagation();
          const recId = btn.dataset.recId;
          if (!recId || !this._hass) return;
          const ok = await caDialog(this.shadowRoot, {
            title: caT('Anruf-Eintrag löschen?'),
            message: caT('Dein eigener Eintrag wird dauerhaft aus dem Home-Assistant-Anrufbuch entfernt (DSGVO Art. 17).'),
            confirmText: caT('Löschen'),
            danger: true,
          });
          if (!ok) return;
          try {
            const res = await this._hass.callWS({
              type: 'chatassistant/call_log/delete_own',
              record_id: recId,
              station_id: this._stationId,
            });
            if (res && res.removed) {
              await this._loadCallLog();
              caToast(this.shadowRoot, caT('Eintrag gelöscht.'), 'success', 3000);
            }
          } catch (err) {
            caToast(this.shadowRoot, caT('Eintrag konnte nicht gelöscht werden.'), 'error');
          }
        };
      });

      container.querySelectorAll('.btn-transcript').forEach((btn) => {
        btn.onclick = (e) => {
          e.stopPropagation();
          const found = (this._callHistory || []).find((h) => h.id === btn.dataset.id);
          this._openTranscript(found);
        };
      });

      container.querySelectorAll('.history-thumb-wrap, .btn-snap-view').forEach((btn) => {
        btn.onclick = (e) => {
          e.stopPropagation();
          const snapId = btn.dataset.snapId;
          const found = (this._callHistory || []).find((h) => h.id === snapId);
          if (found) {
            this._activeSnapshotModal = found;
            this._updateView();
          }
        };
      });

      const closeSnapModal = this.shadowRoot.getElementById('btnCloseSnapshotModal');
      if (closeSnapModal) closeSnapModal.onclick = () => {
        this._activeSnapshotModal = null;
        this._updateView();
      };

      const snapModalBackdrop = this.shadowRoot.getElementById('snapshotModalBackdrop');
      if (snapModalBackdrop) snapModalBackdrop.onclick = (e) => {
        if (e.target === snapModalBackdrop) {
          this._activeSnapshotModal = null;
          this._updateView();
        }
      };

      const deleteSnapBtn = this.shadowRoot.getElementById('btnDeleteSnapshotModal');
      if (deleteSnapBtn) deleteSnapBtn.onclick = () => {
        const snap = this._activeSnapshotModal;
        caDialog(this.shadowRoot, {
          title: caT('Schnappschuss löschen?'),
          message: caT('Das Bild wird endgültig entfernt.'),
          confirmText: caT('Löschen'),
          danger: true,
        }).then((ok) => { if (ok) this._deleteSnapshot(snap); });
      };

      container.querySelectorAll('[data-video]').forEach((btn) => {
        btn.onclick = () => this._startCall(btn.dataset.video, btn.dataset.name, 'video');
      });
      container.querySelectorAll('[data-chat]').forEach((btn) => {
        btn.onclick = () => this._openDirectChat(
          btn.dataset.chat,
          btn.dataset.name,
          btn.dataset.chatRoom === '1'
        );
      });
      const addFriend = this.shadowRoot.getElementById('btnAddFriend');
      if (addFriend) addFriend.onclick = () => this._addFriend();
      const saveRoomFriend = this.shadowRoot.getElementById('btnSaveRoomFriend');
      if (saveRoomFriend) saveRoomFriend.onclick = () => this._saveRoomFriend();
      container.querySelectorAll('[data-room-connect]').forEach((btn) => {
        btn.onclick = () => this._connectRoomFriend(btn.dataset.roomConnect);
      });
      container.querySelectorAll('[data-room-call]').forEach((btn) => {
        btn.onclick = () => this._startCall('room_partner', this._roomName || btn.dataset.name, btn.dataset.roomCall);
      });
      container.querySelectorAll('[data-friend-menu]').forEach((btn) => {
        btn.onclick = () => this._friendMenu(btn.dataset.friendMenu);
      });
      container.querySelectorAll('[data-contact-mute]').forEach((btn) => {
        btn.onclick = () => this._muteContactPrompt(btn.dataset.contactMute, btn.dataset.name);
      });
      container.querySelectorAll('[data-audio]').forEach((btn) => {
        btn.onclick = () => this._startCall(btn.dataset.audio, btn.dataset.name, 'audio');
      });

      const pingBtn = this.shadowRoot.getElementById('btnPingRemote');
      if (pingBtn && remoteStations.length > 0) {
        pingBtn.onclick = async () => {
          // The button keeps its label and icon; the result is a notice
          const partner = remoteStations[0].name;
          pingBtn.disabled = true;
          try {
            const res = await this._hass.connection.sendMessagePromise({
              type: 'chatassistant/ping_remote',
            });
            if (res && res.success) {
              caToast(this.shadowRoot, caT('{0} ist online und erreichbar.', partner), 'success');
            } else {
              caToast(this.shadowRoot, caT('{0} ist gerade nicht erreichbar.', partner), 'error');
            }
          } catch (e) {
            caToast(this.shadowRoot, caT('Die Verbindung konnte nicht geprüft werden.'), 'error');
          }
          pingBtn.disabled = false;
          this._updateView();
        };
      }

      this._bindMyAddresses();
      const copyBtn = this.shadowRoot.getElementById('btnCopyUrl');
      if (copyBtn) {
        copyBtn.onclick = () => {
          caCopy(this.shadowRoot, this._myNabuUrl || '', caT('Adresse'));
        };
      }

      const btnRoomAudio = this.shadowRoot.getElementById('btnCallRoomAudio');
      if (btnRoomAudio) {
        btnRoomAudio.onclick = () => this._startCall('room_partner', this._roomName || caT('Kumpel (Raum)'), 'audio');
      }

      const btnRoomVideo = this.shadowRoot.getElementById('btnCallRoomVideo');
      if (btnRoomVideo) {
        btnRoomVideo.onclick = () => this._startCall('room_partner', this._roomName || caT('Kumpel (Raum)'), 'video');
      }

      const btnOpenModal = this.shadowRoot.getElementById('btnOpenRoomModal');
      if (btnOpenModal) {
        btnOpenModal.onclick = () => {
          this._isRoomModalOpen = true;
          this._updateView();
        };
      }

      const btnCloseModal = this.shadowRoot.getElementById('btnCloseRoomModal');
      if (btnCloseModal) {
        btnCloseModal.onclick = () => {
          this._isRoomModalOpen = false;
          this._updateView();
        };
      }

      const btnGenRoom = this.shadowRoot.getElementById('btnGenerateRoomId');
      if (btnGenRoom) {
        btnGenRoom.onclick = () => {
          const inp = this.shadowRoot.getElementById('inputRoomId');
          if (inp) inp.value = caRoomCode();
        };
      }

      const btnSwitchRole = this.shadowRoot.getElementById('btnModalSwitchRole');
      if (btnSwitchRole) {
        btnSwitchRole.onclick = () => {
          if (this._roomClient) {
            this._roomClient.switchRole();
          } else {
            const currentR = safeGetStorage(`ca_role_${this._roomId}`, '1');
            safeSetStorage(`ca_role_${this._roomId}`, currentR === '1' ? '2' : '1');
          }
          this._updateView();
        };
      }

      const btnCopyInv = this.shadowRoot.getElementById('btnCopyInvite');
      if (btnCopyInv) {
        btnCopyInv.onclick = () => {
          const inp = this.shadowRoot.getElementById('inputRoomId');
          const code = (inp && inp.value.trim()) || this._roomId;
          const myRole = this._roomClient ? this._roomClient._role : (safeGetStorage(`ca_role_${code}`, '1'));
          const friendRole = myRole === '1' ? '2' : '1';
          const inviteText = caT('Hallo! Lass uns privat über Home Assistant ChatAssistant telefonieren.\nRaum-Code: {0}\n(Ich bin Seite {1}, bitte stelle bei dir Seite {2} ein.)', code, myRole, friendRole);
          caCopy(this.shadowRoot, inviteText, caT('Einladung'));
        };
      }

      const btnSaveRoom = this.shadowRoot.getElementById('btnSaveRoom');
      if (btnSaveRoom) {
        btnSaveRoom.onclick = () => {
          const inpId = this.shadowRoot.getElementById('inputRoomId');
          const inpName = this.shadowRoot.getElementById('inputRoomName');
          const newRoomId = (inpId && inpId.value.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '')) || '';
          const newRoomName = (inpName && inpName.value.trim()) || caT('Kumpel (Raum)');
          this._roomId = newRoomId;
          this._roomName = newRoomName;
          safeSetStorage('chatassistant_room_id', this._roomId);
          safeSetStorage('chatassistant_room_name', this._roomName);
          this._isRoomModalOpen = false;
          this._initRoomClient();
          this._updateView();
          if (newRoomId && newRoomId.length < 10) {
            // Short codes are easy to guess on the public relay
            caToast(this.shadowRoot, caT('Kurzer Raum-Code: Fremde könnten ihn erraten. Mit „Neu“ entsteht ein sicherer Code.'), 'info', 7000);
          }
        };
      }

      const btnDnd = this.shadowRoot.getElementById('btnToggleDnd');
      if (btnDnd) {
        btnDnd.onclick = () => this._toggleDnd();
      }
      const badgeBtn = this.shadowRoot.getElementById('stationBadge');
      if (badgeBtn) badgeBtn.onclick = () => this._startRename();

      const btnTxTest = this.shadowRoot.getElementById('btnTxTest');
      if (btnTxTest) btnTxTest.onclick = () => this._openTxTest();
      const btnOpenAudio = this.shadowRoot.getElementById('btnOpenAudioModal');
      if (btnOpenAudio) {
        btnOpenAudio.onclick = () => {
          this._isAudioModalOpen = true;
          this._loopbackStatus = '';
          this._updateView();
        };
      }
      const btnGlobalDoorbell = this.shadowRoot.getElementById('btnGlobalDoorbell');
      if (btnGlobalDoorbell) {
        btnGlobalDoorbell.onclick = () => {
          const enabled = !caGlobalDoorbellEnabled(this._stationId);
          caSetGlobalDoorbellEnabled(enabled, this._stationId);
          if (enabled) {
            caStartGlobalDoorbellRuntime(this._hass);
            caToast(this.shadowRoot, caT('Türklingel-Overlay ist jetzt auf allen Home-Assistant-Seiten aktiv.'), 'success');
          } else {
            caToast(this.shadowRoot, caT('Türklingel-Overlay ist wieder nur in ChatAssistant aktiv.'), 'info');
          }
          this._updateView();
        };
      }

      const btnRingPhoto = this.shadowRoot.getElementById('btnRingPhoto');
      if (btnRingPhoto) {
        btnRingPhoto.onclick = () => {
          safeSetStorage(CA_RING_PHOTO_KEY, caRingPhotoEnabled() ? '0' : '1');
          this._updateView();
        };
      }
      const btnRingStyle = this.shadowRoot.getElementById('btnRingStyle');
      if (btnRingStyle) {
        btnRingStyle.onclick = () => {
          caSetRingStyle(caRingStyle() === 'full' ? 'card' : 'full');
          this._updateView();
        };
      }

      const btnOpenPrivacy = this.shadowRoot.getElementById('btnOpenPrivacyModal');
      if (btnOpenPrivacy) {
        btnOpenPrivacy.onclick = () => {
          this._isPrivacyModalOpen = true;
          this._privacyOverview = null;
          this._updateView();
          this._loadPrivacyOverview();
        };
      }
      if (this._isPrivacyModalOpen) {
        this._bindPrivacyModal();
      }

      const btnCloseAudio = this.shadowRoot.getElementById('btnCloseAudioModal');
      if (btnCloseAudio) {
        btnCloseAudio.onclick = () => {
          this._loopback.stop();
          this._stopDevicePreview();
          this._stopRingPreview();
          this._isAudioModalOpen = false;
    this._isPrivacyModalOpen = false;
    this._privacyOverview = null;
    this._autoSnapshotOnCall = false;
    this._icePrivacyMode = 'no_google';
          this._updateView();
        };
      }

      if (this._isAudioModalOpen) {
        this._fillDeviceSelects();
        this.shadowRoot.querySelectorAll('.ca-dev-select').forEach((sel) => {
          sel.onchange = () => {
            sel.dataset.touched = '1';
            if (this._devPreview && sel.id !== 'selOut') this._startDevicePreview();
          };
        });
        const btnPrev = this.shadowRoot.getElementById('btnDevPreview');
        if (btnPrev) btnPrev.onclick = () => (this._devPreview ? this._stopDevicePreview() : this._startDevicePreview());
        const btnTone = this.shadowRoot.getElementById('btnTestTone');
        if (btnTone) btnTone.onclick = () => this._playTestTone();
        this._bindRingtones();
      } else {
        this._stopDevicePreview();
      }

      const btnStartLoopback = this.shadowRoot.getElementById('btnStartLoopback');
      if (btnStartLoopback) {
        btnStartLoopback.onclick = async () => {
          btnStartLoopback.disabled = true;
          const statusEl = this.shadowRoot.getElementById('loopbackStatusText');
          try {
            const micSel = this.shadowRoot.getElementById('selMic');
            const outSel = this.shadowRoot.getElementById('selOut');
            this._stopDevicePreview(); // some headsets open only once
            const blob = await this._loopback.record(4, (sec) => {
              if (statusEl) statusEl.innerText = caT('Aufnahme läuft … bitte sprechen ({0} s)', sec);
            }, micSel ? micSel.value : '');
            if (statusEl) statusEl.innerText = caT('Deine Stimme wird abgespielt …');
            this._loopback.play(blob, () => {
              if (statusEl) statusEl.innerText = caT('Test fertig. Klang alles sauber?');
              btnStartLoopback.disabled = false;
            }, outSel ? outSel.value : '');
          } catch (err) {
            if (statusEl) statusEl.innerText = caT('Fehler: {0}', err.message);
            btnStartLoopback.disabled = false;
          }
        };
      }

      const btnSaveAudio = this.shadowRoot.getElementById('btnSaveAudioDsp');
      if (btnSaveAudio) {
        btnSaveAudio.onclick = () => {
          this._loopback.stop();
          this._stopDevicePreview();
          this._stopRingPreview();
          for (const [kind, id] of [['audioinput', 'selMic'], ['videoinput', 'selCam'], ['audiooutput', 'selOut']]) {
            const sel = this.shadowRoot.getElementById(id);
            if (!sel || (!sel.dataset.touched && sel.value === (caDevicePref(kind) || ''))) continue;
            const opt = sel.selectedOptions[0];
            caSetDevicePref(kind, sel.value, opt ? opt.textContent.replace(/ \(nicht angeschlossen\)$/, '') : '');
          }
          const checkAec = this.shadowRoot.getElementById('checkAec');
          const checkNs = this.shadowRoot.getElementById('checkNs');
          const checkAgc = this.shadowRoot.getElementById('checkAgc');

          this._audioEchoCancellation = checkAec ? checkAec.checked : true;
          this._audioNoiseSuppression = checkNs ? checkNs.checked : true;
          this._audioAutoGain = checkAgc ? checkAgc.checked : true;

          safeSetStorage('ca_dsp_aec', this._audioEchoCancellation ? 'true' : 'false');
          safeSetStorage('ca_dsp_ns', this._audioNoiseSuppression ? 'true' : 'false');
          safeSetStorage('ca_dsp_agc', this._audioAutoGain ? 'true' : 'false');

          this._isAudioModalOpen = false;
    this._isPrivacyModalOpen = false;
    this._privacyOverview = null;
    this._autoSnapshotOnCall = false;
    this._icePrivacyMode = 'no_google';
          this._updateView();
        };
      }

      const btnLeaveRoom = this.shadowRoot.getElementById('btnLeaveRoom');
      if (btnLeaveRoom) {
        btnLeaveRoom.onclick = async () => {
          const ok = await caDialog(this.shadowRoot, {
            title: caT('Raum verlassen?'),
            message: caT('Du kannst später über den Einladungslink wieder beitreten.'),
            confirmText: caT('Verlassen'),
            danger: true,
          });
          if (ok) {
            this._roomId = '';
            safeSetStorage('chatassistant_room_id', '');
            if (this._roomClient) {
              this._roomClient.disconnect();
              this._roomClient = null;
            }
            this._roomPartnerOnline = false;
            this._isRoomModalOpen = false;
            this._updateView();
          }
        };
      }

    } else if (this._call.state === 'calling') {
      container.innerHTML = ConsentDialog.renderCalling(this._escape(this._call.peerName));
      const cancelBtn = this.shadowRoot.getElementById('btnCancelCall');
      if (cancelBtn) cancelBtn.onclick = () => this._terminateCall();

    } else if (this._call.state === 'ringing') {
      container.innerHTML = ConsentDialog.renderIncomingCall(this._escape(this._call.peerName), this._call.mode);
      const vBtn = this.shadowRoot.getElementById('btnAcceptVideo');
      if (vBtn) vBtn.onclick = () => this._acceptCall(true);
      const aBtn = this.shadowRoot.getElementById('btnAcceptAudio');
      if (aBtn) aBtn.onclick = () => this._acceptCall(false);
      const rBtn = this.shadowRoot.getElementById('btnReject');
      if (rBtn) rBtn.onclick = () => this._rejectCall();
      // Keyboard and screen reader users land on "answer" – unless they are
      // busy typing somewhere else on the dashboard (v2.11.35)
      const answer = vBtn || aBtn;
      const active = document.activeElement;
      if (answer && (!active || active === document.body || active === this)) {
        try { answer.focus({ preventScroll: true }); } catch (e) { /* old browsers */ }
      }

      container.querySelectorAll('.chip-btn').forEach((btn) => {
        btn.onclick = () => {
          const text = btn.dataset.reply;
          this._sendQuickReply(text);
        };
      });

    } else if (this._call.state === 'connected') {
      if (this._isConference) {
        container.innerHTML = `
          <div class="stage conference-stage">
            <div class="e2ee-tag"><ha-icon class="ca-i" icon="mdi:lock"></ha-icon> DTLS-SRTP E2EE Mesh • ${this._confHost ? caT('Konferenz bei {0}', this._escape(this._confHost)) : caT('Hauskonferenz')} (<span id="confCount">${this._remoteStreams.size + 1}</span> ${caT('Stationen)')}</div>
            ${this._mediaNoticeHtml()}
            ${this._muteTagsHtml()}
            <div class="door-toast" id="doorToast" style="display: none;"><ha-icon class="ca-i" icon="mdi:lock-open-variant"></ha-icon> ${caT('Haustür entriegelt! ✓')}</div>
            <div class="door-toast" id="snapToast" style="display: none; background: rgba(30, 64, 175, 0.9);"><ha-icon class="ca-i" icon="mdi:camera-iris"></ha-icon> ${caT('Schnappschuss archiviert! ✓')}</div>

            <div class="conference-grid count-${Math.min(this._remoteStreams.size + 1, 6)}" id="conferenceGrid">
              <div class="conf-tile conf-local-tile">
                <video class="conf-video" id="localVideo" autoplay playsinline muted></video>
                <div class="conf-tile-badge"><ha-icon class="ca-i" icon="mdi:map-marker"></ha-icon> ${this._escape(this._shownName())} (Ich)<ha-icon class="ca-i ca-tile-mute" id="selfTileMute" icon="mdi:microphone-off"${this._isMuted ? '' : ' hidden'}></ha-icon></div>
              </div>
              ${Array.from(this._remoteStreams.entries()).map(([pid, info]) => this._confTileHtml(pid, info)).join('')}
            </div>

            <div class="subtitles-box" id="subtitlesContainer"></div>

            ${this._faceFxTrayHtml()}
            <div class="action-more" id="actionMore"${this._moreOpen ? '' : ' hidden'}>
              ${this._devBtnHtml()}
              ${this._faceFxBtnHtml()}
              ${this._txBtnHtml()}
              <button class="circle-btn" id="btnSnapshot" title="${caT('Schnappschuss aufnehmen & archivieren')}" aria-label="${caT('Schnappschuss aufnehmen & archivieren')}"><ha-icon icon="mdi:camera-iris"></ha-icon></button>
              ${!this._confHost && this._inviteableFriends().length ? `<button class="circle-btn" id="btnInviteFriend" title="${caT('Freund einladen')}" aria-label="${caT('Freund in die Konferenz einladen')}"><ha-icon icon="mdi:account-plus"></ha-icon></button>` : ''}
              ${this._isConfHost ? `<button class="circle-btn" id="btnMuteAllOthers" title="${caT('Alle anderen stummschalten')}" aria-label="${caT('Alle anderen Teilnehmer stummschalten')}"><ha-icon icon="mdi:microphone-off"></ha-icon></button>` : ''}
            </div>
            <div class="action-bar">
              ${this._muteBtnHtml()}
              ${this._cameraBtnHtml()}
              ${this._flipBtnHtml()}
              ${this._config.door_entity ? `
                <button class="circle-btn door-btn" id="btnDoorUnlock" title="${caT('Haustür öffnen')}" aria-label="${caT('Haustür öffnen')}"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon></button>
              ` : ''}
              ${this._chatBtnHtml()}
              ${this._moreBtnHtml()}
              <button class="circle-btn hangup" id="btnHangup" title="${caT('Konferenz verlassen')}" aria-label="${caT('Konferenz verlassen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
            </div>

            ${this._chatDrawerHtml({ title: caT('Konferenz-Chat & Medien'), placeholder: caT('Nachricht an alle …') })}
          </div>
        `;
      } else {
        container.innerHTML = `
          <div class="stage">
            <div class="e2ee-tag"><ha-icon class="ca-i" icon="mdi:lock"></ha-icon> DTLS-SRTP E2EE ${this._call.is_room ? caT('(Raum-P2P)') : '(Lokal)'}</div>
            <div class="call-peer"><span class="call-peer-name">${this._escape(this._call.peerName || '')}</span>${caVersionChip(this._peerVersionCompat(this._call.peerId, this._call.is_room))}<span class="call-clock" id="callClock">${this._callClockText()}</span></div>
            ${this._call.mode !== 'video' ? `
              <div class="audio-avatar"><div class="audio-avatar-circle" style="background: ${caMsgAvatarColor(this._call.peerName || '')};">${this._escape(caMsgInitials(this._call.peerName))}</div></div>
            ` : ''}
            ${this._mediaNoticeHtml()}
            ${this._muteTagsHtml()}
            <div class="door-toast" id="doorToast" style="display: none;"><ha-icon class="ca-i" icon="mdi:lock-open-variant"></ha-icon> ${caT('Haustür entriegelt! ✓')}</div>
            <div class="door-toast" id="snapToast" style="display: none; background: rgba(30, 64, 175, 0.9);"><ha-icon class="ca-i" icon="mdi:camera-iris"></ha-icon> ${caT('Schnappschuss archiviert! ✓')}</div>

            <video id="remoteVideo" autoplay playsinline></video>
            ${this._call.mode === 'video' ? `
              <video id="localVideo" autoplay playsinline muted></video>
            ` : ''}

            <div class="subtitles-box" id="subtitlesContainer"></div>

            ${this._call.mode === 'video' ? this._faceFxTrayHtml() : ''}
            <div class="action-more" id="actionMore"${this._moreOpen ? '' : ' hidden'}>
              ${this._devBtnHtml()}
              ${this._call.mode === 'video' ? this._faceFxBtnHtml() : ''}
              ${this._txBtnHtml()}
              ${this._call.mode === 'video' ? `<button class="circle-btn" id="btnSnapshot" title="${caT('Schnappschuss aufnehmen & archivieren')}" aria-label="${caT('Schnappschuss aufnehmen & archivieren')}"><ha-icon icon="mdi:camera-iris"></ha-icon></button>` : ''}
            </div>
            <div class="action-bar">
              ${this._muteBtnHtml()}
              ${this._call.mode === 'video' ? `${this._cameraBtnHtml()}${this._flipBtnHtml()}` : ''}
              ${this._config.door_entity ? `
                <button class="circle-btn door-btn" id="btnDoorUnlock" title="${caT('Haustür öffnen')}" aria-label="${caT('Haustür öffnen')}"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon></button>
              ` : ''}
              ${this._chatBtnHtml()}
              ${this._moreBtnHtml()}
              <button class="circle-btn hangup" id="btnHangup" title="${caT('Auflegen')}" aria-label="${caT('Auflegen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
            </div>

            ${this._chatDrawerHtml({ title: caT('Chat & Medien · E2EE'), allowCamera: this._call.mode === 'video', secure: true })}
          </div>
        `;
        this._startCallClock();
      }

      this._bindMediaElements();
      this._updateSubtitles();
      this._updateChatList();

      const txBtn = this.shadowRoot.getElementById('btnTranscribe');
      if (txBtn) txBtn.onclick = () => this._onTxButton();
      this._renderTxUi();
      const muteBtn = this.shadowRoot.getElementById('btnMute');
      if (muteBtn) muteBtn.onclick = () => this._toggleMute();
      const devBtn = this.shadowRoot.getElementById('btnDevices');
      if (devBtn) devBtn.onclick = (ev) => { ev.stopPropagation(); this._toggleDeviceMenu(); };
      const moreBtn = this.shadowRoot.getElementById('btnMore');
      if (moreBtn) moreBtn.onclick = () => this._toggleMore();
      const flipBtn = this.shadowRoot.getElementById('btnFlipCamera');
      if (flipBtn) flipBtn.onclick = () => this._flipCamera();
      const camBtn = this.shadowRoot.getElementById('btnCamera');
      if (camBtn) camBtn.onclick = () => this._toggleVideo();
      const faceFxBtn = this.shadowRoot.getElementById('btnFaceFx');
      if (faceFxBtn) faceFxBtn.onclick = () => this._toggleFaceFxTray();
      this._bindFaceFxTray();
      const snapBtnCall = this.shadowRoot.getElementById('btnSnapshot');
      if (snapBtnCall) {
        snapBtnCall.onclick = () => {
          const remoteVideo = this.shadowRoot.getElementById('remoteVideo');
          const localVideo = this.shadowRoot.getElementById('localVideo');
          const confVideo = this.shadowRoot.querySelector('.conf-video');
          const targetVideo = (remoteVideo && remoteVideo.videoWidth > 0) ? remoteVideo : (confVideo && confVideo.videoWidth > 0 ? confVideo : localVideo);
          if (targetVideo) {
            this._captureAndSaveSnapshot(targetVideo, 'manual');
            const toast = this.shadowRoot.getElementById('snapToast');
            if (toast) {
              toast.style.display = 'block';
              setTimeout(() => { if (toast) toast.style.display = 'none'; }, 2200);
            }
          }
        };
      }
      const doorBtn = this.shadowRoot.getElementById('btnDoorUnlock');
      if (doorBtn) doorBtn.onclick = () => this._triggerDoorOpen();
      const chatBtn = this.shadowRoot.getElementById('btnChatToggle');
      if (chatBtn) chatBtn.onclick = () => this._toggleChat();
      const hangBtn = this.shadowRoot.getElementById('btnHangup');
      if (hangBtn) hangBtn.onclick = () => this._terminateCall();
      const inviteBtn = this.shadowRoot.getElementById('btnInviteFriend');
      if (inviteBtn) inviteBtn.onclick = () => this._inviteFriendToConference();
      const muteAllBtn = this.shadowRoot.getElementById('btnMuteAllOthers');
      if (muteAllBtn && this._hass) {
        muteAllBtn.onclick = async () => {
          try {
            const res = await this._hass.callWS({ type: 'chatassistant/conference/mute_all', station_id: this._stationId });
            caToast(this.shadowRoot, caT('{0} Teilnehmer stummgeschaltet.', res && res.muted_count ? res.muted_count : caT('Andere')), 'success', 3000);
          } catch (err) {
            caToast(this.shadowRoot, (err && err.message) || caT('Stummschalten fehlgeschlagen.'), 'error');
          }
        };
      }

      this._bindChatControls();
    }
  }

  /** Running time of the current call as "m:ss" (v2.11.22). */
  _callClockText() {
    if (!this._call) return '0:00';
    if (!this._call.connectedAt) this._call.connectedAt = Date.now();
    const t = Math.max(0, Math.floor((Date.now() - this._call.connectedAt) / 1000));
    const h = Math.floor(t / 3600);
    const m = Math.floor((t % 3600) / 60);
    const sec = String(t % 60).padStart(2, '0');
    return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`;
  }

  /** Tick the call clock once a second; updates every connected call UI card. */
  _startCallClock() {
    if (this._callClockTimer) return;
    this._callClockTimer = setInterval(() => {
      if (!this._call || this._call.state !== 'connected') {
        clearInterval(this._callClockTimer);
        this._callClockTimer = null;
        return;
      }
      const cards = this._rt ? this._rt.uiCards() : [this];
      const text = this._callClockText();
      let updated = 0;
      for (const card of cards) {
        const el = card.shadowRoot && card.shadowRoot.getElementById('callClock');
        if (el) {
          el.textContent = text;
          updated += 1;
        }
      }
      if (!updated) {
        clearInterval(this._callClockTimer);
        this._callClockTimer = null;
      }
    }, 1000);
  }

  /** Version partners are compared with: the integration's, else the card's (v2.49.0). */
  _ownVersion() {
    return (this._integrationInfo && this._integrationInfo.version) || CA_VERSION;
  }

  /** Version fit of a station or friend; null when nothing needs saying. */
  _stationVersionCompat(s) {
    if (!s) return null;
    const peer = caCleanPeerVersion(s);
    if (s.friend_id) {
      // A friend that was never reachable has not told us anything yet
      return caVersionCompat(peer, this._ownVersion(), { assumeOld: s.online !== false, name: s.name });
    }
    if (s.is_remote) return null;
    // Local stations report the card version in the browser
    return caVersionCompat(peer, this._ownVersion(), { assumeOld: s.last_seen > 0, name: s.name });
  }

  /** The room partner is another card; a plain web page sends no version. */
  _roomVersionCompat() {
    if (!this._roomPartnerOnline) return null;
    return caVersionCompat(this._roomPartnerVersion, CA_VERSION, { name: this._roomPartnerName || this._roomName || caT('Der Raum-Partner') });
  }

  /** Version fit of a call or conference peer: station, friend guest or room partner. */
  _peerVersionCompat(peerId, isRoom = false) {
    if (isRoom || peerId === 'room_partner') return this._roomVersionCompat();
    const id = String(peerId || '').split('~')[0];
    return this._stationVersionCompat((this._stations || []).find((s) => s.station_id === id));
  }

  /** Critical mismatches also get a toast, once per partner and version. */
  _warnCriticalVersion(compat, key) {
    if (!compat || compat.level !== 'critical') return;
    this._versionWarned = this._versionWarned || new Set();
    const mark = `${key}|${compat.short}`;
    if (this._versionWarned.has(mark)) return;
    this._versionWarned.add(mark);
    caToast(this.shadowRoot, compat.text, 'error', 10000);
  }

  /** Note when the card in this browser is not the installed version (v2.49.0). */
  _selfVersionNote() {
    const integ = this._integrationInfo;
    if (!integ || integ.version === CA_VERSION) return '';
    const critical = (integ.min_protocol || 1) > CA_PROTOCOL || (integ.protocol || 1) < CA_MIN_PROTOCOL;
    const cardOlder = caCompareVersions(CA_VERSION, integ.version) < 0;
    const text = cardOlder
      ? caT('Installiert ist v{0}, diese Seite zeigt noch v{1}.{2}', caEscape(integ.version), CA_VERSION, critical ? caT(' Anrufe gehen erst nach dem Neuladen wieder.') : '')
      : caT('Diese Seite hat schon v{0}, Home Assistant läuft noch mit v{1}. Nach dem nächsten Neustart passt es.', CA_VERSION, caEscape(integ.version));
    return `
        <div class="ca-note ${critical ? 'error' : 'subtle'}">
          <ha-icon icon="mdi:${critical ? 'alert-octagon-outline' : 'update'}"></ha-icon>
          <span style="flex:1">${text}</span>
          ${cardOlder ? `<button class="ca-link" id="btnReloadCard">${caT('Neu laden')}</button>` : ''}
        </div>`;
  }

  /** Dot colour and status line of a station in the list (v2.11.18). */
  _stationState(s) {
    if (s.presence === 'invisible' || s.availability === 'invisible') return { cls: 'offline', text: caT('Unsichtbar') };
    if (s.dnd || s.status === 'dnd' || s.availability === 'dnd') return { cls: 'dnd', text: caT('Bitte nicht stören aktiv') };
    if (s.presence === 'away' || s.availability === 'away') return { cls: 'busy', text: caT('Abwesend') };
    if (s.status === 'ringing') return { cls: 'busy', text: caT('Klingelt gerade') };
    if (s.status === 'conference') return { cls: 'busy', text: caT('In der Hauskonferenz') };
    if (s.status && s.status !== 'idle') return { cls: 'busy', text: caT('Im Gespräch') };
    if (s.friend_id) return s.online ? { cls: '', text: caT('Online') } : { cls: 'offline', text: caT('Nicht erreichbar') };
    if (!(s.last_seen > 0)) return { cls: 'offline', text: caT('Nicht erreichbar') };
    if (s.quiet) return { cls: '', text: caT('Bereit · lautlos') };
    return { cls: '', text: s.is_remote ? caT('Remote Online') : caT('Bereit') };
  }

  _escape(text) {
    return caEscape(text);
  }

  /**
   * Snapshots need a logged-in request; <img> cannot send the token, so
   * the card asks Home Assistant for a signed URL and caches it.
   */
  _snapshotSrc(item) {
    if (!item) return '';
    const url = item.snapshotUrl;
    if (url && url.startsWith(CA_SNAPSHOT_PREFIX)) {
      this._signedSnapshots = this._signedSnapshots || new Map();
      const cached = this._signedSnapshots.get(url);
      if (cached && cached.expires > Date.now()) return caSafeImageSrc(cached.path);
      if ((!cached || !cached.pending) && this._hass) {
        this._signedSnapshots.set(url, { pending: true, expires: 0, path: '' });
        this._hass.callWS({ type: 'auth/sign_path', path: url, expires: 3600 })
          .then((res) => {
            this._signedSnapshots.set(url, { path: res.path, expires: Date.now() + 3300 * 1000 });
            this._updateView();
          })
          .catch((err) => {
            console.warn('[ChatAssistant] Could not sign snapshot URL:', err);
            this._signedSnapshots.delete(url);
          });
      }
      return '';
    }
    return caSafeImageSrc(item.snapshotData);
  }

  getCardSize() {
    return 4;
  }
}

/* ===================================================================
 * Messenger tab: Telegram (and later more modules) as a normal chat app
 * =================================================================== */
const CA_MESSENGER_MODULES = caTable({
  telegram: { label: caK('Telegram'), icon: '✈️', color: '#2aabee' },
  whatsapp: { label: 'WhatsApp', icon: '🟢', color: '#25d366' },
  signal: { label: caK('Signal'), icon: '💬', color: '#3a76f0' },
  matrix: { label: caK('Matrix'), icon: '🟩', color: '#0dbd8b' },
  discord: { label: caK('Discord'), icon: '🎮', color: '#5865f2' },
});

const CA_MESSENGER_TAB_ICONS = {
  telegram: 'mdi:send-outline',
  whatsapp: 'mdi:whatsapp',
  signal: 'mdi:message-lock-outline',
  matrix: 'mdi:matrix',
  discord: 'mdi:discord',
};

const CA_MESSENGER_PAIR_HINT = caTable({
  signal: caK('Am Handy: Signal → Einstellungen → Gekoppelte Geräte → ➕, dann diesen Code scannen.'),
});

function caMsgDayLabel(date) {
  const today = new Date();
  const d0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const d1 = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const diff = Math.round((d0 - d1) / 86400000);
  if (diff === 0) return caT('Heute');
  if (diff === 1) return caT('Gestern');
  return caFmt({ weekday: diff < 7 ? 'long' : undefined, day: '2-digit', month: '2-digit', year: diff > 300 ? 'numeric' : undefined }).format(date);
}

/** Call length for the history: "42 s", "3:05 Min.", "1:02:09 Std." (v2.11.19). */
function caDuration(seconds) {
  const t = Math.max(0, Math.round(Number(seconds) || 0));
  const h = Math.floor(t / 3600);
  const m = Math.floor((t % 3600) / 60);
  const s = String(t % 60).padStart(2, '0');
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${s} ${caIsGerman() ? 'Std.' : 'h'}`;
  if (m > 0) return `${m}:${s} ${caIsGerman() ? 'Min.' : 'min'}`;
  return `${t} s`;
}

// ---------- Call log and statistics (v2.22.0) ----------
const CA_STATS_PERIODS = caTable([
  { id: 'week', label: caK('Woche'), days: 7 },
  { id: 'month', label: caK('Monat'), days: 30 },
  { id: 'year', label: caK('Jahr'), days: 365 },
  { id: 'all', label: caK('Gesamt'), days: 0 },
]);
const CA_STATS_QUIET_DAYS = 14;

// Short talk time: "4 h 12 min", "12 min", "45 s"
function caTalk(seconds) {
  const t = Math.max(0, Math.round(Number(seconds) || 0));
  const h = Math.floor(t / 3600);
  const m = Math.round((t % 3600) / 60);
  if (h > 0) return m ? `${h} h ${m} min` : `${h} h`;
  if (t >= 60) return `${Math.round(t / 60)} min`;
  return `${t} s`;
}

function caOverlap(a0, a1, b0, b1) {
  return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));
}

// One stored record seen from this user: partners, own talk time, status
function caCallView(record, me) {
  const parts = record.participants || [];
  const mine = parts.filter((p) => !p.remote && (p.id === me.stationId || (me.userId && p.user_id === me.userId)));
  const others = parts.filter((p) => !mine.includes(p));
  const ended = record.ended || record.started;
  const answered = record.answered;
  const own = mine.length ? mine : (me.everything ? parts.filter((p) => !p.remote) : []);
  const ownIds = new Set(own.map((p) => p.id));
  const outgoing = ownIds.has(record.caller);
  const took = own.some((p) => p.answered);
  const window = (p) => [Math.max(p.joined || record.started, answered || ended), p.left || ended];
  let talk = 0;
  if (answered != null && took) {
    const [a0, a1] = window(own.find((p) => p.answered));
    talk = Math.max(0, a1 - a0);
  }
  // Partner credit: time spent together with each other participant
  const partners = [];
  const counterpart = mine.length ? others : parts.filter((p) => p.id !== (own[0] || {}).id);
  for (const p of counterpart) {
    let together = 0;
    if (answered != null && took && p.answered) {
      const [a0, a1] = window(own.find((x) => x.answered));
      const [b0, b1] = window(p);
      together = caOverlap(a0, a1, b0, b1);
    }
    if (together > 0 || record.caller === p.id || !p.remote || record.kind !== 'conference') {
      partners.push({ key: p.friend_id ? `f:${p.friend_id}` : (p.id.startsWith('ext:') ? `n:${p.name}` : p.id), id: p.id, name: p.name, seconds: together, remote: Boolean(p.remote) });
    }
  }
  let status;
  if (answered != null && took) status = 'connected';
  else if (answered != null) status = 'claimed';
  else if (outgoing) status = 'no_answer';
  else if (record.status === 'declined') status = 'rejected';
  else status = 'missed';
  let peerName;
  if (record.kind === 'conference') peerName = caT('Hauskonferenz: {0}', counterpart.map((p) => p.name).join(', '));
  else if (record.kind === 'broadcast' && outgoing && answered == null) peerName = caT('Rundumruf');
  else peerName = counterpart.filter((p) => record.kind !== 'broadcast' || p.answered || p.id === record.caller).map((p) => p.name).join(', ') || caT('Unbekannt');
  if (!mine.length && me.everything) peerName = parts.map((p) => p.name).join(' ↔ ');
  return {
    id: record.id,
    record,
    timestamp: record.started * 1000,
    peerName,
    mode: record.kind === 'conference' ? 'video' : (record.mode || 'audio'),
    conference: record.kind === 'conference',
    phone: record.kind === 'phone',
    status,
    duration: Math.round(talk),
    outgoing,
    ring: record.ring_s || 0,
    partners,
    stations: own.map((p) => ({ id: p.id, name: p.name, seconds: p.answered ? Math.max(0, window(p)[1] - window(p)[0]) : 0 })),
    mine: mine.length > 0,
    transcriptFile: record.transcript_file || null,
    transcriptLines: record.transcript_lines || 0,
  };
}

function caDayKey(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

// "Heute 18:00", "Morgen 07:00", "Fr, 5.12. 07:00"
function caSchedLabel(ms) {
  const d = new Date(ms);
  const time = caFmt({ hour: '2-digit', minute: '2-digit' }).format(d);
  const day = (x) => caDayKey(x);
  const today = new Date();
  const tomorrow = new Date(today.getTime() + 86400e3);
  if (day(d) === day(today)) return caT('heute {0}', time);
  if (day(d) === day(tomorrow)) return caT('morgen {0}', time);
  return `${caFmt({ weekday: 'short', day: 'numeric', month: 'numeric' }).format(d)} ${time}`;
}

// Messenger counter (v2.23.0): {"2026-12-03": {"telegram|1": {module, chat, name, in, out}}}
function caMsgStats(days, periodId, nowMs = Date.now()) {
  const period = CA_STATS_PERIODS.find((p) => p.id === periodId) || CA_STATS_PERIODS[1];
  const keyAgo = (n) => caDayKey(new Date(nowMs - n * 86400e3));
  const from = period.days ? keyAgo(period.days - 1) : '';
  const prevFrom = period.days ? keyAgo(2 * period.days - 1) : '';
  const chats = new Map();
  const modules = {};
  let received = 0;
  let sent = 0;
  let prevTotal = 0;
  Object.entries(days || {}).forEach(([day, items]) => {
    const current = day >= from;
    const previous = period.days && !current && day >= prevFrom;
    Object.entries(items || {}).forEach(([key, it]) => {
      const n = (Number(it.in) || 0) + (Number(it.out) || 0);
      if (previous) prevTotal += n;
      if (!current) return;
      received += Number(it.in) || 0;
      sent += Number(it.out) || 0;
      modules[it.module] = (modules[it.module] || 0) + n;
      const c = chats.get(key) || { key, module: it.module, name: it.name || it.chat, in: 0, out: 0, total: 0, last: '' };
      c.in += Number(it.in) || 0;
      c.out += Number(it.out) || 0;
      c.total += n;
      if (day >= c.last) { c.last = day; c.name = it.name || c.name; }
      chats.set(key, c);
    });
  });
  const total = received + sent;
  return {
    period, received, sent, total, prevTotal,
    delta: period.days && prevTotal ? Math.round(((total - prevTotal) / prevTotal) * 100) : null,
    chats: [...chats.values()].sort((a, b) => b.total - a.total),
    modules,
    empty: total === 0,
  };
}

// Everything the statistics tab shows, from the records of one period
function caCallStats(records, me, periodId, scope, nowMs = Date.now()) {
  const period = CA_STATS_PERIODS.find((p) => p.id === periodId) || CA_STATS_PERIODS[1];
  const all = records.map((r) => caCallView(r, me)).filter((v) => scope === 'house' || v.mine);
  const from = period.days ? nowMs - period.days * 86400e3 : 0;
  const prevFrom = period.days ? from - period.days * 86400e3 : 0;
  const inPeriod = all.filter((v) => v.timestamp >= from);
  const prev = period.days ? all.filter((v) => v.timestamp >= prevFrom && v.timestamp < from) : [];
  const sum = (list) => list.reduce((s, v) => s + v.duration, 0);
  const answered = inPeriod.filter((v) => v.status === 'connected');
  const incoming = inPeriod.filter((v) => !v.outgoing && v.status !== 'claimed');
  const incomingTaken = incoming.filter((v) => v.status === 'connected');
  const missed = incoming.filter((v) => v.status === 'missed' || v.status === 'rejected');

  const partnerMap = new Map();
  for (const v of inPeriod) {
    for (const p of v.partners) {
      const e = partnerMap.get(p.key) || { key: p.key, id: p.id, name: p.name, seconds: 0, calls: 0, missed: 0, remote: p.remote, last: 0 };
      e.name = p.name;
      e.id = p.id;
      e.seconds += p.seconds;
      if (p.seconds > 0) e.calls += 1;
      if (!v.outgoing && (v.status === 'missed' || v.status === 'rejected')) e.missed += 1;
      e.last = Math.max(e.last, v.timestamp);
      partnerMap.set(p.key, e);
    }
  }
  const partners = [...partnerMap.values()].filter((p) => p.calls > 0).sort((a, b) => b.seconds - a.seconds);

  // Talk time per day (week/month) or per month (year/all)
  const buckets = [];
  const byMonth = !period.days || period.days > 60;
  const nowDate = new Date(nowMs);
  if (!byMonth) {
    for (let i = period.days - 1; i >= 0; i -= 1) {
      const d = new Date(nowDate.getFullYear(), nowDate.getMonth(), nowDate.getDate() - i);
      buckets.push({ key: caDayKey(d), label: period.days <= 7 ? caFmt({ weekday: 'short' }).format(d) : String(d.getDate()), seconds: 0 });
    }
  } else {
    const first = inPeriod.length ? new Date(Math.min(...inPeriod.map((v) => v.timestamp))) : nowDate;
    const months = period.days ? 12 : Math.min(36, (nowDate.getFullYear() - first.getFullYear()) * 12 + nowDate.getMonth() - first.getMonth() + 1);
    for (let i = Math.max(1, months) - 1; i >= 0; i -= 1) {
      const d = new Date(nowDate.getFullYear(), nowDate.getMonth() - i, 1);
      buckets.push({ key: `${d.getFullYear()}-${d.getMonth()}`, label: caFmt({ month: 'narrow' }).format(d), seconds: 0, title: caFmt({ month: 'long', year: 'numeric' }).format(d) });
    }
  }
  const bucketOf = new Map(buckets.map((b) => [b.key, b]));
  const heat = Array.from({ length: 7 }, () => new Array(24).fill(0));
  for (const v of answered) {
    const d = new Date(v.timestamp);
    const b = bucketOf.get(byMonth ? `${d.getFullYear()}-${d.getMonth()}` : caDayKey(d));
    if (b) b.seconds += v.duration;
    heat[(d.getDay() + 6) % 7][d.getHours()] += v.duration;
  }

  const kinds = { video: 0, audio: 0, conference: 0, broadcast: 0, remote: 0 };
  for (const v of answered) {
    if (v.record.kind === 'conference') kinds.conference += 1;
    else if (v.record.kind === 'broadcast') kinds.broadcast += 1;
    else if (v.partners.some((p) => p.remote)) kinds.remote += 1;
    else if (v.mode === 'video') kinds.video += 1;
    else kinds.audio += 1;
  }

  const stationMap = new Map();
  for (const v of answered) {
    for (const s of v.stations) {
      const e = stationMap.get(s.id) || { id: s.id, name: s.name, seconds: 0, calls: 0 };
      e.name = s.name;
      e.seconds += s.seconds;
      e.calls += 1;
      stationMap.set(s.id, e);
    }
  }

  // Records: longest call, biggest conference, longest run of days with a call
  const longest = answered.reduce((best, v) => (!best || v.duration > best.duration ? v : best), null);
  const biggest = inPeriod.filter((v) => v.conference).reduce((best, v) => (!best || v.record.participants.length > best.record.participants.length ? v : best), null);
  const days = [...new Set(answered.map((v) => caDayKey(new Date(v.timestamp))))].sort();
  let streak = 0;
  let run = 0;
  let last = null;
  for (const key of days) {
    const d = new Date(`${key}T12:00:00`);
    run = last && Math.round((d - last) / 86400e3) === 1 ? run + 1 : 1;
    streak = Math.max(streak, run);
    last = d;
  }

  // Not talked to for a while: across the whole log, not just this period
  const lastContact = new Map();
  for (const v of all) {
    for (const p of v.partners) {
      if (p.seconds <= 0) continue;
      const e = lastContact.get(p.key);
      if (!e || v.timestamp > e.last) lastContact.set(p.key, { key: p.key, id: p.id, name: p.name, last: v.timestamp, remote: p.remote });
    }
  }
  const quiet = [...lastContact.values()]
    .filter((p) => nowMs - p.last > CA_STATS_QUIET_DAYS * 86400e3)
    .sort((a, b) => a.last - b.last);

  const total = sum(answered);
  const prevTotal = sum(prev.filter((v) => v.status === 'connected'));
  return {
    period,
    total,
    prevTotal,
    delta: period.days && prevTotal > 0 ? Math.round(((total - prevTotal) / prevTotal) * 100) : null,
    calls: answered.length,
    avg: answered.length ? total / answered.length : 0,
    missed: missed.length,
    rate: incoming.length ? Math.round((incomingTaken.length / incoming.length) * 100) : null,
    ring: incomingTaken.length ? incomingTaken.reduce((s, v) => s + v.ring, 0) / incomingTaken.length : 0,
    partners,
    buckets,
    heat,
    kinds,
    stations: [...stationMap.values()].sort((a, b) => b.seconds - a.seconds),
    longest,
    biggest: biggest && biggest.record.participants.length > 2 ? biggest : null,
    streak,
    quiet,
    empty: inPeriod.length === 0,
  };
}

// The chat list asks for the same times on every message; they only change
// with the day (D9)
const caMsgTimeCache = { day: '', map: new Map() };
function caMsgTime(iso, withDate) {
  if (!iso) return '';
  const day = new Date().toDateString();
  if (caMsgTimeCache.day !== day || caMsgTimeCache.map.size > 2000) {
    caMsgTimeCache.day = day;
    caMsgTimeCache.map.clear();
  }
  const key = `${iso}|${withDate ? 1 : 0}`;
  let text = caMsgTimeCache.map.get(key);
  if (text === undefined) {
    text = caMsgTimeUncached(iso, withDate);
    caMsgTimeCache.map.set(key, text);
  }
  return text;
}

function caMsgTimeUncached(iso, withDate) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const now = new Date();
  if (!withDate || d.toDateString() === now.toDateString()) {
    return caFmt({ hour: '2-digit', minute: '2-digit' }).format(d);
  }
  const label = caMsgDayLabel(d);
  if (label === caT('Gestern')) return label;
  return caFmt({ day: '2-digit', month: '2-digit' }).format(d);
}

function caMsgSafeUrl(url) {
  return /^(https?:\/\/|mailto:)/i.test(String(url || '')) ? String(url) : '';
}

function caMsgLinkify(text) {
  // Plain URLs in text; trailing punctuation stays outside the link
  return String(text || '').split(/(https?:\/\/[^\s<>"]+)/g).map((part, i) => {
    if (i % 2 === 0) return caEscape(part).replace(/\n/g, '<br>');
    const match = part.match(/^(.*?)([.,;:!?)\]}'"»]*)$/);
    const url = match[1] || part;
    const tail = match[1] ? match[2] : '';
    return `<a href="${caEscape(url)}" target="_blank" rel="noopener noreferrer">${caEscape(url)}</a>${caEscape(tail)}`;
  }).join('');
}

function caMsgFormatText(text, links) {
  const value = String(text || '');
  const ranges = (Array.isArray(links) ? links : [])
    .filter((l) => l && caMsgSafeUrl(l.url) && l.offset >= 0 && l.length > 0 && l.offset + l.length <= value.length)
    .sort((a, b) => a.offset - b.offset);
  let html = '';
  let pos = 0;
  for (const link of ranges) {
    if (link.offset < pos) continue;
    html += caMsgLinkify(value.slice(pos, link.offset));
    const label = value.slice(link.offset, link.offset + link.length);
    html += `<a href="${caEscape(link.url)}" target="_blank" rel="noopener noreferrer" title="${caEscape(link.url)}">${caEscape(label).replace(/\n/g, '<br>')}</a>`;
    pos = link.offset + link.length;
  }
  return html + caMsgLinkify(value.slice(pos));
}

function caMsgSize(bytes) {
  const n = Number(bytes) || 0;
  if (!n) return '';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / 1024 / 1024).toFixed(1).replace('.', ',')} MB`;
}

function caMsgHighlight(text, query) {
  const value = String(text || '');
  const q = String(query || '').trim();
  if (!q) return caEscape(value);
  const lower = value.toLowerCase();
  const needle = q.toLowerCase();
  let html = '';
  let pos = 0;
  let idx = lower.indexOf(needle);
  while (idx >= 0) {
    html += caEscape(value.slice(pos, idx)) + `<mark>${caEscape(value.slice(idx, idx + q.length))}</mark>`;
    pos = idx + q.length;
    idx = lower.indexOf(needle, pos);
  }
  return html + caEscape(value.slice(pos));
}

const CA_MSG_MEDIA_LABELS = caTable({ photo: caK('📷 Foto'), sticker: '🙂 Sticker', voice: caK('🎤 Sprachnachricht'), video: '🎬 Video', audio: '🎵 Audio', document: caK('📎 Datei'), other: caK('📎 Anhang') });
const CA_MSG_UPLOAD_MAX = 15 * 1024 * 1024;
const CA_MSG_REC_MAX_MS = 5 * 60 * 1000;
// Same limits as the server (websocket_messenger MAX_TEXT, views _MAX_CAPTION)
const CA_MSG_TEXT_MAX = 4096;
const CA_MSG_CAPTION_MAX = 1024;

function caMsgInitials(name) {
  // "Anrufer-A (Jan)" → "AN": the user in brackets and signs are no initials
  const clean = String(name || '').replace(/\([^)]*\)/g, ' ');
  const parts = clean.split(/\s+/).map((p) => p.replace(/[^\p{L}\p{N}]/gu, '')).filter(Boolean);
  if (!parts.length) return '?';
  const letters = parts.length > 1 ? parts[0][0] + parts[1][0] : parts[0].slice(0, 2);
  return letters.toUpperCase();
}

function caMsgAvatarColor(name) {
  let hash = 0;
  for (const ch of String(name || '')) hash = (hash * 31 + ch.codePointAt(0)) | 0;
  // oklch keeps every hue equally dark, so white initials stay readable (D10)
  return `oklch(50% 0.13 ${Math.abs(hash) % 360})`;
}

// ---- chat media view: "Medien, Links und Dokumente" like WhatsApp (v2.21.0)
const CA_GALLERY_TABS = caTable([
  { kind: 'media', label: caK('Medien'), empty: caK('Keine Fotos oder Videos') },
  { kind: 'docs', label: caK('Dokumente'), empty: caK('Keine Dokumente') },
  { kind: 'links', label: caK('Links'), empty: caK('Keine Links') },
]);

/** Month heading for the media view: "Dieser Monat", "November", "Dezember 2025". */
function caMsgMonthLabel(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return caT('Älter');
  const now = new Date();
  if (d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth()) return caT('Dieser Monat');
  return caFmt({ month: 'long', year: d.getFullYear() === now.getFullYear() ? undefined : 'numeric' }).format(d);
}

/** All safe links of a message: preview, text entities and plain URLs, without doubles. */
function caMsgLinksOf(m) {
  const urls = [];
  const add = (u) => { const url = caMsgSafeUrl(u); if (url && /^https?:/i.test(url) && !urls.includes(url)) urls.push(url); };
  if (m && m.link) add(m.link.url);
  (Array.isArray(m && m.links) ? m.links : []).forEach((l) => add(l && l.url));
  String((m && m.text) || '').replace(/https?:\/\/[^\s<>"]+/g, (u) => { add(u.replace(/[.,;:!?)\]}'"»]+$/, '')); return u; });
  return urls;
}

function caMsgHost(url) {
  try { return new URL(url).hostname.replace(/^www\./, ''); } catch (err) { return ''; }
}

function caMsgFileIcon(m) {
  const mime = String((m.file && m.file.mime) || '');
  const name = String((m.file && m.file.name) || '').toLowerCase();
  if (m.media === 'audio' || mime.startsWith('audio/')) return 'mdi:music-note';
  if (mime === 'application/pdf' || name.endsWith('.pdf')) return 'mdi:file-pdf-box';
  if (/zip|rar|7z|tar|gzip/.test(mime) || /\.(zip|rar|7z|gz)$/.test(name)) return 'mdi:folder-zip-outline';
  if (/sheet|excel|csv/.test(mime) || /\.(xlsx?|csv|ods)$/.test(name)) return 'mdi:file-table-outline';
  if (/word|document|text/.test(mime) || /\.(docx?|odt|txt|rtf)$/.test(name)) return 'mdi:file-document-outline';
  return 'mdi:file-outline';
}

// ---- Read aloud (v2.57.0) ----------------------------------------------
// Messages are spoken with Home Assistant's own text-to-speech (Nabu Casa
// first). Nothing is stored; text goes only to the chosen TTS engine.
const CA_READ_LONG = 300;
const CA_READ_PRESS_MS = 450;
// Network switch (Wi-Fi <-> mobile): renegotiate instead of hanging up and
// end the call only when nothing works for this long (v2.59.0)
const CA_RECONNECT_MS = 30000;
const CA_RESTART_RETRY_MS = 7000;
const CA_READ_CHUNK = 400;
const CA_READ_SILENT = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';

function caReadEngine(hass) {
  const states = (hass && hass.states) || {};
  if (states['tts.home_assistant_cloud']) return 'tts.home_assistant_cloud';
  return Object.keys(states).find((id) => id.startsWith('tts.')) || '';
}

function caReadLanguage(hass) {
  const lang = String((hass && ((hass.locale && hass.locale.language) || hass.language)) || 'de');
  if (lang.includes('-')) return lang;
  return { de: 'de-DE', en: 'en-US', fr: 'fr-FR', it: 'it-IT', es: 'es-ES', nl: 'nl-NL' }[lang] || '';
}

function caReadClean(text) {
  return String(text || '')
    .replace(/https?:\/\/\S+/g, 'Link')
    .replace(/[*_~`]+/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

// Split at sentence ends so pause/next stay responsive in long messages
function caReadChunks(text, max = CA_READ_CHUNK) {
  const out = [];
  let rest = text;
  while (rest.length > max) {
    let cut = Math.max(rest.lastIndexOf('. ', max), rest.lastIndexOf('! ', max), rest.lastIndexOf('? ', max));
    if (cut < max / 3) cut = rest.lastIndexOf(' ', max);
    if (cut < max / 3) cut = max;
    out.push(rest.slice(0, cut + 1).trim());
    rest = rest.slice(cut + 1).trim();
  }
  if (rest) out.push(rest);
  return out;
}

function caReadDescribe(m, limit) {
  const media = { photo: caT('Foto'), video: caT('Video'), voice: caT('Sprachnachricht'), audio: caT('Audio'), document: caT('Dokument'), sticker: caT('Sticker') }[m.media] || (m.media ? caT('Anhang') : '');
  let text = caReadClean(m.text || (typeof m.transcript === 'string' ? m.transcript : ''));
  if (m.media === 'document' && m.file && m.file.name) text = `${m.file.name}${text ? `. ${text}` : ''}`;
  if (limit && text.length > limit) {
    const cut = text.lastIndexOf(' ', 200);
    text = caT('{0} … lange Nachricht, einzeln anhören.', text.slice(0, cut > 80 ? cut : 200));
  }
  if (media && text) return `${media}: ${text}`;
  return media || text;
}

class CaReader {
  constructor(onChange) {
    this._onChange = onChange;
    this._audio = new Audio();
    this._audio.preload = 'auto';
    // The silent unlock clip ends on its own; that must not count as a finished
    // message, or the reader stops before the speech arrives (v2.58.3)
    this._audio.addEventListener('ended', () => { if (this.active && !this._isSilent()) this._next(); });
    this._audio.addEventListener('error', () => { if (this.active && !this._unlocking && !this._isSilent()) this._next(); });
    this._queue = [];
    this._urls = new Map();
    this.active = false;
    this.paused = false;
    this.label = '';
    this._run = 0;
  }

  _isSilent() {
    return String(this._audio.currentSrc || this._audio.src || '').startsWith('data:');
  }

  // Must run inside the click: iOS only allows sound started by a tap
  unlock() {
    this._unlocking = true;
    this._audio.src = CA_READ_SILENT;
    const done = () => { this._unlocking = false; };
    const p = this._audio.play();
    if (p && p.then) p.then(done, done); else done();
  }

  start(hass, items, opts = {}) {
    this.stop(false);
    this._hass = hass;
    this._engine = opts.engine || caReadEngine(hass);
    if (!this._engine) throw new Error(caT('Keine Sprachausgabe (TTS) in Home Assistant eingerichtet.'));
    this._language = opts.language || caReadLanguage(hass);
    this._queue = items.filter((it) => it && it.text);
    this._run += 1;
    this.active = this._queue.length > 0;
    this.paused = false;
    this._next(true);
  }

  async _url(text) {
    if (this._urls.has(text)) return this._urls.get(text);
    const body = { engine_id: this._engine, message: text };
    if (this._language) body.language = this._language;
    const p = this._hass.callApi('POST', 'tts_get_url', body).then((res) => res.path || res.url);
    this._urls.set(text, p);
    p.catch(() => this._urls.delete(text));
    return p;
  }

  async _next(first = false) {
    if (!first && this._current && typeof this._current.done === 'function') this._current.done();
    const run = this._run;
    const item = this._queue.shift();
    this._current = item || null;
    if (!item) { this.stop(); return; }
    this.label = item.label || this.label;
    this._changed();
    if (this._queue[0]) this._url(this._queue[0].text).catch(() => {});
    try {
      const url = await this._url(item.text);
      if (run !== this._run) return;
      this._audio.src = url;
      if (!this.paused) await this._audio.play();
    } catch (err) {
      if (run !== this._run) return;
      if (typeof this._onChange === 'function') this._onChange(this, (err && err.message) || caT('Vorlesen ging nicht.'));
      this.stop();
    }
  }

  togglePause() {
    if (!this.active) return;
    this.paused = !this.paused;
    if (this.paused) this._audio.pause(); else this._audio.play().catch(() => {});
    this._changed();
  }

  // Skip the rest of the current chat (items share a group)
  skipGroup() {
    if (!this.active) return;
    const group = this._current && this._current.group;
    if (this._current && typeof this._current.done === 'function') this._current.done();
    this._current = null;
    while (group && this._queue[0] && this._queue[0].group === group) {
      const it = this._queue.shift();
      if (typeof it.done === 'function') it.done();
    }
    this._audio.pause();
    this.paused = false;
    this._next(true);
  }

  stop(notify = true) {
    this._run += 1;
    this._queue = [];
    this._current = null;
    this.active = false;
    this.paused = false;
    this.label = '';
    try { this._audio.pause(); } catch (err) { /* nothing playing */ }
    this._urls.clear();
    if (notify) this._changed();
  }

  _changed() {
    if (typeof this._onChange === 'function') this._onChange(this, null);
  }
}

class ChatAssistantMessenger extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    caKeyActivate(this.shadowRoot);
    this._modules = [];
    this._only = '';
    this._chats = [];
    this._errors = {};
    this._open = null;
    this._messages = [];
    this._filter = '';
    this._mediaUrls = new Map();
    this._unsub = null;
    this._started = false;
    this._loadingOlder = false;
    this._noMore = false;
    this._notice = '';
    this._qr = {};
    this._qrTimer = null;
    this._reply = null;
    this._attach = null;
    this._scheduled = [];
    this._schedOpen = false;
    this._schedPop = false;
    this._attachUrl = null;
    this._rec = null;
    this._sending = false;
    this._jumped = false;
    this._stick = true;
    this._savedTop = 0;
    this._reader = new CaReader((reader, error) => this._renderReader(error));
    this._restoring = false;
    this._search = null;
    this._gallery = null;
    this._galleryObserver = null;
    this._stt = { available: false };
    this._trPending = new Set();
    this._trErrors = {};
    this._trQueue = [];
    this._trActive = 0;
    this.onUnreadChange = null;
    this._onReady = () => this._reload();
    this._onVisibility = () => {
      if (this._visible() && this._open && this._open.unread) this._markRead(this._open);
    };
    this._renderShell();
    caUiStyle(this.shadowRoot);
  }

  // The card moves this element on every re-render; a moved scroll box
  // forgets its position and starts at the top, which also loaded older
  // messages again. Put it back where it was, at the end if it was there (v2.56.1)
  connectedCallback() {
    this._restoring = true;
    requestAnimationFrame(() => {
      const box = this.shadowRoot.querySelector('.msgs');
      if (box) box.scrollTop = this._stick ? box.scrollHeight : this._savedTop;
      setTimeout(() => { this._restoring = false; }, 100);
    });
  }

  showLatest() {
    if (!this._open || this._jumped) return;
    this._stick = true;
    requestAnimationFrame(() => this._scrollEnd());
  }

  _scrollEnd() {
    const box = this.shadowRoot.querySelector('.msgs');
    if (box) box.scrollTop = box.scrollHeight;
  }

  // Show only one messenger; the card has a tab for each (v2.13.3)
  set module(key) {
    const only = key || '';
    if (only === this._only) return;
    this._only = only;
    if (this._open && this._only && this._open.module !== this._only) this._closeChat();
    else if (this._started) this._renderList();
  }

  _shownModules() {
    return this._only ? this._modules.filter((m) => m.key === this._only) : this._modules;
  }

  set hass(hass) {
    caSetLang(hass);
    const first = !this._hass;
    this._hass = hass;
    if (first && hass && hass.connection) this._start();
  }

  destroy() {
    if (this._unsub) {
      this._unsub.then((unsub) => unsub && unsub()).catch(() => {});
      this._unsub = null;
    }
    if (this._hass && this._hass.connection) {
      this._hass.connection.removeEventListener('ready', this._onReady);
    }
    document.removeEventListener('visibilitychange', this._onVisibility);
    if (this._reader) this._reader.stop(false);
    clearInterval(this._qrTimer);
    this._qrTimer = null;
    this._stopRec(true);
    this._setAttach(null);
    if (this._resizeObserver) this._resizeObserver.disconnect();
    this._started = false;
  }

  async _start() {
    if (this._started) return;
    this._started = true;
    this._hass.connection.addEventListener('ready', this._onReady);
    document.addEventListener('visibilitychange', this._onVisibility);
    this._unsub = this._hass.connection.subscribeMessage(
      (event) => this._onEvent(event),
      { type: 'chatassistant/messenger/subscribe' }
    );
    this._unsub.catch(() => {});
    await this._reload();
  }

  async _reload() {
    try {
      this._modules = await this._hass.callWS({ type: 'chatassistant/messenger/modules' });
    } catch (err) {
      this._modules = [];
      this._notice = err && err.code === 'unauthorized' ? caT('Chats sind nur für Administratoren sichtbar.') : caT('Messenger nicht erreichbar.');
      this._renderList();
      return;
    }
    try {
      this._stt = await this._hass.callWS({ type: 'chatassistant/stt/info' });
    } catch (err) {
      this._stt = { available: false };
    }
    this._loadScheduled();
    try {
      this._readInfo = await this._hass.callWS({ type: 'chatassistant/read/info' });
    } catch (err) {
      this._readInfo = null;
    }
    await this._loadChats();
    if (this._open) await this._loadMessages(true);
  }

  async _loadChats() {
    if (!this._modules.some((m) => m.status === 'connected')) {
      this._chats = [];
      this._renderList();
      return;
    }
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/chats', limit: 80 });
      this._chats = res.chats || [];
      this._errors = res.errors || {};
    } catch (err) {
      this._errors = { all: (err && err.message) || caT('Fehler') };
    }
    this._renderList();
    this._emitUnread();
  }

  _emitUnread() {
    const byModule = {};
    let total = 0;
    for (const c of this._chats) {
      const n = c.muted ? 0 : (c.unread || 0);
      byModule[c.module] = (byModule[c.module] || 0) + n;
      total += n;
    }
    if (typeof this.onUnreadChange === 'function') this.onUnreadChange(total, byModule);
  }

  _chatKey(module, id) {
    return `${module}:${id}`;
  }

  _findChat(module, id) {
    return this._chats.find((c) => c.module === module && String(c.id) === String(id));
  }

  _isOpen(module, chatId) {
    return this._open && this._open.module === module && String(this._open.id) === String(chatId);
  }

  _visible() {
    return this.isConnected && document.visibilityState === 'visible';
  }

  _onEvent(event) {
    if (!event || !event.type) return;
    if (event.type === 'scheduled') {
      this._scheduled = Array.isArray(event.items) ? event.items : [];
      this._renderSched();
      return;
    }
    if (event.type === 'status') {
      const idx = this._modules.findIndex((m) => m.key === event.key);
      const mod = { key: event.key, name: event.name, status: event.status, error: event.error, new_chat: !!event.new_chat };
      if (idx >= 0) this._modules[idx] = mod; else this._modules.push(mod);
      if (mod.status === 'pairing' && this._qrTimer) this._fetchQr();
      this._loadChats();
      return;
    }
    if (event.type === 'message' || event.type === 'sent') {
      const msg = event.message;
      if (!msg) return;
      const module = msg.module || event.module;
      let chat = this._findChat(module, msg.chat_id);
      if (!chat) {
        chat = Object.assign({ module, id: msg.chat_id, name: '', unread: 0, kind: 'user' }, event.chat || {});
        this._chats.unshift(chat);
      } else if (event.chat && event.chat.name && !chat.name) {
        chat.name = event.chat.name;
      }
      chat.last_text = (event.chat && event.chat.last_text) || msg.text || chat.last_text;
      chat.last_out = !!msg.out;
      chat.last_ts = msg.ts || chat.last_ts;
      const open = this._isOpen(module, msg.chat_id);
      if (open) {
        this._appendMessage(msg);
        if (!msg.out && this._visible()) this._markRead(chat);
      } else if (!msg.out && event.type === 'message') {
        chat.unread = (chat.unread || 0) + 1;
      }
      if (!chat.pinned) {
        this._chats = this._chats.filter((c) => c !== chat);
        const firstUnpinned = this._chats.findIndex((c) => !c.pinned);
        this._chats.splice(firstUnpinned < 0 ? this._chats.length : firstUnpinned, 0, chat);
      }
      this._renderList();
      this._emitUnread();
      return;
    }
    if (event.type === 'transcript') {
      const key = this._trKey(event.module, event.chat_id, event.message_id);
      this._trPending.delete(key);
      delete this._trErrors[key];
      const m = this._messages.find((x) => this._trKey(x.module, x.chat_id, x.id) === key);
      if (m) {
        m.transcript = event.text || '';
        this._updateTranscript(m);
      }
      return;
    }
    if (event.type === 'read') {
      if (event.outbox) {
        const ids = Array.isArray(event.ids) ? event.ids.map(String) : null;
        if (ids || this._isOpen(event.module, event.chat_id)) {
          // Only the ticks change; redrawing the chat stopped playing media (D9)
          for (const m of this._messages) {
            if (!m.out || m.read || m.module !== event.module) continue;
            if (ids ? ids.includes(String(m.id)) : m.id <= event.max_id) {
              m.read = true;
              const meta = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"] .meta`);
              if (meta) meta.innerHTML = `${caEscape(caMsgTime(m.ts, false))} <span class="read">✓✓</span>`;
            }
          }
        }
      } else {
        const chat = this._findChat(event.module, event.chat_id);
        if (chat && chat.unread) {
          chat.unread = 0;
          this._renderList();
          this._emitUnread();
        }
      }
    }
  }

  _msgSort(m) {
    return typeof m.sort === 'number' ? m.sort : Number(m.id) || 0;
  }

  _appendMessage(msg) {
    if (msg.id === null || msg.id === undefined) return;
    if (this._jumped) {
      // An older part of the chat is shown; the new message waits behind ↓
      this.shadowRoot.querySelector('.to-latest').classList.add('new');
      return;
    }
    if (this._messages.some((m) => String(m.id) === String(msg.id))) return;
    this._messages.push(msg);
    this._messages.sort((a, b) => this._msgSort(a) - this._msgSort(b));
    // The usual case, a new message at the end, is appended: a full redraw
    // cost time on long chats and stopped a voice message being played (D9)
    const box = this.shadowRoot.querySelector('.msgs');
    const n = this._messages.length;
    if (!box || this._messages[n - 1] !== msg || n < 2 || !box.querySelector('.msg')) {
      this._renderMessages(false);
      return;
    }
    const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    const prev = this._messages[n - 2];
    const day = msg.ts ? new Date(msg.ts).toDateString() : '';
    const prevDay = prev.ts ? new Date(prev.ts).toDateString() : '';
    let html = day && day !== prevDay ? `<div class="day">${caEscape(caMsgDayLabel(new Date(msg.ts)))}</div>` : '';
    html += this._msgHtml(msg, this._open.kind === 'group');
    box.insertAdjacentHTML('beforeend', html);
    const el = box.lastElementChild;
    el.querySelectorAll('img.photo, img.preview-img').forEach((img) => this._loadMedia(img));
    if (atBottom || this._stick) box.scrollTop = box.scrollHeight;
    this._autoTranscribe();
  }

  // ---- read aloud (v2.57.0) ----

  _unreadToRead() {
    const mine = this._only ? this._chats.filter((c) => c.module === this._only) : this._chats;
    const skipMuted = !this._readInfo || this._readInfo.skip_muted !== false;
    return mine.filter((c) => c.unread > 0 && !(skipMuted && c.muted) && !String(c.id || '').startsWith('import_'));
  }

  async _readUnread(chats) {
    if (!chats.length) return;
    this._reader.unlock();
    this._readingChat = null;
    const items = [];
    if (chats.length > 1) {
      items.push({ text: caT('{0} ungelesene Chats.', chats.length), label: caT('Ungelesene Chats') });
    }
    for (const chat of chats) {
      let messages = [];
      try {
        const res = await this._hass.callWS({
          type: 'chatassistant/messenger/messages', module: chat.module, chat_id: String(chat.id),
          limit: Math.min(Math.max(chat.unread || 1, 1), 30),
        });
        messages = (res.messages || []).filter((m) => !m.out).slice(-(chat.unread || 1));
      } catch (err) {
        continue;
      }
      if (!messages.length) continue;
      const key = this._chatKey(chat.module, chat.id);
      const n = messages.length;
      const label = chat.name || caT('Unbekannt');
      const group = chat.kind === 'group' && (!this._readInfo || this._readInfo.sender !== false);
      const chatItems = [{ text: `${label}, ${n === 1 ? caT('eine neue Nachricht') : caT('{0} neue Nachrichten', n)}.`, label, group: key, start: key }];
      for (const m of messages) {
        const body = caReadDescribe(m, (this._readInfo && this._readInfo.long) || CA_READ_LONG);
        if (!body) continue;
        chatItems.push({ text: group && m.sender ? `${m.sender}: ${body}` : body, label, group: key });
      }
      chatItems[chatItems.length - 1].done = () => this._markRead(chat);
      items.push(...chatItems);
    }
    if (items.length > 1) items.push({ text: caT('Das waren alle ungelesenen Nachrichten.'), label: caT('Fertig') });
    this._startReader(items);
  }

  _readMessage(m) {
    if (!m) return;
    this._reader.unlock();
    const body = caReadDescribe(m, 0);
    if (!body) return;
    const named = !this._readInfo || this._readInfo.sender !== false;
    const sender = named && this._open && this._open.kind === 'group' && m.sender ? `${m.sender}: ` : '';
    const label = (this._open && this._open.name) || caT('Nachricht');
    const items = caReadChunks(sender + body).map((text) => ({ text, label, msg: String(m.id) }));
    this._startReader(items);
  }

  _messageText(m) {
    if (!m) return '';
    const transcript = typeof m.transcript === 'string' ? m.transcript : '';
    const file = (m.file && m.file.name) || '';
    return String(m.text || transcript || file || '').trim();
  }

  _openMsgMenu(el) {
    const m = this._msgById(el.dataset.id);
    if (!m) return;
    const canRead = !m.out && !!caReadDescribe(m, 0);
    const canCopy = !!this._messageText(m);
    if (!canRead && !canCopy) return;
    this._menuMsg = m;
    const menu = this.shadowRoot.querySelector('.msg-menu');
    menu.innerHTML = `<div class="msg-menu-box" role="menu">
      ${canRead ? `<button type="button" role="menuitem" data-act="read"><ha-icon icon="mdi:volume-high"></ha-icon>${caT('Vorlesen')}</button>` : ''}
      ${canCopy ? `<button type="button" role="menuitem" data-act="copy"><ha-icon icon="mdi:content-copy"></ha-icon>${caT('Kopieren')}</button>` : ''}
    </div>`;
    menu.hidden = false;
    const box = menu.querySelector('.msg-menu-box');
    const host = menu.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    const h = box.offsetHeight || 104;
    const below = r.bottom - host.top + 6;
    const top = below + h > host.height - 8 ? Math.max(8, r.top - host.top - h - 6) : below;
    box.style.top = `${Math.min(Math.max(8, top), Math.max(8, host.height - h - 8))}px`;
    box.style[m.out ? 'right' : 'left'] = '12px';
    el.classList.add('pressing');
    this._menuEl = el;
  }

  _closeMsgMenu() {
    const menu = this.shadowRoot && this.shadowRoot.querySelector('.msg-menu');
    if (menu) menu.hidden = true;
    if (this._menuEl) this._menuEl.classList.remove('pressing');
    this._menuEl = null;
  }

  async _msgMenuAction(act) {
    const m = this._menuMsg;
    this._closeMsgMenu();
    if (!m) return;
    if (act === 'read') this._readMessage(m);
    else if (act === 'copy') {
      const ok = await caCopyText(this._messageText(m));
      this._toast(ok ? caT('Nachricht kopiert.') : caT('Kopieren ging nicht.'), ok);
    }
  }

  // '' = this device, else a speaker from the settings (v2.58.0)
  _readTargets() {
    return (this._readInfo && this._readInfo.targets) || [];
  }

  _readTarget() {
    let saved = '';
    try { saved = localStorage.getItem('chatassistant_read_target') || ''; } catch (err) { /* private mode */ }
    return this._readTargets().some((t) => t.entity_id === saved) ? saved : '';
  }

  _setReadTarget(entityId) {
    try { localStorage.setItem('chatassistant_read_target', entityId || ''); } catch (err) { /* private mode */ }
  }

  _toggleReadPop(show) {
    const pop = this.shadowRoot.querySelector('.read-pop');
    const open = show ?? pop.hidden;
    if (!open) { pop.hidden = true; return; }
    const current = this._readTarget();
    const opts = [{ entity_id: '', name: caT('Dieses Gerät'), echo: false }, ...this._readTargets()];
    pop.innerHTML = `<div class="read-pop-title">${caT('Vorlesen auf')}</div>${opts.map((t) => `
      <button type="button" class="read-opt ${t.entity_id === current ? 'on' : ''}" data-target="${caEscape(t.entity_id)}">
        <ha-icon icon="mdi:${t.entity_id ? (t.echo ? 'speaker-message' : 'speaker') : 'cellphone-sound'}"></ha-icon>${caEscape(t.name)}
      </button>`).join('')}`;
    pop.hidden = false;
  }

  async _startReader(items) {
    const target = this._readTarget();
    if (target) {
      this._reader.stop();
      const name = (this._readTargets().find((t) => t.entity_id === target) || {}).name || target;
      try {
        await this._hass.callWS({ type: 'chatassistant/read/speak', target, texts: items.map((it) => it.text).slice(0, 200) });
        this._toast(caT('Wird auf {0} vorgelesen.', name), true);
        items.forEach((it) => { if (typeof it.done === 'function') it.done(); });
      } catch (err) {
        this._toast(caT('Vorlesen auf {0} ging nicht: {1}', name, (err && err.message) || ''));
      }
      return;
    }
    try {
      const info = this._readInfo || {};
      this._reader.start(this._hass, items, { engine: info.engine, language: info.language });
    } catch (err) {
      this._toast(err.message);
    }
  }

  _renderReader(error) {
    if (error) this._toast(caT('Vorlesen ging nicht: {0}', error));
    const r = this._reader;
    const bar = this.shadowRoot.querySelector('.reader-bar');
    if (!bar) return;
    bar.hidden = !r.active;
    bar.querySelector('.reader-label').textContent = r.label;
    const pause = bar.querySelector('[data-read="pause"]');
    pause.setAttribute('aria-label', r.paused ? caT('Weiter') : caT('Pause'));
    pause.innerHTML = `<ha-icon icon="mdi:${r.paused ? 'play' : 'pause'}"></ha-icon>`;
    const cur = r._current;
    const chatKey = r.active && cur && cur.group ? cur.group : null;
    if (chatKey !== this._readingChat) {
      this._readingChat = chatKey;
      this._renderList();
    }
    this.shadowRoot.querySelectorAll('.msg.reading').forEach((el) => el.classList.remove('reading'));
    if (r.active && cur && cur.msg) {
      const el = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(cur.msg)}"]`);
      if (el) el.classList.add('reading');
    }
  }

  async _markRead(chat) {
    if (!chat) return;
    const had = chat.unread;
    chat.unread = 0;
    if (had) { this._renderList(); this._emitUnread(); }
    try {
      await this._hass.callWS({ type: 'chatassistant/messenger/mark_read', module: chat.module, chat_id: String(chat.id) });
    } catch (err) {
      /* not critical */
    }
  }

  async _openChat(module, id, fallbackChat = null) {
    this._closeMsgMenu();
    const chat = this._findChat(module, id) || fallbackChat;
    if (!chat) return;
    this._open = chat;
    this._messages = [];
    this._noMore = false;
    this._resetChatState();
    this.shadowRoot.querySelector('.wrap').dataset.mode = 'chat';
    this._renderHeader();
    this._renderList();
    this._renderMessages(true);
    this._renderSched();
    await this._loadMessages(true);
    if (!String(chat.id || '').startsWith('import_')) this._markRead(chat);
    const input = this.shadowRoot.querySelector('textarea');
    if (input && !String(chat.id || '').startsWith('import_') && window.matchMedia('(pointer: fine)').matches) input.focus();
  }

  _resetChatState() {
    this._stopRec(true);
    this._closeSchedPop();
    this._schedOpen = false;
    this._reply = null;
    this._setAttach(null);
    this._closeSearch();
    this._closeGallery();
    this._setJumped(false);
    const input = this.shadowRoot.querySelector('textarea');
    if (input) { input.value = ''; this._autoGrow(input); }
    this._renderComposer();
  }

  _closeChat() {
    this._open = null;
    this._messages = [];
    this._resetChatState();
    this.shadowRoot.querySelector('.wrap').dataset.mode = 'list';
    this._renderHeader();
    this._renderList();
    this._renderMessages(true);
  }

  async _loadMessages(scrollToEnd) {
    const chat = this._open;
    if (!chat) return;
    const box = this.shadowRoot.querySelector('.msgs');
    box.dataset.loading = '1';
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/messages',
        module: chat.module,
        chat_id: String(chat.id),
        limit: 40,
      });
      if (this._open !== chat) return;
      this._messages = res.messages || [];
      this._noMore = this._messages.length < 40;
      this._setJumped(false);
      this._renderMessages(scrollToEnd);
    } catch (err) {
      this._toast(caT('Nachrichten konnten nicht geladen werden: {0}', (err && err.message) || ''));
    } finally {
      delete box.dataset.loading;
    }
  }

  async _loadOlder() {
    const chat = this._open;
    if (!chat || this._loadingOlder || this._noMore || !this._messages.length) return;
    this._loadingOlder = true;
    const box = this.shadowRoot.querySelector('.msgs');
    const prevHeight = box.scrollHeight;
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/messages',
        module: chat.module,
        chat_id: String(chat.id),
        limit: 40,
        before: this._messages[0].cursor ?? this._messages[0].id,
      });
      if (this._open !== chat) return;
      const older = (res.messages || []).filter((m) => !this._messages.some((x) => String(x.id) === String(m.id)));
      this._noMore = (res.messages || []).length < 40 || !older.length;
      this._messages = older.concat(this._messages);
      this._renderMessages(false);
      box.scrollTop = box.scrollHeight - prevHeight;
    } catch (err) {
      /* try again on next scroll */
    } finally {
      this._loadingOlder = false;
    }
  }

  async _send() {
    const chat = this._open;
    const input = this.shadowRoot.querySelector('textarea');
    const text = (input.value || '').trim();
    if (!chat || this._sending) return;
    const max = this._attach ? CA_MSG_CAPTION_MAX : CA_MSG_TEXT_MAX;
    if (text.length > max) {
      this._toast(this._attach
        ? caT('Die Bildunterschrift ist zu lang: {0} von höchstens {1} Zeichen.', text.length, max)
        : caT('Die Nachricht ist zu lang: {0} von höchstens {1} Zeichen. Teile sie bitte auf.', text.length, max));
      return;
    }
    if (this._attach) {
      const file = this._attach;
      const ok = await this._upload(file, { caption: text });
      if (ok && this._open === chat) {
        input.value = '';
        this._autoGrow(input);
        this._setAttach(null);
      }
      return;
    }
    if (!text) return;
    this._sending = true;
    this._renderComposer();
    try {
      const req = { type: 'chatassistant/messenger/send', module: chat.module, chat_id: String(chat.id), text };
      if (this._reply) req.reply_to = String(this._reply.id);
      const res = await this._hass.callWS(req);
      input.value = '';
      this._autoGrow(input);
      this._setReply(null);
      if (res && res.message && res.message.id != null) {
        this._onEvent({ type: 'sent', module: chat.module, message: res.message });
      }
    } catch (err) {
      this._toast(caT('Senden fehlgeschlagen: {0}', (err && err.message) || ''));
    } finally {
      this._sending = false;
      this._renderComposer();
    }
  }

  async _upload(file, { caption = '', voice = false } = {}) {
    const chat = this._open;
    if (!chat || !file) return false;
    if (file.size > CA_MSG_UPLOAD_MAX) {
      this._toast(caT('Die Datei ist zu groß (höchstens 15 MB).'));
      return false;
    }
    this._sending = true;
    this._renderComposer();
    this._toast(voice ? caT('Sprachnachricht wird gesendet …') : caT('Wird gesendet …'), true);
    const form = new FormData();
    form.append('file', file, file.name || (voice ? 'voice.webm' : 'datei'));
    if (caption) form.append('caption', caption);
    if (this._reply) form.append('reply_to', String(this._reply.id));
    if (voice) form.append('voice', '1');
    try {
      const resp = await this._hass.fetchWithAuth(
        `/api/chatassistant/messenger/upload/${encodeURIComponent(chat.module)}/${encodeURIComponent(String(chat.id))}`,
        { method: 'POST', body: form }
      );
      let res = null;
      try { res = await resp.json(); } catch (err) { res = null; }
      if (!resp.ok) throw new Error((res && res.message) || `HTTP ${resp.status}`);
      this._hideToast();
      this._setReply(null);
      if (res && res.message && res.message.id != null) {
        this._onEvent({ type: 'sent', module: chat.module, message: res.message });
      }
      return true;
    } catch (err) {
      this._toast(caT('Senden fehlgeschlagen: {0}', (err && err.message) || ''));
      return false;
    } finally {
      this._sending = false;
      this._renderComposer();
    }
  }

  // ---- answer, attachment, voice recording -------------------------------

  _msgById(id) {
    return this._messages.find((m) => String(m.id) === String(id));
  }

  _msgPreview(m) {
    if (!m) return '';
    const label = m.media ? (CA_MSG_MEDIA_LABELS[m.media] || '📎') : '';
    if (m.file && m.file.name && m.media === 'document') return `📎 ${m.file.name}${m.text ? ` ${m.text}` : ''}`;
    return [label, m.text || ''].filter(Boolean).join(' ');
  }

  _setReply(m) {
    this._reply = m ? { id: m.id, text: this._msgPreview(m).slice(0, 200), sender: m.out ? 'Du' : (m.sender || this._open?.name || '') } : null;
    const bar = this.shadowRoot.querySelector('.reply-bar');
    bar.hidden = !this._reply;
    bar.innerHTML = this._reply ? `
      <div class="bar-text"><strong>↩ ${caEscape(this._reply.sender || caT('Antwort'))}</strong><span>${caEscape(this._reply.text || '…')}</span></div>
      <button type="button" class="icon-btn" data-act="cancel-reply" aria-label="${caT('Antwort abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>` : '';
    if (m) {
      const input = this.shadowRoot.querySelector('textarea');
      if (input) input.focus();
    }
  }

  _setAttach(file) {
    if (this._attachUrl) { URL.revokeObjectURL(this._attachUrl); this._attachUrl = null; }
    this._attach = file || null;
    const bar = this.shadowRoot.querySelector('.attach-bar');
    if (!bar) return;
    bar.hidden = !file;
    if (!file) { bar.innerHTML = ''; this._renderComposer(); return; }
    const isImage = /^image\/(jpeg|png|webp|gif)$/.test(file.type);
    if (isImage) this._attachUrl = URL.createObjectURL(file);
    bar.innerHTML = `
      ${isImage ? `<img class="thumb" alt="" src="${caEscape(this._attachUrl)}">` : '<span class="file-icon"><ha-icon class="ca-i" icon="mdi:paperclip"></ha-icon></span>'}
      <div class="bar-text"><strong>${caEscape(file.name || caT('Bild'))}</strong><span>${caT('{0} · Text wird als Bildunterschrift gesendet', caEscape(caMsgSize(file.size)))}</span></div>
      <button type="button" class="icon-btn" data-act="cancel-attach" aria-label="${caT('Anhang entfernen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
    this._renderComposer();
  }

  _canRecord() {
    return !!(window.MediaRecorder && navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  }

  _renderComposer() {
    const root = this.shadowRoot;
    const send = root.querySelector('.send');
    const input = root.querySelector('textarea');
    const composer = root.querySelector('.composer');
    const recBar = root.querySelector('.rec-bar');
    if (!send || !input) return;
    const readOnly = !!(this._open && String(this._open.id || '').startsWith('import_'));
    if (composer) composer.hidden = readOnly;
    const recording = !readOnly && !!this._rec;
    recBar.hidden = !recording;
    composer.classList.toggle('recording', recording);
    const mic = !this._attach && !(input.value || '').trim() && this._canRecord();
    send.dataset.mode = mic ? 'mic' : 'send';
    send.innerHTML = this._sending ? '…' : `<ha-icon icon="mdi:${mic ? 'microphone' : 'send'}"></ha-icon>`;
    send.setAttribute('aria-label', mic ? caT('Sprachnachricht aufnehmen') : caT('Senden'));
    send.disabled = this._sending || readOnly;
    root.querySelector('.attach').disabled = this._sending || readOnly;
    const sched = root.querySelector('.schedule');
    if (sched) sched.hidden = readOnly || recording || !!this._attach || !(input.value || '').trim();
    if (sched && sched.hidden && this._schedPop) this._closeSchedPop();
  }

  // ---------- Scheduled messages (v2.24.0) ----------
  async _loadScheduled() {
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/scheduled' });
      this._scheduled = (res && res.items) || [];
    } catch (err) {
      this._scheduled = [];
    }
    this._renderSched();
  }

  _schedForOpen() {
    if (!this._open) return [];
    return this._scheduled.filter((i) => i.module === this._open.module && String(i.chat_id) === String(this._open.id));
  }

  _renderSched() {
    const bar = this.shadowRoot.querySelector('.sched-bar');
    if (!bar) return;
    const items = this._schedForOpen();
    bar.hidden = !items.length;
    if (!items.length) { bar.innerHTML = ''; return; }
    const failed = items.filter((i) => i.status === 'failed').length;
    const head = `<button type="button" class="sched-head" data-act="sched-toggle" aria-expanded="${this._schedOpen}">
        <ha-icon icon="mdi:clock-outline"></ha-icon>
        <span>${items.length === 1 ? caT('1 geplante Nachricht') : caT('{0} geplante Nachrichten', items.length)}${failed ? ` · <b class="sched-fail">${caT('{0} nicht gesendet', failed)}</b>` : caT(' · nächste {0}', caSchedLabel(items[0].due * 1000))}</span>
        <ha-icon icon="mdi:chevron-${this._schedOpen ? 'up' : 'down'}"></ha-icon>
      </button>`;
    const list = this._schedOpen ? `<div class="sched-list">${items.map((i) => `
        <div class="sched-item ${i.status === 'failed' ? 'failed' : ''}">
          <div class="sched-main">
            <div class="sched-when">${i.status === 'failed' ? caT('Nicht gesendet{0} · ', i.error === 'missed' ? ' (HA war aus)' : '') : ''}${caSchedLabel(i.due * 1000)}</div>
            <div class="sched-text">${caEscape(i.text)}</div>
          </div>
          <button type="button" class="icon-btn" data-act="sched-now" data-id="${caEscape(i.id)}" title="${caT('Jetzt senden')}" aria-label="${caT('Jetzt senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
          <button type="button" class="icon-btn" data-act="sched-cancel" data-id="${caEscape(i.id)}" title="${caT('Löschen')}" aria-label="${caT('Geplante Nachricht löschen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
        </div>`).join('')}</div>` : '';
    bar.innerHTML = head + list;
  }

  _openSchedPop() {
    const pop = this.shadowRoot.querySelector('.sched-pop');
    const now = new Date();
    const at = (days, h, m = 0) => { const d = new Date(now); d.setDate(d.getDate() + days); d.setHours(h, m, 0, 0); return d; };
    const chips = [{ label: caT('In 1 Std.'), d: new Date(now.getTime() + 3600e3) }];
    // Shortly after midnight "morning" usually means today
    if (now.getHours() < 6) chips.push({ label: caT('Heute 07:00'), d: at(0, 7) });
    if (now.getHours() < 17) chips.push({ label: caT('Heute 18:00'), d: at(0, 18) });
    chips.push({ label: caT('Morgen 07:00'), d: at(1, 7) }, { label: caT('Morgen 09:00'), d: at(1, 9) });
    const local = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    pop.innerHTML = `
      <div class="sched-pop-title">${caT('Später senden')}</div>
      <div class="sched-chips">${chips.map((c) => `<button type="button" class="sched-chip" data-act="sched-chip" data-due="${local(c.d)}">${c.label}</button>`).join('')}</div>
      <div class="sched-row">
        <input type="datetime-local" class="sched-input" aria-label="${caT('Datum und Uhrzeit')}" min="${local(now)}" value="${local(chips[chips.length > 2 ? 2 : 1].d)}">
        <button type="button" class="sched-ok" data-act="sched-confirm">${caT('Planen')}</button>
        <button type="button" class="icon-btn" data-act="sched-close" aria-label="${caT('Abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>
      </div>`;
    pop.hidden = false;
    this._schedPop = true;
    const input = pop.querySelector('.sched-input');
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); this._confirmSched(); }
      if (ev.key === 'Escape') this._closeSchedPop();
    });
  }

  _closeSchedPop() {
    const pop = this.shadowRoot.querySelector('.sched-pop');
    if (pop) { pop.hidden = true; pop.innerHTML = ''; }
    this._schedPop = false;
  }

  async _confirmSched() {
    const chat = this._open;
    const textarea = this.shadowRoot.querySelector('textarea');
    const input = this.shadowRoot.querySelector('.sched-input');
    const text = (textarea.value || '').trim();
    if (!chat || !text || !input) return;
    const due = new Date(input.value);
    if (!input.value || Number.isNaN(due.getTime())) { this._toast(caT('Bitte Datum und Uhrzeit wählen.')); return; }
    if (due.getTime() < Date.now() + 30000) { this._toast(caT('Der Zeitpunkt liegt in der Vergangenheit.')); return; }
    if (text.length > CA_MSG_TEXT_MAX) { this._toast(caT('Die Nachricht ist zu lang: {0} von höchstens {1} Zeichen.', text.length, CA_MSG_TEXT_MAX)); return; }
    try {
      await this._hass.callWS({ type: 'chatassistant/messenger/schedule', module: chat.module, chat_id: String(chat.id), chat_name: chat.name || '', text, due: due.toISOString() });
      textarea.value = '';
      this._autoGrow(textarea);
      this._closeSchedPop();
      this._renderComposer();
      this._toast(caT('Geplant: {0}', caSchedLabel(due.getTime())), true);
      setTimeout(() => this._hideToast(), 2500);
    } catch (err) {
      this._toast(caT('Planen fehlgeschlagen: {0}', (err && err.message) || ''));
    }
  }

  async _schedAction(name, el) {
    if (name === 'sched-toggle') { this._schedOpen = !this._schedOpen; this._renderSched(); return; }
    if (name === 'sched-close') { this._closeSchedPop(); return; }
    if (name === 'sched-confirm') { this._confirmSched(); return; }
    if (name === 'sched-chip') {
      const input = this.shadowRoot.querySelector('.sched-input');
      if (input) input.value = el.dataset.due;
      this._confirmSched();
      return;
    }
    const action = name === 'sched-now' ? 'send_now' : 'cancel';
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/schedule_update', schedule_id: el.dataset.id, action });
      if (action === 'send_now' && res && res.item && res.item.status === 'failed') this._toast(caT('Senden fehlgeschlagen: {0}', res.item.error || ''));
    } catch (err) {
      this._toast(caT('Das hat nicht geklappt: {0}', (err && err.message) || ''));
    }
  }

  async _startRec() {
    if (this._rec || this._sending || !this._open) return;
    if (!this._canRecord()) { this._toast(caT('Aufnehmen wird von diesem Browser nicht unterstützt.')); return; }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      this._toast(caT('Kein Zugriff auf das Mikrofon (Freigabe im Browser/der App erlauben).'));
      return;
    }
    const type = ['audio/ogg;codecs=opus', 'audio/webm;codecs=opus', 'audio/mp4'].find((t) => MediaRecorder.isTypeSupported(t)) || '';
    let recorder;
    try {
      recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    } catch (err) {
      stream.getTracks().forEach((t) => t.stop());
      this._toast(caT('Aufnahme konnte nicht gestartet werden.'));
      return;
    }
    const chat = this._open;
    const rec = { recorder, stream, chunks: [], start: Date.now(), cancel: false, timer: null };
    recorder.ondataavailable = (ev) => { if (ev.data && ev.data.size) rec.chunks.push(ev.data); };
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      if (this._rec === rec) this._rec = null;
      this._renderComposer();
      if (rec.cancel || !rec.chunks.length || this._open !== chat) return;
      const mime = (recorder.mimeType || type || 'audio/webm').split(';')[0];
      const ext = mime.includes('mp4') ? 'm4a' : (mime.includes('ogg') ? 'ogg' : 'webm');
      this._upload(new File(rec.chunks, `voice.${ext}`, { type: mime }), { voice: true });
    };
    this._rec = rec;
    const clock = this.shadowRoot.querySelector('.rec-time');
    const tick = () => {
      const ms = Date.now() - rec.start;
      const sec = Math.floor(ms / 1000);
      clock.textContent = `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;
      if (ms >= CA_MSG_REC_MAX_MS) this._stopRec(false);
    };
    tick();
    rec.timer = setInterval(tick, 500);
    recorder.start(1000);
    this._renderComposer();
  }

  _stopRec(cancel) {
    const rec = this._rec;
    if (!rec) return;
    rec.cancel = cancel;
    try {
      if (rec.recorder.state !== 'inactive') rec.recorder.stop();
      else rec.recorder.onstop();
    } catch (err) {
      rec.stream.getTracks().forEach((t) => t.stop());
      clearInterval(rec.timer);
      this._rec = null;
      this._renderComposer();
    }
  }

  // ---- media playback and downloads ---------------------------------------

  _mediaPath(m) {
    return `/api/chatassistant/messenger/media/${m.module}/${m.chat_id}/${m.id}`;
  }

  async _signedMedia(path) {
    if (this._mediaUrls.has(path)) return this._mediaUrls.get(path);
    const res = await this._hass.callWS({ type: 'auth/sign_path', path, expires: 86400 });
    this._mediaUrls.set(path, res.path);
    return res.path;
  }

  async _play(button) {
    const path = button.dataset.media;
    button.disabled = true;
    try {
      const url = await this._signedMedia(path);
      const el = document.createElement(button.dataset.kind === 'video' ? 'video' : 'audio');
      el.controls = true;
      el.autoplay = true;
      el.preload = 'auto';
      if (el.tagName === 'VIDEO') { el.playsInline = true; el.className = 'video'; } else { el.className = 'audio'; }
      el.onerror = () => {
        this._mediaUrls.delete(path);
        const note = document.createElement('div');
        note.className = 'media';
        note.textContent = caT('{0} nicht verfügbar (zu groß oder nur am Handy)', button.dataset.label || caT('Anhang'));
        el.replaceWith(note);
      };
      el.src = url;
      button.replaceWith(el);
    } catch (err) {
      button.disabled = false;
      this._toast(caT('Konnte nicht geladen werden.'));
    }
  }

  async _download(link) {
    try {
      const url = await this._signedMedia(link.dataset.media);
      const a = document.createElement('a');
      a.href = url;
      a.download = link.dataset.name || 'datei';
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      this._toast(caT('Datei konnte nicht geladen werden.'));
    }
  }

  // ---- media, links and documents of a chat (v2.21.0) ---------------------

  _openGallery(kind = 'media') {
    const chat = this._open;
    if (!chat) return;
    this._closeSearch();
    const root = this.shadowRoot;
    const pane = root.querySelector('.gallery');
    pane.hidden = false;
    root.querySelector('.g-title').textContent = chat.name || caT('Chat');
    this._galleryTab(kind);
    pane.focus({ preventScroll: true });
  }

  _closeGallery() {
    const root = this.shadowRoot;
    const pane = root && root.querySelector('.gallery');
    this._closeViewer();
    this._gallery = null;
    if (this._galleryObserver) { this._galleryObserver.disconnect(); this._galleryObserver = null; }
    if (!pane) return;
    pane.hidden = true;
    pane.querySelector('.g-body').innerHTML = '';
  }

  _galleryTab(kind) {
    const chat = this._open;
    if (!chat) return;
    this._gallery = { chat, kind, items: [], next: null, done: false, loading: false, error: '', scanned: 0 };
    this.shadowRoot.querySelectorAll('.g-tab').forEach((t) => t.setAttribute('aria-selected', String(t.dataset.kind === kind)));
    this.shadowRoot.querySelector('.g-body').scrollTop = 0;
    this._renderGallery();
    this._loadGallery();
  }

  async _loadGallery() {
    const g = this._gallery;
    if (!g || g.loading || g.done) return;
    g.loading = true;
    g.error = '';
    this._renderGallery();
    try {
      const req = { type: 'chatassistant/messenger/media', module: g.chat.module, chat_id: String(g.chat.id), kind: g.kind, limit: 60 };
      if (g.next !== null && g.next !== undefined) req.before = g.next;
      const res = await this._hass.callWS(req);
      if (this._gallery !== g) return;
      const known = new Set(g.items.map((m) => String(m.id)));
      (res.items || []).forEach((m) => { if (!known.has(String(m.id))) g.items.push(m); });
      g.next = res.next ?? null;
      g.done = g.next === null;
      g.scanned += Number(res.scanned) || 0;
    } catch (err) {
      if (this._gallery !== g) return;
      g.error = (err && err.message) || caT('Fehler');
    }
    g.loading = false;
    this._renderGallery();
  }

  _renderGallery() {
    const g = this._gallery;
    const body = this.shadowRoot.querySelector('.g-body');
    if (!g || !body) return;
    const tab = CA_GALLERY_TABS.find((t) => t.kind === g.kind) || CA_GALLERY_TABS[0];
    const groups = [];
    g.items.forEach((m, idx) => {
      const label = caMsgMonthLabel(m.ts);
      if (!groups.length || groups[groups.length - 1].label !== label) groups.push({ label, rows: [] });
      groups[groups.length - 1].rows.push({ m, idx });
    });
    let html = groups.map((grp) => `<div class="g-month">${caEscape(grp.label)}</div>${
      g.kind === 'media'
        ? `<div class="g-grid">${grp.rows.map(({ m, idx }) => this._galleryTileHtml(m, idx)).join('')}</div>`
        : grp.rows.map(({ m, idx }) => (g.kind === 'docs' ? this._galleryDocHtml(m, idx) : this._galleryLinkHtml(m, idx))).join('')
    }`).join('');
    if (g.loading) html += `<div class="hint">${caT('Wird geladen …')}</div>`;
    else if (g.error) html += `<div class="hint">${caT('Konnte nicht geladen werden: {0}', caEscape(g.error))}</div><button type="button" class="g-more" data-g="more">${caT('Nochmal versuchen')}</button>`;
    else if (!g.items.length && g.done) html += `<div class="hint">${caT('{0} in diesem Chat.', caEscape(tab.empty))}</div>`;
    else if (!g.done) {
      const note = g.items.length ? caT('Ältere laden') : caT('Weiter suchen ({0} Nachrichten durchsucht)', g.scanned);
      html += `<button type="button" class="g-more" data-g="more">${caEscape(note)}</button>`;
    }
    body.innerHTML = html;
    this._observeGalleryThumbs(body);
  }

  _galleryTileHtml(m, idx) {
    if (m.media === 'video') {
      return `<button type="button" class="g-tile video" data-idx="${idx}" aria-label="${caT('Video vom {0}', caEscape(caMsgTime(m.ts, true)))}"><ha-icon icon="mdi:play-circle-outline"></ha-icon><span class="g-badge"><ha-icon icon="mdi:video" style="--mdc-icon-size:14px"></ha-icon></span></button>`;
    }
    return `<button type="button" class="g-tile" data-idx="${idx}" aria-label="${caT('Foto vom {0}', caEscape(caMsgTime(m.ts, true)))}"><img alt="" data-src="${caEscape(this._mediaPath(m))}"></button>`;
  }

  _galleryDocHtml(m, idx) {
    const file = m.file || {};
    const name = file.name || (m.media === 'audio' ? caT('Audio') : caT('Datei'));
    const meta = [caMsgSize(file.size), caMsgTime(m.ts, true), m.out ? 'Du' : (m.sender || '')].filter(Boolean).join(' · ');
    return `<div class="g-row" data-idx="${idx}">
        <div class="g-ico"><ha-icon icon="${caMsgFileIcon(m)}"></ha-icon></div>
        <a class="g-main" href="#" data-g="file" data-media="${caEscape(this._mediaPath(m))}" data-name="${caEscape(file.name || 'datei')}">
          <span class="g-name">${caEscape(name)}</span><span class="g-meta">${caEscape(meta)}</span>
        </a>
        <button type="button" class="icon-btn" data-g="jump" title="${caT('Im Chat zeigen')}" aria-label="${caT('Im Chat zeigen')}"><ha-icon icon="mdi:message-arrow-left-outline"></ha-icon></button>
      </div>`;
  }

  _galleryLinkHtml(m, idx) {
    const urls = caMsgLinksOf(m);
    if (!urls.length) return '';
    const url = urls[0];
    const title = (m.link && m.link.url === url && m.link.title) || caMsgHost(url) || url;
    const snip = String(m.text || '').replace(/\s+/g, ' ').trim();
    const extra = urls.length > 1 ? ` (+${urls.length - 1})` : '';
    return `<div class="g-row" data-idx="${idx}">
        <div class="g-ico"><ha-icon icon="mdi:link-variant"></ha-icon></div>
        <a class="g-main" href="${caEscape(url)}" target="_blank" rel="noopener noreferrer">
          <span class="g-name">${caEscape(title)}</span>
          <span class="g-url">${caEscape(url)}${caEscape(extra)}</span>
          ${snip && snip !== url ? `<span class="g-snip">${caEscape(snip)}</span>` : ''}
          <span class="g-meta">${caEscape([caMsgTime(m.ts, true), m.out ? 'Du' : (m.sender || '')].filter(Boolean).join(' · '))}</span>
        </a>
        <button type="button" class="icon-btn" data-g="jump" title="${caT('Im Chat zeigen')}" aria-label="${caT('Im Chat zeigen')}"><ha-icon icon="mdi:message-arrow-left-outline"></ha-icon></button>
      </div>`;
  }

  // Thumbnails are signed and loaded only when they scroll into view
  _observeGalleryThumbs(body) {
    if (this._galleryObserver) this._galleryObserver.disconnect();
    const imgs = Array.from(body.querySelectorAll('.g-tile img[data-src]'));
    const load = (img) => {
      img.dataset.media = img.dataset.src;
      img.removeAttribute('data-src');
      this._loadMedia(img);
    };
    if (!('IntersectionObserver' in window)) { imgs.forEach(load); return; }
    this._galleryObserver = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return;
        this._galleryObserver.unobserve(e.target);
        load(e.target);
      });
    }, { root: body, rootMargin: '200px' });
    imgs.forEach((img) => this._galleryObserver.observe(img));
  }

  _galleryJump(idx) {
    const g = this._gallery;
    const m = g && g.items[idx];
    if (!m) return;
    this._closeGallery();
    this._jumpTo(m);
  }

  // Full-screen viewer with swipe and arrow keys; only photos and videos
  async _openViewer(idx) {
    const g = this._gallery;
    const m = g && g.items[idx];
    if (!m) return;
    const root = this.shadowRoot;
    const viewer = root.querySelector('.g-viewer');
    const stage = viewer.querySelector('.g-stage');
    this._viewerIdx = idx;
    viewer.hidden = false;
    viewer.querySelector('.g-vinfo').innerHTML = `<strong>${caEscape(m.out ? 'Du' : (m.sender || g.chat.name || ''))}</strong><span>${caEscape(new Date(m.ts).toLocaleString(caLocale(), { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }))}</span>`;
    viewer.querySelector('.g-nav.prev').disabled = idx <= 0;
    viewer.querySelector('.g-nav.next').disabled = idx >= g.items.length - 1 && g.done;
    stage.innerHTML = '<div class="hint">…</div>';
    viewer.focus?.();
    try {
      const url = await this._signedMedia(this._mediaPath(m));
      if (this._viewerIdx !== idx || viewer.hidden) return;
      const el = document.createElement(m.media === 'video' ? 'video' : 'img');
      if (m.media === 'video') { el.controls = true; el.autoplay = true; el.playsInline = true; } else { el.alt = caT('Foto'); }
      el.onerror = () => { this._mediaUrls.delete(this._mediaPath(m)); stage.innerHTML = `<div class="hint">${caT('Nicht verfügbar (zu groß oder nur am Handy)')}</div>`; };
      el.src = url;
      stage.innerHTML = '';
      stage.appendChild(el);
      if (m.text) {
        const cap = document.createElement('div');
        cap.className = 'g-cap';
        cap.textContent = m.text;
        stage.appendChild(cap);
      }
    } catch (err) {
      stage.innerHTML = `<div class="hint">${caT('Konnte nicht geladen werden.')}</div>`;
    }
  }

  _closeViewer() {
    const viewer = this.shadowRoot && this.shadowRoot.querySelector('.g-viewer');
    if (!viewer || viewer.hidden) return;
    viewer.hidden = true;
    viewer.querySelector('.g-stage').innerHTML = '';
    this._viewerIdx = null;
  }

  async _viewerStep(delta) {
    const g = this._gallery;
    if (!g || this._viewerIdx === null || this._viewerIdx === undefined) return;
    const next = this._viewerIdx + delta;
    if (next < 0) return;
    if (next >= g.items.length) {
      if (g.done) return;
      await this._loadGallery();
      if (next >= g.items.length) return;
    }
    this._openViewer(next);
  }

  _viewerSave() {
    const g = this._gallery;
    const m = g && g.items[this._viewerIdx];
    if (!m) return;
    const ext = m.media === 'video' ? 'mp4' : 'jpg';
    this._download({ dataset: { media: this._mediaPath(m), name: (m.file && m.file.name) || `${m.media}-${m.id}.${ext}` } });
  }

  _wireGallery() {
    const pane = this.shadowRoot.querySelector('.gallery');
    const body = pane.querySelector('.g-body');
    const viewer = pane.querySelector('.g-viewer');
    pane.addEventListener('click', (ev) => {
      const tab = ev.target.closest('.g-tab');
      if (tab) { if (!this._gallery || this._gallery.kind !== tab.dataset.kind) this._galleryTab(tab.dataset.kind); return; }
      const tile = ev.target.closest('.g-tile');
      if (tile) { this._openViewer(Number(tile.dataset.idx)); return; }
      const act = ev.target.closest('[data-g]');
      if (!act) return;
      const name = act.dataset.g;
      const row = act.closest('[data-idx]');
      if (name === 'close') this._closeGallery();
      else if (name === 'more') this._loadGallery();
      else if (name === 'jump' && row) this._galleryJump(Number(row.dataset.idx));
      else if (name === 'file') { ev.preventDefault(); this._download(act); }
      else if (name === 'vclose') this._closeViewer();
      else if (name === 'prev') this._viewerStep(-1);
      else if (name === 'next') this._viewerStep(1);
      else if (name === 'vsave') this._viewerSave();
      else if (name === 'vjump') { const i = this._viewerIdx; this._closeViewer(); this._galleryJump(i); }
    });
    pane.addEventListener('keydown', (ev) => {
      if (!viewer.hidden) {
        if (ev.key === 'ArrowLeft') { ev.preventDefault(); this._viewerStep(-1); }
        else if (ev.key === 'ArrowRight') { ev.preventDefault(); this._viewerStep(1); }
        else if (ev.key === 'Escape') { ev.preventDefault(); this._closeViewer(); }
      } else if (ev.key === 'Escape') { ev.preventDefault(); this._closeGallery(); }
    });
    body.addEventListener('scroll', () => {
      const g = this._gallery;
      if (g && !g.done && !g.loading && !g.error && g.items.length && body.scrollHeight - body.scrollTop - body.clientHeight < 200) this._loadGallery();
    });
    // Swipe left/right in the viewer
    let startX = null;
    viewer.addEventListener('pointerdown', (ev) => { startX = ev.clientX; });
    viewer.addEventListener('pointerup', (ev) => {
      if (startX === null) return;
      const dx = ev.clientX - startX;
      startX = null;
      if (Math.abs(dx) > 50 && !ev.target.closest('video, button')) this._viewerStep(dx < 0 ? 1 : -1);
    });
  }

  // ---- search and jumping -------------------------------------------------

  _openSearch() {
    if (!this._open) return;
    const bar = this.shadowRoot.querySelector('.search-bar');
    bar.hidden = false;
    const input = bar.querySelector('input');
    input.focus();
    input.select();
  }

  _closeSearch() {
    this._search = null;
    const root = this.shadowRoot;
    const bar = root.querySelector('.search-bar');
    if (!bar) return;
    bar.hidden = true;
    root.querySelector('.results').hidden = true;
    root.querySelector('.msgs').hidden = false;
  }

  async _runSearch(query) {
    const chat = this._open;
    const q = String(query || '').trim();
    if (!chat) return;
    if (q.length < 2) { this._toast(caT('Bitte mindestens 2 Zeichen eingeben.')); return; }
    this._search = { query: q, results: null };
    this._renderResults();
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/search', module: chat.module, chat_id: String(chat.id), query: q, limit: 50 });
      if (this._open !== chat || !this._search || this._search.query !== q) return;
      this._search.results = res.messages || [];
    } catch (err) {
      if (!this._search) return;
      this._search.results = [];
      this._search.error = (err && err.message) || caT('Fehler');
    }
    this._renderResults();
  }

  _renderResults() {
    const root = this.shadowRoot;
    const box = root.querySelector('.results');
    const msgs = root.querySelector('.msgs');
    const search = this._search;
    box.hidden = !search;
    msgs.hidden = !!search;
    if (!search) return;
    if (!search.results) { box.innerHTML = `<div class="hint">${caT('Suche läuft …')}</div>`; return; }
    if (search.error) { box.innerHTML = `<div class="hint">${caT('Suche fehlgeschlagen: {0}', caEscape(search.error))}</div>`; return; }
    if (!search.results.length) { box.innerHTML = `<div class="hint">${caT('Nichts gefunden für „{0}“.', caEscape(search.query))}</div>`; return; }
    const isImported = !!(this._open && String(this._open.id || '').startsWith('import_'));
    const note = isImported ? `<div class="hint small">${caT('SQLite-Archiv: durchsucht den importierten Chatverlauf.')}</div>` : (this._open && this._open.module === 'whatsapp' ? `<div class="hint small">${caT('WhatsApp: durchsucht die letzten 1000 Nachrichten sowie gespeichertes SQLite-Archiv.')}</div>` : (this._open && this._open.module === 'signal' ? `<div class="hint small">${caT('Signal: durchsucht den hier gespeicherten Verlauf.')}</div>` : (this._open && this._open.module === 'matrix' ? `<div class="hint small">${caT('Matrix: Suche auf dem Server &amp; SQLite-Archiv; verschlüsselte Räume lassen sich nicht auf dem Server durchsuchen.')}</div>` : (this._open && this._open.module === 'discord' ? `<div class="hint small">${caT('Discord: durchsucht die letzten 1000 Nachrichten &amp; SQLite-Archiv.')}</div>` : ''))));
    box.innerHTML = `<div class="hits-count">${caT('{0} Treffer', search.results.length)}</div>` + search.results.map((m, i) => `
      <div class="hit" data-idx="${i}" role="button" tabindex="0">
        <div class="row"><span class="name">${caEscape(m.out ? 'Du' : (m.sender || this._open.name || ''))}</span><span class="time">${caEscape(caMsgTime(m.ts, true))}</span></div>
        <div class="hit-text">${caMsgHighlight(this._msgPreview(m), search.query)}</div>
      </div>`).join('') + note;
  }

  _setJumped(on) {
    this._jumped = !!on;
    const btn = this.shadowRoot.querySelector('.to-latest');
    if (!btn) return;
    btn.hidden = !this._jumped;
    if (!this._jumped) btn.classList.remove('new');
  }

  async _jumpTo(hit) {
    const chat = this._open;
    if (!chat || !hit) return;
    this._search = null;
    this._renderResults();
    if (this._msgById(hit.id)) { this._highlight(hit.id); return; }
    const box = this.shadowRoot.querySelector('.msgs');
    box.dataset.loading = '1';
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/messages',
        module: chat.module,
        chat_id: String(chat.id),
        limit: 40,
        before: hit.anchor ?? hit.cursor ?? hit.id,
      });
      if (this._open !== chat) return;
      this._messages = res.messages || [];
      this._noMore = this._messages.length < 40;
      this._setJumped(true);
      this._renderMessages(false);
      this._highlight(hit.id);
    } catch (err) {
      this._toast(caT('Die Nachricht konnte nicht geladen werden.'));
    } finally {
      delete box.dataset.loading;
    }
  }

  async _scrollToMessage(id) {
    for (let page = 0; page < 10 && !this._msgById(id) && !this._noMore; page += 1) {
      const before = this._messages.length;
      await this._loadOlder();
      if (this._messages.length === before) break;
    }
    if (this._msgById(id)) this._highlight(id);
    else this._toast(caT('Die zitierte Nachricht ist nicht mehr geladen.'));
  }

  _highlight(id) {
    const box = this.shadowRoot.querySelector('.msgs');
    const el = Array.from(box.querySelectorAll('.msg[data-id]')).find((x) => x.dataset.id === String(id));
    if (!el) return;
    el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    el.classList.remove('flash');
    void el.offsetWidth;
    el.classList.add('flash');
  }

  _hideToast() {
    // Only the progress notice ("Wird gesendet …") goes away early
    if (this._infoToast) this._infoToast.remove();
    this._infoToast = null;
  }

  _toast(text, info = false) {
    // Same notices as the rest of the card (stack, close button, screen reader)
    const toast = caToast(this.shadowRoot, text, info ? 'info' : 'error', 4000);
    if (info) {
      if (this._infoToast) this._infoToast.remove();
      this._infoToast = toast;
    }
  }

  _autoGrow(el) {
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }

  async _loadMedia(img) {
    const path = img.dataset.media;
    if (!path || !this._hass) return;
    // Pictures arrive after the first scroll; stay at the end if we were there
    img.addEventListener('load', () => { if (this._stick && !this._jumped) this._scrollEnd(); }, { once: true });
    if (this._mediaUrls.has(path)) {
      img.src = this._mediaUrls.get(path);
      return;
    }
    img.onerror = () => {
      this._mediaUrls.delete(path);
      if (img.classList.contains('preview-img')) { img.remove(); return; }
      const note = document.createElement('div');
      note.className = 'media';
      note.textContent = caT('📷 Foto nicht verfügbar');
      img.replaceWith(note);
    };
    try {
      const res = await this._hass.callWS({ type: 'auth/sign_path', path, expires: 86400 });
      this._mediaUrls.set(path, res.path);
      img.src = res.path;
    } catch (err) {
      img.onerror();
    }
  }

  _moduleBadge(module) {
    const info = CA_MESSENGER_MODULES[module] || { label: module, icon: '💬', color: 'var(--primary-color)' };
    return `<span class="badge" style="background:${info.color}" title="${caEscape(info.label)}">${info.icon}</span>`;
  }

  _statusHtml() {
    const lines = [];
    if (this._notice) lines.push(caEscape(this._notice));
    const modules = this._shownModules();
    if (!modules.length && !this._notice) {
      lines.push(caT('Kein Messenger aktiv. Einschalten unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren.'));
    }
    for (const m of modules) {
      const name = caEscape(m.name || m.key);
      if (m.status === 'starting') lines.push(caT('{0} verbindet …', name));
      else if (m.status === 'unauthorized' && m.error === 'not_registered') lines.push(caT('{0}: Die Nummer ist noch nicht registriert – bitte in den ChatAssistant-Optionen registrieren oder koppeln.', name));
      else if (m.status === 'unauthorized') lines.push(caT('{0}: bitte in den ChatAssistant-Optionen anmelden.', name));
      else if (m.status === 'pairing') {
        const qr = this._qr[m.key];
        lines.push(`<div class="pair"><strong>${caT('{0} koppeln', name)}</strong><br>${caEscape(CA_MESSENGER_PAIR_HINT[m.key] || caT('Am Handy: {0} → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen, dann diesen Code scannen.', m.name || m.key))}${qr ? `<img class="qr" alt="QR-Code" src="${caEscape(qr)}">` : `<br>${caT('QR-Code wird geladen …')}`}</div>`);
      }
      else if (m.status === 'error') lines.push(caT('{0}: Verbindung fehlgeschlagen ({1}).', name, caEscape(m.error || '')));
    }
    for (const [key, err] of Object.entries(this._errors || {})) {
      if (key === 'all') {
        lines.push(caT('Chats konnten nicht geladen werden ({0}).', caEscape(err)));
        continue;
      }
      if (this._only && key !== this._only) continue;
      const mod = this._modules.find((m) => m.key === key);
      const label = caEscape((mod && mod.name) || key);
      lines.push(caT('{0}: Chats konnten gerade nicht geladen werden ({1}).{2}', label, caEscape(err), modules.length > 1 ? caT(' Die anderen Messenger sind unten zu sehen.') : ''));
    }
    return lines.map((l) => `<div>${l}</div>`).join('');
  }

  _renderShell() {
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block;
          --ca-sub: color-mix(in srgb, var(--secondary-text-color) 80%, var(--primary-text-color));
          /* Accent and status colours as text or filled buttons, readable on light
             and dark themes (WCAG AA, D10) */
          --ca-primary-text: color-mix(in srgb, var(--primary-color, #3b82f6) 60%, var(--primary-text-color, #888));
          --ca-primary-fill: color-mix(in srgb, var(--primary-color, #3b82f6) 70%, #000);
        }
        .wrap { position: relative; display: flex; height: var(--ca-messenger-height, min(72vh, 640px)); min-height: 360px;
          border-radius: var(--ca-r-md); overflow: hidden; border: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); color: var(--primary-text-color); font-size: var(--ca-fs-md); }
        .list-pane { display: flex; flex-direction: column; width: 100%; min-width: 0; }
        .chat-pane { display: none; flex-direction: column; flex: 1; min-width: 0; background: var(--secondary-background-color, rgba(127,127,127,.06)); }
        .wrap[data-mode="chat"] .list-pane { display: none; }
        .wrap[data-mode="chat"] .chat-pane { display: flex; }
        :host([wide]) .list-pane { display: flex !important; width: 340px; flex: none; border-right: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        :host([wide]) .chat-pane { display: flex !important; }
        :host([wide]) .back { display: none; }
        .list-head { display: flex; gap: 8px; padding: 10px; }
        .search { flex: 1; min-width: 0; padding: 9px 12px; border-radius: var(--ca-r-lg); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
          background: var(--secondary-background-color, transparent); color: inherit; font: inherit; }
        .icon-btn { min-width: 40px; min-height: 40px; border: none; border-radius: 50%; background: transparent; color: inherit; font-size: var(--ca-fs-lg); cursor: pointer; }
        .icon-btn:hover { background: rgba(127,127,127,.15); }
        .status { padding: 0 12px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .status div { padding: 4px 0; }
        .pair { margin: 6px 0; padding: 12px; border-radius: var(--ca-r-md); background: rgba(127,127,127,.1); color: var(--primary-text-color); font-size: var(--ca-fs-sm); text-align: center; }
        .pair img.qr { display: block; margin: 10px auto 0; width: min(260px, 80%); background: #fff; padding: 8px; border-radius: var(--ca-r-sm); image-rendering: pixelated; }
        .chat-list { flex: 1; overflow-y: auto; }
        .chat { display: flex; gap: 10px; align-items: center; padding: 10px 12px; cursor: pointer; min-height: 56px; }
        .chat:hover { background: rgba(127,127,127,.08); }
        .chat.active { background: rgba(127,127,127,.16); }
        .avatar { position: relative; flex: none; width: 46px; height: 46px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
          color: #fff; font-weight: 600; font-size: var(--ca-fs-md); }
        .avatar .badge { position: absolute; right: -3px; bottom: -3px; width: 18px; height: 18px; border-radius: 50%; font-size: 10px;
          display: flex; align-items: center; justify-content: center; border: 2px solid var(--card-background-color, #1c1c1c); }
        .chat-main { flex: 1; min-width: 0; }
        /* Keyboard focus: the whole chat row lights up (D10) */
        [role="button"]:focus-visible { outline: 2px solid var(--ca-primary-text, var(--primary-color)); outline-offset: 2px; }
        .chat-main:focus-visible { outline: none; }
        .chat:has(> .chat-main:focus-visible) { outline: 2px solid var(--ca-primary-text, var(--primary-color)); outline-offset: -2px; }
        .row { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }
        .name { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .time { flex: none; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .time.unread { color: var(--ca-primary-text, var(--primary-color)); font-weight: 600; }
        .preview { font-size: var(--ca-fs-sm); color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .count { flex: none; min-width: 20px; height: 20px; padding: 0 6px; border-radius: var(--ca-r-md); background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff);
          font-size: var(--ca-fs-xs); font-weight: 600; display: flex; align-items: center; justify-content: center; }
        .count.muted { background: var(--disabled-text-color, #888); }
        .chat-head { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); min-height: 56px; }
        .chat-head .avatar { width: 38px; height: 38px; font-size: var(--ca-fs-sm); }
        .chat-head .sub { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .msgs { flex: 1; overflow-y: auto; padding: 12px 10px; display: flex; flex-direction: column; gap: 3px; }
        .day { align-self: center; margin: 10px 0 6px; padding: 3px 10px; border-radius: var(--ca-r-md); font-size: var(--ca-fs-xs);
          background: rgba(127,127,127,.18); color: var(--ca-sub, var(--secondary-text-color)); }
        .msg { max-width: min(78%, 520px); padding: 6px 10px 4px; border-radius: var(--ca-r-md); line-height: 1.35; word-wrap: break-word; overflow-wrap: anywhere;
          background: var(--card-background-color, #2a2a2a); align-self: flex-start; box-shadow: 0 1px 1px rgba(0,0,0,.12); }
        .msg.out { align-self: flex-end; background: color-mix(in srgb, var(--primary-color) 22%, var(--card-background-color, #2a2a2a)); }
        .msg .sender { font-size: var(--ca-fs-xs); font-weight: 600; margin-bottom: 2px; }
        .msg .meta { float: right; margin: 4px 0 0 10px; font-size: 0.7rem; color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; }
        .msg .meta .read { color: var(--ca-primary-text, var(--primary-color)); }
        .msg a { color: var(--ca-primary-text, var(--primary-color)); }
        .msg img.photo { display: block; max-width: 100%; max-height: 320px; border-radius: var(--ca-r-sm); margin: 2px 0 4px; min-height: 60px; min-width: 80px;
          background: rgba(127,127,127,.15); cursor: zoom-in; }
        .msg .media { font-size: var(--ca-fs-sm); color: var(--ca-sub, var(--secondary-text-color)); }
        .msg a.preview { display: flex; flex-direction: column; gap: 2px; margin: 6px 0 2px; padding: 6px 8px; border-left: 3px solid var(--primary-color);
          border-radius: var(--ca-r-sm); background: rgba(127,127,127,.12); color: inherit; text-decoration: none; overflow: hidden; }
        .msg a.preview:hover { background: rgba(127,127,127,.2); }
        .preview-img { display: block; width: 100%; max-height: 200px; object-fit: cover; border-radius: var(--ca-r-sm); margin-bottom: 4px; }
        .preview-site { font-size: var(--ca-fs-xs); font-weight: 600; color: var(--ca-primary-text, var(--primary-color)); }
        .preview-title { font-size: var(--ca-fs-sm); font-weight: 600; }
        .preview-desc { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
        .composer { display: flex; align-items: flex-end; gap: 8px; padding: 8px 10px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); }
        textarea:focus { outline: none; border-color: var(--primary-color); }
        @media (pointer: coarse) { textarea, .msg-search { font-size: 16px; } }
        textarea { flex: 1; resize: none; min-height: 44px; box-sizing: border-box; max-height: 140px; padding: 11px 14px; border-radius: var(--ca-r-lg); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
          background: var(--secondary-background-color, transparent); color: inherit; font: inherit; line-height: 1.3; }
        .send { width: 44px; height: 44px; border: none; border-radius: 50%; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff);
          font-size: var(--ca-fs-lg); cursor: pointer; flex: none; }
        .send:disabled { opacity: .5; }
        .empty { flex: 1; display: flex; align-items: center; justify-content: center; color: var(--ca-sub, var(--secondary-text-color)); padding: 20px; text-align: center; }
        .hint { padding: 24px 16px; text-align: center; color: var(--ca-sub, var(--secondary-text-color)); font-size: var(--ca-fs-sm); }
        div.ca-toasts { bottom: 88px; } /* above the message field */
        .msgs[data-loading]::before { content: '…'; align-self: center; color: var(--ca-sub, var(--secondary-text-color)); }
        .chat-pane { position: relative; }
        .chat-head .head-main { flex: 1; min-width: 0; }
        .search-bar { display: flex; gap: 6px; align-items: center; padding: 6px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); }
        .search-bar[hidden], .results[hidden], .msgs[hidden], .reply-bar[hidden], .attach-bar[hidden], .rec-bar[hidden], .to-latest[hidden] { display: none !important; }
        .msg-search { flex: 1; min-width: 0; padding: 8px 12px; border-radius: var(--ca-r-lg); border: 1px solid var(--divider-color, rgba(127,127,127,.3));
          background: var(--secondary-background-color, transparent); color: inherit; font: inherit; }
        .results { flex: 1; overflow-y: auto; }
        .hits-count { padding: 8px 12px 4px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .hit { padding: 8px 12px; cursor: pointer; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.12)); }
        .hit:hover { background: rgba(127,127,127,.08); }
        .hit-text { font-size: var(--ca-fs-sm); color: var(--ca-sub, var(--secondary-text-color)); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        mark { background: color-mix(in srgb, var(--primary-color) 35%, transparent); color: inherit; border-radius: var(--ca-r-sm); }
        .hint.small { padding: 10px 16px; font-size: var(--ca-fs-xs); }
        .msg { position: relative; }
        .msg.flash { animation: ca-flash 1.6s ease-out; }
        @keyframes ca-flash { 0%, 40% { box-shadow: 0 0 0 3px var(--primary-color); } 100% { box-shadow: 0 1px 1px rgba(0,0,0,.12); } }
        .reader-bar { position: absolute; z-index: 6; left: 50%; bottom: 76px; transform: translateX(-50%); display: flex; align-items: center; gap: 2px;
          max-width: calc(100% - 24px); padding: 2px 4px 2px 12px; border-radius: 999px; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff);
          box-shadow: 0 4px 14px rgba(0,0,0,.3); font-size: var(--ca-fs-sm); }
        .reader-bar[hidden] { display: none; }
        .list-pane { position: relative; }
        .read-pop { position: absolute; z-index: 7; top: 56px; right: 10px; min-width: 210px; padding: 6px; border-radius: var(--ca-r-md);
          background: var(--card-background-color, #222); box-shadow: 0 6px 20px rgba(0,0,0,.35); border: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .read-pop[hidden] { display: none; }
        .read-pop-title { padding: 4px 8px 6px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .read-opt { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 0 10px; border: none; border-radius: var(--ca-r-sm);
          background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
        .read-opt:hover, .read-opt.on { background: rgba(127,127,127,.15); }
        .read-opt.on { color: var(--ca-primary-text, var(--primary-color)); font-weight: 600; }
        .reader-bar > ha-icon { --mdc-icon-size: 18px; flex: none; }
        .reader-label { padding: 0 6px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
        .reader-bar .icon-btn { min-width: 40px; min-height: 40px; color: inherit; }
        .chat .read-chat { flex: none; align-self: center; min-width: 40px; min-height: 40px; color: var(--ca-sub, var(--secondary-text-color)); }
        .chat.reading { box-shadow: inset 3px 0 0 var(--primary-color); }
        .msg.reading { box-shadow: 0 0 0 2px var(--primary-color); }
        /* Reply and read side by side, centred next to the bubble (v2.61.5) */
        .msg .msg-acts { position: absolute; top: 50%; transform: translateY(-50%); display: flex; gap: 4px; }
        .msg:not(.out) .msg-acts { left: calc(100% + 6px); }
        .msg.out .msg-acts { right: calc(100% + 6px); flex-direction: row-reverse; }
        .msg .reply-btn { display: inline-flex; align-items: center; justify-content: center; flex: none; width: 30px; height: 30px; padding: 0;
          border: none; border-radius: 50%; cursor: pointer; --mdc-icon-size: 18px;
          background: var(--card-background-color, #2a2a2a); color: var(--ca-sub, var(--secondary-text-color)); box-shadow: 0 1px 3px rgba(0,0,0,.25); opacity: 0; transition: opacity .15s; }
        .msg .reply-btn:hover { color: var(--ca-primary-text, var(--primary-color)); }
        .msg.out .speak-btn { display: none; }
        .msg:hover .reply-btn, .msg:focus-within .reply-btn { opacity: 1; }
        @media (pointer: coarse) {
          /* Finger-sized buttons and long press without the iOS callout (v2.58.1) */
          .msg .reply-btn { width: 40px; height: 40px; opacity: .7; --mdc-icon-size: 20px; }
          .msg { max-width: min(70%, 520px); }
          .msg { -webkit-touch-callout: none; -webkit-user-select: none; user-select: none; }
        }
        .msg-menu { position: absolute; inset: 0; z-index: 8; background: rgba(0,0,0,.18); }
        .msg-menu[hidden] { display: none; }
        .msg-menu-box { position: absolute; display: flex; flex-direction: column; min-width: 190px; padding: 6px; border-radius: var(--ca-r-md);
          background: var(--card-background-color, #222); box-shadow: 0 6px 20px rgba(0,0,0,.35); border: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .msg-menu-box button { display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 0 12px; border: none; border-radius: var(--ca-r-sm);
          background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
        .msg-menu-box button:hover, .msg-menu-box button:focus-visible { background: rgba(127,127,127,.15); }
        .msg.pressing { transform: scale(.98); box-shadow: 0 0 0 2px var(--primary-color); transition: transform .12s; }
        .quote { margin: 2px 0 4px; padding: 4px 8px; border-left: 3px solid var(--primary-color); border-radius: var(--ca-r-sm); background: rgba(127,127,127,.14);
          font-size: var(--ca-fs-xs); cursor: pointer; display: flex; flex-direction: column; overflow: hidden; }
        .quote strong { color: var(--ca-primary-text, var(--primary-color)); font-size: var(--ca-fs-xs); }
        .quote span { color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .msg .play { display: flex; align-items: center; gap: 6px; margin: 2px 0 4px; padding: 8px 12px; min-height: 40px; border: none; border-radius: var(--ca-r-lg); cursor: pointer;
          background: rgba(127,127,127,.18); color: inherit; font: inherit; font-size: var(--ca-fs-sm); }
        .msg .transcript { margin: 2px 0 4px; padding: 6px 10px; border-left: 3px solid var(--primary-color); border-radius: 4px 10px 10px 4px;
          background: rgba(127,127,127,.10); font-size: var(--ca-fs-sm); line-height: 1.35; white-space: pre-wrap; word-break: break-word; }
        .msg .transcript.pending, .msg .transcript.empty { font-style: italic; color: var(--ca-sub, var(--secondary-text-color)); }
        .msg .transcript.error { color: var(--error-color, #db4437); display: flex; align-items: center; gap: 6px; }
        .msg .tr-btn { margin: 0 0 4px; padding: 4px 10px; min-height: 32px; border: 1px solid rgba(127,127,127,.35); border-radius: var(--ca-r-md); cursor: pointer;
          background: transparent; color: var(--ca-sub, var(--secondary-text-color)); font: inherit; font-size: var(--ca-fs-xs); }
        .msg .transcript.error .tr-btn { margin: 0; min-height: 28px; padding: 2px 8px; }
        .msg audio.audio { display: block; width: min(280px, 62vw); height: 40px; margin: 2px 0 4px; }
        .msg video.video { display: block; max-width: 100%; max-height: 360px; border-radius: var(--ca-r-sm); margin: 2px 0 4px; background: #000; }
        .msg a.file { display: flex; align-items: center; gap: 8px; margin: 2px 0 4px; padding: 8px 10px; border-radius: var(--ca-r-sm); background: rgba(127,127,127,.14);
          color: inherit; text-decoration: none; cursor: pointer; }
        .msg a.file small { color: var(--ca-sub, var(--secondary-text-color)); }
        .sched-bar { border-top: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .sched-head { display: flex; align-items: center; gap: 8px; width: 100%; padding: 8px 12px; min-height: 40px; border: none; background: none; color: var(--primary-text-color); font: inherit; font-size: .85rem; text-align: left; cursor: pointer; }
        .sched-head span { flex: 1; min-width: 0; }
        .sched-head ha-icon { --mdc-icon-size: 18px; color: var(--ca-sub, var(--secondary-text-color)); }
        .sched-fail { color: var(--error-color, #db4437); }
        .sched-list { display: flex; flex-direction: column; gap: 4px; padding: 0 10px 8px; max-height: 180px; overflow-y: auto; }
        .sched-item { display: flex; align-items: center; gap: 4px; padding: 6px 8px; border-radius: 10px; background: color-mix(in srgb, var(--primary-color) 8%, transparent); }
        .sched-item.failed { background: color-mix(in srgb, var(--error-color, #db4437) 10%, transparent); }
        .sched-main { flex: 1; min-width: 0; }
        .sched-when { font-size: .74rem; color: var(--ca-sub, var(--secondary-text-color)); }
        .sched-item.failed .sched-when { color: var(--error-color, #db4437); }
        .sched-text { font-size: .86rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .sched-pop { padding: 10px 12px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.25)); background: var(--card-background-color, #fff); }
        .sched-pop-title { font-size: .8rem; font-weight: 600; color: var(--ca-sub, var(--secondary-text-color)); margin-bottom: 8px; }
        .sched-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
        .sched-chip { border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: none; color: var(--primary-text-color); border-radius: 999px; padding: 6px 12px; min-height: 34px; font: inherit; font-size: .82rem; cursor: pointer; }
        .sched-chip:hover, .sched-chip:focus-visible { border-color: var(--primary-color); color: var(--ca-primary-text, var(--primary-color)); }
        .sched-row { display: flex; align-items: center; gap: 8px; }
        .sched-input { flex: 1; min-width: 0; min-height: 38px; padding: 4px 8px; border-radius: 10px; border: 1px solid var(--divider-color, rgba(127,127,127,.3)); background: none; color: var(--primary-text-color); font: inherit; color-scheme: light dark; }
        .sched-ok { border: none; border-radius: 999px; padding: 8px 16px; min-height: 38px; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); font: inherit; font-weight: 600; cursor: pointer; }
        .reply-bar, .attach-bar, .rec-bar { display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.25));
          background: var(--card-background-color, #1c1c1c); }
        .bar-text { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: var(--ca-fs-xs); border-left: 3px solid var(--primary-color); padding-left: 8px; }
        .bar-text strong { color: var(--ca-primary-text, var(--primary-color)); }
        .bar-text span { color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .attach-bar .thumb { width: 44px; height: 44px; object-fit: cover; border-radius: var(--ca-r-sm); }
        .attach-bar .file-icon { font-size: 1.4rem; }
        .rec-bar .rec-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--error-color, #db4437); animation: ca-blink 1s infinite; }
        @keyframes ca-blink { 50% { opacity: .2; } }
        .rec-bar .rec-time { flex: 1; font-variant-numeric: tabular-nums; }
        .rec-bar .rec-send { width: 44px; height: 44px; border: none; border-radius: 50%; background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); font-size: var(--ca-fs-lg); cursor: pointer; }
        .composer.recording { display: none !important; }
        .composer .attach { flex: none; }
        .to-latest { position: absolute; right: 14px; bottom: 76px; z-index: 2; padding: 8px 14px; border: none; border-radius: var(--ca-r-lg); cursor: pointer;
          background: var(--card-background-color, #2a2a2a); color: var(--primary-text-color); box-shadow: 0 2px 6px rgba(0,0,0,.3); font: inherit; font-size: var(--ca-fs-sm); }
        .to-latest.new::after { content: ' •'; color: var(--ca-primary-text, var(--primary-color)); font-weight: 700; }

        .gallery { position: absolute; inset: 0; z-index: 6; display: flex; flex-direction: column; background: var(--card-background-color, #1c1c1c); }
        .gallery[hidden], .g-viewer[hidden] { display: none !important; }
        .gallery:focus, .g-viewer:focus { outline: none; }
        .g-head { display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .g-title { flex: 1; min-width: 0; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-tabs { display: flex; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.25)); }
        .g-tab { flex: 1; min-height: 44px; border: none; border-bottom: 3px solid transparent; background: none; color: var(--ca-sub, var(--secondary-text-color)); font: inherit; font-weight: 600; cursor: pointer; }
        .g-tab[aria-selected="true"] { color: var(--ca-primary-text, var(--primary-color)); border-bottom-color: var(--primary-color); }
        .g-body { flex: 1; overflow-y: auto; padding-bottom: 12px; }
        .g-month { padding: 12px 12px 6px; font-size: var(--ca-fs-xs); font-weight: 600; color: var(--ca-sub, var(--secondary-text-color)); text-transform: uppercase; letter-spacing: .04em; }
        .g-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 3px; padding: 0 3px; }
        .g-tile { position: relative; aspect-ratio: 1; border: none; padding: 0; overflow: hidden; cursor: pointer; background: rgba(127,127,127,.15); color: var(--ca-sub, var(--secondary-text-color)); }
        .g-tile img { width: 100%; height: 100%; object-fit: cover; display: block; }
        .g-tile .g-badge { position: absolute; left: 4px; bottom: 4px; display: flex; align-items: center; gap: 2px; padding: 1px 6px; border-radius: var(--ca-r-sm);
          background: rgba(0,0,0,.55); color: #fff; font-size: var(--ca-fs-xs); }
        .g-tile.video { display: flex; align-items: center; justify-content: center; --mdc-icon-size: 36px; }
        .g-tile .media { font-size: var(--ca-fs-xs); padding: 4px; }
        .g-row { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.12)); }
        .g-row .g-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; color: inherit; text-decoration: none; cursor: pointer; }
        .g-row .g-name { font-size: var(--ca-fs-sm); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-row .g-meta, .g-row .g-snip { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-row .g-url { font-size: var(--ca-fs-xs); color: var(--ca-primary-text, var(--primary-color)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-ico { flex: none; width: 44px; height: 44px; border-radius: var(--ca-r-sm); display: flex; align-items: center; justify-content: center; background: rgba(127,127,127,.15); color: var(--ca-primary-text, var(--primary-color)); }
        .g-more { display: block; margin: 12px auto; padding: 8px 16px; min-height: 40px; border: 1px solid var(--divider-color, rgba(127,127,127,.35)); border-radius: var(--ca-r-lg);
          background: none; color: var(--primary-text-color); font: inherit; font-size: var(--ca-fs-sm); cursor: pointer; }
        .g-viewer { position: absolute; inset: 0; z-index: 7; display: flex; flex-direction: column; background: #000; color: #fff; touch-action: pan-y; }
        .g-viewer .icon-btn { color: #fff; }
        .g-vbar { display: flex; align-items: center; gap: 6px; padding: 6px 8px; background: rgba(0,0,0,.6); }
        .g-vinfo { flex: 1; min-width: 0; display: flex; flex-direction: column; font-size: var(--ca-fs-xs); }
        .g-vinfo strong { font-size: var(--ca-fs-sm); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .g-stage { flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; }
        .g-stage img, .g-stage video { max-width: 100%; max-height: 100%; object-fit: contain; }
        .g-stage .g-cap { position: absolute; left: 0; right: 0; bottom: 0; padding: 10px 14px; background: linear-gradient(transparent, rgba(0,0,0,.75)); font-size: var(--ca-fs-sm); }
        .g-nav { position: absolute; top: 50%; transform: translateY(-50%); width: 44px; height: 44px; border: none; border-radius: 50%; cursor: pointer;
          background: rgba(0,0,0,.45); color: #fff; --mdc-icon-size: 28px; }
        .g-nav.prev { left: 8px; } .g-nav.next { right: 8px; }
        .g-nav[disabled] { display: none; }
        .composer[hidden] { display: none !important; }
        .archive-panel { position: absolute; inset: 0; z-index: 6; display: flex; flex-direction: column; background: var(--card-background-color, #1c1c1c); }
        .archive-panel[hidden] { display: none !important; }
        .arch-body { flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 12px; }
        .arch-stats { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); padding: 8px 10px; border-radius: var(--ca-r-sm); background: rgba(127,127,127,.12); }
        .arch-card { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border-radius: var(--ca-r-md); border: 1px solid var(--divider-color, rgba(127,127,127,.22)); }
        .arch-sec-title { font-size: var(--ca-fs-sm); font-weight: 600; }
        .arch-hint { font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); line-height: 1.4; }
        .arch-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
        .arch-col { flex-direction: column; align-items: stretch; }
        .arch-q, .arch-import-name { flex: 1; min-width: 160px; min-height: 38px; padding: 6px 10px; border-radius: var(--ca-r-sm); border: 1px solid var(--divider-color, rgba(127,127,127,.35)); background: var(--card-background-color, #1c1c1c); color: var(--primary-text-color); font: inherit; font-size: var(--ca-fs-sm); }
        .arch-file { flex: 1; min-width: 0; font-size: var(--ca-fs-xs); color: var(--primary-text-color); }
        .arch-btn-pri { min-height: 38px; padding: 6px 14px; border: none; border-radius: var(--ca-r-sm); background: var(--ca-primary-fill, var(--primary-color)); color: var(--text-primary-color, #fff); font: inherit; font-size: var(--ca-fs-sm); font-weight: 600; cursor: pointer; }
        .arch-btn-pri:disabled { opacity: .6; cursor: default; }
        .arch-results, .arch-chats { display: flex; flex-direction: column; gap: 4px; }
        .arch-hit, .arch-chat { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px; border-radius: var(--ca-r-sm); cursor: pointer; border: 1px solid transparent; }
        .arch-hit:hover, .arch-chat:hover { background: rgba(127,127,127,.14); border-color: var(--divider-color, rgba(127,127,127,.25)); }
        .arch-meta { display: flex; justify-content: space-between; gap: 8px; font-size: var(--ca-fs-xs); color: var(--ca-sub, var(--secondary-text-color)); }
        .arch-meta strong { color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .arch-snip { font-size: var(--ca-fs-sm); color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      </style>
      <div class="wrap" data-mode="list">
        <div class="reader-bar" hidden role="status" aria-live="polite">
          <ha-icon icon="mdi:account-voice"></ha-icon>
          <span class="reader-label"></span>
          <button type="button" class="icon-btn" data-read="pause" aria-label="${caT('Pause')}"><ha-icon icon="mdi:pause"></ha-icon></button>
          <button type="button" class="icon-btn" data-read="next" title="${caT('Nächster Chat')}" aria-label="${caT('Nächster Chat')}"><ha-icon icon="mdi:skip-next"></ha-icon></button>
          <button type="button" class="icon-btn" data-read="stop" aria-label="${caT('Vorlesen beenden')}"><ha-icon icon="mdi:stop"></ha-icon></button>
        </div>
        <section class="list-pane">
          <div class="list-head">
            <input class="search" type="search" placeholder="${caT('Chats durchsuchen')}" aria-label="${caT('Chats durchsuchen')}">
            <button class="icon-btn new-chat" title="${caT('Neuer Chat')}" aria-label="${caT('Neuer Chat')}" hidden><ha-icon icon="mdi:message-plus-outline"></ha-icon></button>
            <button class="icon-btn read-unread" title="${caT('Ungelesene vorlesen')}" aria-label="${caT('Ungelesene vorlesen')}" hidden><ha-icon icon="mdi:account-voice"></ha-icon></button>
            <button class="icon-btn archive-btn" title="${caT('Nachrichtenarchiv &amp; WhatsApp-Import')}" aria-label="${caT('Nachrichtenarchiv')}"><ha-icon icon="mdi:database-search-outline"></ha-icon></button>
            <button class="icon-btn refresh" title="${caT('Neu laden')}" aria-label="${caT('Neu laden')}"><ha-icon icon="mdi:refresh"></ha-icon></button>
          </div>
          <div class="read-pop" hidden role="menu" aria-label="${caT('Vorlesen auf')}"></div>
          <div class="status"></div>
          <div class="chat-list"></div>
        </section>
        <section class="chat-pane">
          <div class="chat-head"></div>
          <div class="search-bar" hidden>
            <input class="msg-search" type="search" placeholder="${caT('Im Chat suchen – Enter')}" aria-label="${caT('Im Chat suchen')}" enterkeyhint="search">
            <button type="button" class="icon-btn search-close" aria-label="${caT('Suche schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
          </div>
          <div class="msgs"></div>
          <div class="msg-menu" hidden></div>
          <div class="results" hidden></div>
          <button type="button" class="to-latest" hidden><ha-icon icon="mdi:arrow-down"></ha-icon> ${caT('Neueste')}</button>
          <div class="reply-bar" hidden></div>
          <div class="attach-bar" hidden></div>
          <div class="sched-bar" hidden></div>
          <div class="sched-pop" hidden role="dialog" aria-label="${caT('Später senden')}"></div>
          <div class="rec-bar" hidden>
            <button type="button" class="icon-btn" data-act="rec-cancel" aria-label="${caT('Aufnahme verwerfen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
            <span class="rec-dot"></span>
            <span class="rec-time">0:00</span>
            <button type="button" class="rec-send" data-act="rec-send" aria-label="${caT('Sprachnachricht senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
          </div>
          <form class="composer">
            <button type="button" class="icon-btn attach" title="${caT('Foto, Video oder Datei senden')}" aria-label="${caT('Anhang senden')}"><ha-icon icon="mdi:paperclip"></ha-icon></button>
            <input type="file" class="file-input" hidden>
            <textarea rows="1" placeholder="${caT('Nachricht')}" aria-label="${caT('Nachricht')}"></textarea>
            <button type="button" class="icon-btn schedule" title="${caT('Später senden')}" aria-label="${caT('Später senden')}" hidden><ha-icon icon="mdi:clock-outline"></ha-icon></button>
            <button class="send" type="button" aria-label="${caT('Senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
          </form>
          <div class="gallery" hidden role="dialog" tabindex="-1" aria-label="${caT('Medien, Links und Dokumente')}">
            <div class="g-head">
              <button type="button" class="icon-btn" data-g="close" aria-label="${caT('Zurück zum Chat')}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
              <div class="g-title"></div>
            </div>
            <div class="g-tabs" role="tablist">${CA_GALLERY_TABS.map((t) => `<button type="button" role="tab" class="g-tab" data-kind="${t.kind}">${t.label}</button>`).join('')}</div>
            <div class="g-body"></div>
            <div class="g-viewer" hidden tabindex="-1">
              <div class="g-vbar">
                <button type="button" class="icon-btn" data-g="vclose" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
                <div class="g-vinfo"></div>
                <button type="button" class="icon-btn" data-g="vjump" title="${caT('Im Chat zeigen')}" aria-label="${caT('Im Chat zeigen')}"><ha-icon icon="mdi:message-arrow-left-outline"></ha-icon></button>
                <button type="button" class="icon-btn" data-g="vsave" title="${caT('Herunterladen')}" aria-label="${caT('Herunterladen')}"><ha-icon icon="mdi:download"></ha-icon></button>
              </div>
              <div class="g-stage"></div>
              <button type="button" class="g-nav prev" data-g="prev" aria-label="${caT('Vorheriges')}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
              <button type="button" class="g-nav next" data-g="next" aria-label="${caT('Nächstes')}"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
            </div>
          </div>
        </section>
        <div class="archive-panel" hidden role="dialog" aria-label="${caT('Nachrichtenarchiv')}">
          <div class="g-head">
            <button type="button" class="icon-btn" data-arch="close" aria-label="${caT('Zurück')}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
            <div class="g-title">${caT('Nachrichtenarchiv (SQLite)')}</div>
            <button type="button" class="icon-btn" data-arch="refresh" title="${caT('Aktualisieren')}" aria-label="${caT('Aktualisieren')}"><ha-icon icon="mdi:refresh"></ha-icon></button>
          </div>
          <div class="arch-body">
            <div class="arch-stats">${caT('Lade Archiv-Status …')}</div>
            <div class="arch-card">
              <div class="arch-sec-title">${caT('Archiv durchsuchen')}</div>
              <div class="arch-row">
                <input type="search" class="arch-q" placeholder="${caT('Im gesamten Archiv suchen (mind. 2 Zeichen)')}" aria-label="${caT('Im Archiv suchen')}">
                <button type="button" class="arch-btn-pri" data-arch="search">${caT('Suchen')}</button>
              </div>
              <div class="arch-results"></div>
            </div>
            <div class="arch-card">
              <div class="arch-sec-title">${caT('WhatsApp-Export importieren (.txt / .zip)')}</div>
              <div class="arch-hint">${caT('Importiert einen aus WhatsApp exportierten Chat („Chat exportieren → Ohne Medien“) dauerhaft in das lokale SQLite-Archiv.')}</div>
              <div class="arch-row arch-col">
                <input type="text" class="arch-import-name" placeholder="${caT('Chat-Name (optional, sonst Dateiname)')}" aria-label="${caT('Chat-Name für Import')}">
                <div class="arch-row">
                  <input type="file" class="arch-file" accept=".txt,.zip,text/plain,application/zip" aria-label="${caT('WhatsApp-Exportdatei wählen')}">
                  <button type="button" class="arch-btn-pri" data-arch="import">${caT('Importieren')}</button>
                </div>
              </div>
            </div>
            <div class="arch-card">
              <div class="arch-sec-title">Archivierte &amp; importierte Chats</div>
              <div class="arch-chats"><div class="hint">${caT('Lade …')}</div></div>
            </div>
          </div>
        </div>
      </div>
    `;
    const root = this.shadowRoot;
    root.querySelector('.search').addEventListener('input', (ev) => {
      this._filter = ev.target.value.toLowerCase();
      this._renderList();
    });
    root.querySelector('.archive-btn').addEventListener('click', () => this._openArchive());
    root.querySelector('.archive-panel').addEventListener('click', (ev) => {
      const act = ev.target.closest('[data-arch]');
      if (act) {
        if (act.dataset.arch === 'close') this._closeArchive();
        else if (act.dataset.arch === 'refresh') this._refreshArchive();
        else if (act.dataset.arch === 'search') this._runArchiveSearch();
        else if (act.dataset.arch === 'import') this._importWhatsappArchive();
        return;
      }
      const chatRow = ev.target.closest('.arch-chat, .arch-hit');
      if (chatRow) this._openArchivedChat(chatRow.dataset.module, chatRow.dataset.id, chatRow.dataset.name);
    });
    root.querySelector('.arch-q').addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); this._runArchiveSearch(); }
    });
    root.querySelector('.refresh').addEventListener('click', () => this._reload());
    root.querySelector('.new-chat').addEventListener('click', () => this._newChat());
    root.querySelector('.read-unread').addEventListener('click', () => {
      if (this._readTargets().length) this._toggleReadPop();
      else this._readUnread(this._unreadToRead());
    });
    root.querySelector('.read-pop').addEventListener('click', (ev) => {
      const opt = ev.target.closest('.read-opt');
      if (!opt) return;
      this._setReadTarget(opt.dataset.target);
      this._toggleReadPop(false);
      this._readUnread(this._unreadToRead());
    });
    root.querySelector('.reader-bar').addEventListener('click', (ev) => {
      const btn = ev.target.closest('[data-read]');
      if (!btn) return;
      if (btn.dataset.read === 'pause') this._reader.togglePause();
      else if (btn.dataset.read === 'next') this._reader.skipGroup();
      else this._reader.stop();
    });
    root.querySelector('.chat-list').addEventListener('click', (ev) => {
      const readBtn = ev.target.closest('.read-chat');
      if (readBtn) {
        ev.stopPropagation();
        const r = readBtn.closest('.chat');
        const chat = this._findChat(r.dataset.module, r.dataset.id);
        if (chat) this._readUnread([chat]);
        return;
      }
      const row = ev.target.closest('.chat');
      if (row) this._openChat(row.dataset.module, row.dataset.id);
    });
    root.querySelector('.chat-head').addEventListener('click', (ev) => {
      if (ev.target.closest('.back')) this._closeChat();
      else if (ev.target.closest('.mute-toggle')) this._toggleMuteChat();
      else if (ev.target.closest('.search-toggle')) this._openSearch();
      else if (ev.target.closest('.gallery-toggle')) this._openGallery('media');
    });
    const searchInput = root.querySelector('.msg-search');
    searchInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); this._runSearch(searchInput.value); }
      else if (ev.key === 'Escape') this._closeSearch();
    });
    root.querySelector('.search-close').addEventListener('click', () => this._closeSearch());
    root.querySelector('.results').addEventListener('click', (ev) => {
      const hit = ev.target.closest('.hit');
      if (hit && this._search && this._search.results) this._jumpTo(this._search.results[Number(hit.dataset.idx)]);
    });
    root.querySelector('.to-latest').addEventListener('click', () => this._loadMessages(true));
    this._wireGallery();
    root.querySelector('.chat-pane').addEventListener('click', (ev) => {
      const act = ev.target.closest('[data-act]');
      if (!act) return;
      const name = act.dataset.act;
      if (name === 'cancel-reply') this._setReply(null);
      else if (name === 'cancel-attach') this._setAttach(null);
      else if (name === 'rec-cancel') this._stopRec(true);
      else if (name === 'rec-send') this._stopRec(false);
      else if (name.startsWith('sched-')) this._schedAction(name, act);
    });
    const form = root.querySelector('.composer');
    const input = root.querySelector('textarea');
    const fileInput = root.querySelector('.file-input');
    form.addEventListener('submit', (ev) => { ev.preventDefault(); this._send(); });
    root.querySelector('.send').addEventListener('click', () => {
      if (root.querySelector('.send').dataset.mode === 'mic') this._startRec();
      else this._send();
    });
    root.querySelector('.attach').addEventListener('click', () => fileInput.click());
    root.querySelector('.schedule').addEventListener('click', () => (this._schedPop ? this._closeSchedPop() : this._openSchedPop()));
    fileInput.addEventListener('change', () => {
      const file = fileInput.files && fileInput.files[0];
      fileInput.value = '';
      if (file) this._setAttach(file);
    });
    input.addEventListener('paste', (ev) => {
      const file = Array.from((ev.clipboardData && ev.clipboardData.files) || []).find((f) => f.type.startsWith('image/'));
      if (file) { ev.preventDefault(); this._setAttach(file); }
    });
    input.addEventListener('input', () => { this._autoGrow(input); this._renderComposer(); });
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && window.matchMedia('(pointer: fine)').matches) {
        ev.preventDefault();
        this._send();
      }
    });
    const msgs = root.querySelector('.msgs');
    msgs.addEventListener('scroll', () => {
      if (this._restoring || !msgs.isConnected) return;
      this._stick = msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 80;
      this._savedTop = msgs.scrollTop;
      if (msgs.scrollTop < 60 && msgs.scrollHeight > msgs.clientHeight + 60) this._loadOlder();
    });
    msgs.addEventListener('click', (ev) => {
      const img = ev.target.closest('img.photo');
      if (img && img.src) { window.open(img.src, '_blank', 'noopener'); return; }
      const speakBtn = ev.target.closest('.speak-btn');
      if (speakBtn) { this._readMessage(this._msgById(speakBtn.closest('.msg').dataset.id)); return; }
      const replyBtn = ev.target.closest('.reply-btn');
      if (replyBtn) { this._setReply(this._msgById(replyBtn.closest('.msg').dataset.id)); return; }
      const quote = ev.target.closest('.quote');
      if (quote) { this._scrollToMessage(quote.dataset.reply); return; }
      const play = ev.target.closest('button.play');
      if (play) { this._play(play); return; }
      const trBtn = ev.target.closest('.tr-btn');
      if (trBtn) { this._transcribe(this._msgById(trBtn.closest('.msg').dataset.id)); return; }
      const file = ev.target.closest('a.file');
      if (file) { ev.preventDefault(); this._download(file); }
    });
    // Long press on a message opens a small menu: read aloud, copy (v2.58.2).
    // Opens on release; the menu taps are real gestures, so iOS plays audio.
    const press = { timer: 0, el: null, x: 0, y: 0, armed: false, swallow: false };
    const pressEnd = () => {
      clearTimeout(press.timer);
      if (press.el) press.el.classList.remove('pressing');
      press.el = null;
      press.armed = false;
    };
    msgs.addEventListener('pointerdown', (ev) => {
      pressEnd();
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      const el = ev.target.closest('.msg[data-id]');
      if (!el || ev.target.closest('a, button, audio, video, img.photo')) return;
      press.el = el; press.x = ev.clientX; press.y = ev.clientY;
      press.timer = setTimeout(() => {
        press.armed = true;
        el.classList.add('pressing');
        if (navigator.vibrate) navigator.vibrate(15);
      }, CA_READ_PRESS_MS);
    });
    msgs.addEventListener('pointermove', (ev) => {
      if (press.el && Math.hypot(ev.clientX - press.x, ev.clientY - press.y) > 10) pressEnd();
    });
    msgs.addEventListener('pointerup', () => {
      if (press.armed && press.el) {
        press.swallow = true;
        setTimeout(() => { press.swallow = false; }, 400);
        this._openMsgMenu(press.el);
      }
      pressEnd();
    });
    msgs.addEventListener('pointercancel', pressEnd);
    msgs.addEventListener('scroll', () => { pressEnd(); this._closeMsgMenu(); }, { passive: true });
    root.querySelector('.msg-menu').addEventListener('click', (ev) => {
      const btn = ev.target.closest('button[data-act]');
      if (btn) this._msgMenuAction(btn.dataset.act);
      else if (ev.target.classList.contains('msg-menu')) this._closeMsgMenu();
    });
    msgs.addEventListener('contextmenu', (ev) => {
      if (press.el || press.swallow) ev.preventDefault();
    });
    msgs.addEventListener('click', (ev) => {
      if (press.swallow) { ev.stopPropagation(); ev.preventDefault(); press.swallow = false; }
    }, true);
    msgs.addEventListener('dblclick', (ev) => {
      const el = ev.target.closest('.msg[data-id]');
      if (el && !ev.target.closest('a, button, audio, video') && this._open && this._open.kind !== 'channel') {
        this._setReply(this._msgById(el.dataset.id));
      }
    });
    this._resizeObserver = new ResizeObserver((entries) => {
      const width = entries[0].contentRect.width;
      this.toggleAttribute('wide', width >= 720);
    });
    this._resizeObserver.observe(this);
    this._renderHeader();
    this._renderMessages(true);
    this._renderComposer();
  }

  _syncQr() {
    const pairing = this._modules.filter((m) => m.status === 'pairing');
    for (const key of Object.keys(this._qr)) {
      if (!pairing.some((m) => m.key === key)) delete this._qr[key];
    }
    if (!pairing.length || !this._started) {
      clearInterval(this._qrTimer);
      this._qrTimer = null;
      return;
    }
    if (!this._qrTimer) {
      // WhatsApp renews the code about every 20 seconds
      this._qrTimer = setInterval(() => this._fetchQr(), 15000);
      this._fetchQr();
    }
  }

  async _fetchQr() {
    for (const m of this._modules.filter((x) => x.status === 'pairing')) {
      try {
        const res = await this._hass.callWS({ type: 'chatassistant/messenger/qr', module: m.key });
        if (res && res.qr && caSafeImageSrc(res.qr)) this._qr[m.key] = res.qr;
      } catch (err) {
        /* next try in 15 s */
      }
    }
    this.shadowRoot.querySelector('.status').innerHTML = this._statusHtml();
  }

  async _newChat() {
    const modules = this._shownModules().filter((m) => m.new_chat && m.status === 'connected');
    if (!modules.length) return;
    let module = modules[0];
    if (modules.length > 1) {
      const pick = await caDialog(this.shadowRoot, {
        title: caT('Neuer Chat'),
        message: caT('Über welchen Messenger?'),
        confirmText: caT('Weiter'),
        options: modules.map((m) => ({ value: m.key, label: m.name || m.key })),
      });
      if (!pick) return;
      module = modules.find((m) => m.key === pick);
      if (!module) return;
    }
    const isMatrix = module.key === 'matrix';
    const isDiscord = module.key === 'discord';
    const address = await caDialog(this.shadowRoot, {
      title: caT('Neuer {0}-Chat', module.name || module.key),
      message: isMatrix ? 'Matrix-ID, z. B. @name:matrix.org' : (isDiscord ? caT('Benutzer-ID (Discord: Entwicklermodus an, Rechtsklick auf die Person → „ID kopieren“). Die Person muss einen Server mit dem Bot teilen.') : caT('Telefonnummer mit Ländervorwahl')),
      confirmText: caT('Chat starten'),
      input: { type: isMatrix ? 'text' : (isDiscord ? 'text' : 'tel'), value: isMatrix ? '@' : (isDiscord ? '' : '+49') },
    });
    if (!address || address.trim().length < 4) return;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/new_chat', module: module.key, address: address.trim() });
      const chat = res && res.chat;
      if (!chat) return;
      if (!this._findChat(chat.module, chat.id)) this._chats.unshift(chat);
      await this._openChat(chat.module, chat.id);
    } catch (err) {
      this._toast(caT('Chat konnte nicht gestartet werden: {0}', (err && err.message) || ''));
    }
  }

  _renderList() {
    const root = this.shadowRoot;
    root.querySelector('.new-chat').hidden = !this._shownModules().some((m) => m.new_chat && m.status === 'connected');
    this._syncQr();
    root.querySelector('.status').innerHTML = this._statusHtml();
    const list = root.querySelector('.chat-list');
    root.querySelector('.read-unread').hidden = !this._unreadToRead().length;
    const mine = this._only ? this._chats.filter((c) => c.module === this._only) : this._chats;
    const chats = this._filter
      ? mine.filter((c) => (c.name || '').toLowerCase().includes(this._filter))
      : mine;
    if (!chats.length) {
      list.innerHTML = this._shownModules().some((m) => m.status === 'connected')
        ? `<div class="hint">${this._filter ? caT('Kein Chat gefunden.') : caT('Noch keine Chats.')}</div>`
        : '';
      return;
    }
    // Rows that did not change are kept: a new message used to rebuild all
    // rows, about 180 ms per message for 80 chats on a phone (D9)
    const old = new Map();
    for (const el of list.children) if (el._caHtml) old.set(el._caHtml, el);
    const tpl = document.createElement('template');
    const rows = chats.map((c) => {
      const active = this._open && this._chatKey(c.module, c.id) === this._chatKey(this._open.module, this._open.id);
      const reading = this._readingChat === this._chatKey(c.module, c.id);
      const unread = c.unread || 0;
      const prefix = c.last_out ? caT('Du: ') : '';
      return `
        <div class="chat ${active ? 'active' : ''} ${reading ? 'reading' : ''}" data-module="${caEscape(c.module)}" data-id="${caEscape(c.id)}">
          <div class="avatar" aria-hidden="true" style="background:${caMsgAvatarColor(c.name)}">${caEscape(caMsgInitials(c.name))}${this._moduleBadge(c.module)}</div>
          <div class="chat-main" role="button" tabindex="0">
            <div class="row">
              <span class="name">${c.pinned ? '<ha-icon class="ca-i" icon="mdi:pin"></ha-icon> ' : ''}${caEscape(c.name || caT('Unbekannt'))}${c.muted ? ' <ha-icon class="ca-i" icon="mdi:bell-off-outline"></ha-icon>' : ''}</span>
              <span class="time ${unread && !c.muted ? 'unread' : ''}">${caEscape(caMsgTime(c.last_ts, true))}</span>
            </div>
            <div class="row">
              <span class="preview">${caEscape(prefix + (c.last_text || ''))}</span>
              ${unread ? `<span class="count ${c.muted ? 'muted' : ''}">${unread > 999 ? '999+' : unread}</span>` : ''}
            </div>
          </div>
          ${unread && !String(c.id || '').startsWith('import_') ? `<button type="button" class="icon-btn read-chat" title="${caT('Vorlesen')}" aria-label="${caEscape(caT('{0} vorlesen', c.name || caT('Chat')))}"><ha-icon icon="mdi:volume-high"></ha-icon></button>` : ''}
        </div>`;
    });
    const nodes = rows.map((html) => {
      const key = html.trim();
      const kept = old.get(key);
      if (kept) { old.delete(key); return kept; }
      tpl.innerHTML = key;
      const el = tpl.content.firstElementChild;
      el._caHtml = key;
      return el;
    });
    // Move only what changed place; usually one chat jumps to the top
    let cur = list.firstElementChild;
    for (const el of nodes) {
      if (el === cur) cur = cur.nextElementSibling;
      else list.insertBefore(el, cur);
    }
    while (cur) {
      const next = cur.nextElementSibling;
      cur.remove();
      cur = next;
    }
  }

  _renderHeader() {
    const head = this.shadowRoot.querySelector('.chat-head');
    const chat = this._open;
    if (!chat) {
      head.innerHTML = '';
      return;
    }
    const info = CA_MESSENGER_MODULES[chat.module] || { label: chat.module };
    const isImported = String(chat.id || '').startsWith('import_');
    const kind = isImported ? caT('Archiv (nur Lesen)') : ({ group: caT('Gruppe'), channel: caT('Kanal'), bot: 'Bot', user: '' }[chat.kind] || '');
    head.innerHTML = `
      <button class="icon-btn back" aria-label="${caT('Zurück')}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
      <div class="avatar" style="background:${caMsgAvatarColor(chat.name)}">${caEscape(caMsgInitials(chat.name))}</div>
      <div class="head-main">
        <div class="name">${caEscape(chat.name || caT('Unbekannt'))}</div>
        <div class="sub">${caEscape([info.label, kind].filter(Boolean).join(' · '))}</div>
      </div>
      ${isImported ? '' : `<button class="icon-btn mute-toggle" title="${chat.muted ? caT('Stummschaltung aufheben') : caT('Chat stummschalten')}" aria-label="${caT('Chat stummschalten')}"><ha-icon icon="mdi:${chat.muted ? 'bell-off-outline' : 'bell-outline'}"></ha-icon></button>
      <button class="icon-btn gallery-toggle" title="${caT('Medien, Links und Dokumente')}" aria-label="${caT('Medien, Links und Dokumente')}"><ha-icon icon="mdi:image-multiple-outline"></ha-icon></button>`}
      <button class="icon-btn search-toggle" title="${caT('Im Chat suchen')}" aria-label="${caT('Im Chat suchen')}"><ha-icon icon="mdi:magnify"></ha-icon></button>`;
  }

  _openArchive() {
    const panel = this.shadowRoot.querySelector('.archive-panel');
    if (!panel) return;
    panel.hidden = false;
    this._refreshArchive();
  }

  _closeArchive() {
    const panel = this.shadowRoot.querySelector('.archive-panel');
    if (panel) panel.hidden = true;
  }

  async _refreshArchive() {
    if (!this._hass) return;
    const statsEl = this.shadowRoot.querySelector('.arch-stats');
    const chatsEl = this.shadowRoot.querySelector('.arch-chats');
    try {
      const [stats, chatRes] = await Promise.all([
        this._hass.callWS({ type: 'chatassistant/messenger/archive/stats' }),
        this._hass.callWS({ type: 'chatassistant/messenger/archive/chats', limit: 100 }),
      ]);
      const mb = ((stats.db_bytes || 0) / (1024 * 1024)).toFixed(2);
      const stateLabel = stats.enabled
        ? caT('Live-Archivierung aktiv ({0})', stats.retention_days > 0 ? caT('{0} Tage Aufbewahrung', stats.retention_days) : caT('unbegrenzt'))
        : caT('Live-Archivierung aus (in Integration → Datenschutz aktivierbar)');
      statsEl.innerHTML = `<strong>${Number(stats.total_messages || 0)}</strong> ${caT('Nachrichten in')} <strong>${Number(stats.total_chats || 0)}</strong> Chats · ${mb} MB · ${caEscape(stateLabel)}`;
      const rows = (chatRes && chatRes.chats) || [];
      chatsEl.innerHTML = rows.length ? rows.map((c) => {
        const modLabel = (CA_MESSENGER_MODULES[c.module] || {}).label || c.module;
        const label = c.name || c.id;
        return `<div class="arch-chat" data-module="${caEscape(c.module)}" data-id="${caEscape(c.id)}" data-name="${caEscape(label)}" role="button" tabindex="0">
          <div class="arch-meta"><strong>${caEscape(label)}</strong><span>${caEscape(modLabel)} · ${caT('{0} Nachr.', Number(c.count || 0))}</span></div>
          <div class="arch-snip">${caEscape(caMsgTime(c.last_ts, true))}</div>
        </div>`;
      }).join('') : `<div class="hint">${caT('Noch keine archivierten oder importierten Nachrichten.')}</div>`;
    } catch (err) {
      statsEl.textContent = caT('Archiv-Status nicht verfügbar: {0}', (err && err.message) || caT('Adminrechte erforderlich'));
      chatsEl.innerHTML = '';
    }
  }

  async _runArchiveSearch() {
    if (!this._hass) return;
    const q = (this.shadowRoot.querySelector('.arch-q').value || '').trim();
    const resEl = this.shadowRoot.querySelector('.arch-results');
    if (q.length < 2) { this._toast(caT('Bitte mindestens 2 Zeichen eingeben.')); return; }
    resEl.innerHTML = `<div class="hint">${caT('Suche …')}</div>`;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/archive/search', query: q, limit: 50 });
      const msgs = (res && res.messages) || [];
      resEl.innerHTML = msgs.length ? msgs.map((m) => {
        const title = m.chat_name || m.chat_id;
        return `<div class="arch-hit" data-module="${caEscape(m.module)}" data-id="${caEscape(m.chat_id)}" data-name="${caEscape(title)}" role="button" tabindex="0">
          <div class="arch-meta"><strong>${caEscape(title)}${m.sender ? ` · ${caEscape(m.sender)}` : ''}</strong><span>${caEscape(caMsgTime(m.ts, true))}</span></div>
          <div class="arch-snip">${caMsgHighlight(this._msgPreview(m), q)}</div>
        </div>`;
      }).join('') : `<div class="hint">${caT('Keine Treffer im Archiv für „{0}“.', caEscape(q))}</div>`;
    } catch (err) {
      resEl.innerHTML = `<div class="hint">${caT('Archiv-Suche fehlgeschlagen: {0}', caEscape((err && err.message) || ''))}</div>`;
    }
  }

  async _importWhatsappArchive() {
    if (!this._hass) return;
    const fileInput = this.shadowRoot.querySelector('.arch-file');
    const nameInput = this.shadowRoot.querySelector('.arch-import-name');
    const btn = this.shadowRoot.querySelector('[data-arch="import"]');
    const file = fileInput && fileInput.files && fileInput.files[0];
    if (!file) { this._toast(caT('Bitte zuerst eine .txt- oder .zip-Exportdatei auswählen.')); return; }
    btn.disabled = true;
    try {
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(new Error(caT('Datei konnte nicht gelesen werden')));
        reader.readAsDataURL(file);
      });
      const b64 = dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl;
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/archive/import_whatsapp',
        filename: file.name,
        content_base64: b64,
        chat_name: (nameInput.value || '').trim(),
      });
      const inserted = Number(res.inserted || 0);
      const parsed = Number(res.parsed || 0);
      const skipped = Math.max(0, parsed - inserted);
      this._toast(caT('Importiert: {0} neu, {1} bereits vorhanden.', inserted, skipped), true);
      fileInput.value = '';
      nameInput.value = '';
      await this._refreshArchive();
    } catch (err) {
      this._toast(caT('WhatsApp-Import fehlgeschlagen: {0}', (err && err.message) || ''));
    } finally {
      btn.disabled = false;
    }
  }

  async _openArchivedChat(module, id, name) {
    this._closeArchive();
    await this._openChat(module, id, { id, module, name: name || id });
  }

  async _toggleMuteChat() {
    const chat = this._open;
    if (!chat || !this._hass) return;
    const options = [
      { value: '8h', label: caT('8 Stunden stummschalten') },
      { value: '1w', label: caT('1 Woche stummschalten') },
      { value: 'always', label: caT('Immer stummschalten') },
    ];
    if (chat.muted) options.unshift({ value: 'off', label: caT('Stummschaltung aufheben') });
    const duration = await caDialog(this.shadowRoot, {
      title: caT('Chat „{0}“ stummschalten', chat.name || chat.id),
      confirmText: caT('Speichern'),
      options,
    });
    if (!duration) return;
    try {
      await this._hass.callWS({
        type: 'chatassistant/mutes/set',
        kind: 'chats',
        target: `${chat.module}:${chat.id}`,
        duration,
      });
      chat.ca_muted = duration !== 'off';
      chat.muted = duration !== 'off';
      this._renderHeader();
      this._renderList();
      this._emitUnread();
    } catch (_err) {
      this._toast(caT('Stummschaltung konnte nicht gespeichert werden.'));
    }
  }

  _mediaHtml(m) {
    if (!m.media) return '';
    const path = caEscape(this._mediaPath(m));
    if (m.media === 'photo' || m.media === 'sticker') {
      return `<img class="photo" alt="${caT('Foto')}" loading="lazy" data-media="${path}">`;
    }
    // Inside the bubble the MDI icons speak; the emoji stay for text previews
    const label = (CA_MSG_MEDIA_LABELS[m.media] || caT('📎 Anhang')).replace(/^\S+\s/, '');
    if (m.media === 'voice' || m.media === 'audio' || m.media === 'video') {
      const name = m.media === 'audio' && m.file && m.file.name ? ` · ${caEscape(m.file.name)}` : '';
      return `<button type="button" class="play" data-media="${path}" data-kind="${m.media === 'video' ? 'video' : 'audio'}" data-label="${caEscape(label)}"><ha-icon icon="mdi:play"></ha-icon> ${caEscape(label)}${name}</button>`
        + `<div class="tr-slot">${this._transcriptInner(m)}</div>`;
    }
    const file = m.file || {};
    const name = file.name || label;
    const size = caMsgSize(file.size);
    return `<a class="file" href="#" data-media="${path}" data-name="${caEscape(file.name || 'datei')}"><ha-icon class="ca-i" icon="mdi:paperclip"></ha-icon> <span>${caEscape(name)}</span>${size ? ` <small>${caEscape(size)}</small>` : ''} <ha-icon class="ca-i" icon="mdi:download"></ha-icon></a>`;
  }

  // One message bubble; shared by the full render and by appending (D9)
  _msgHtml(m, showSender) {
    const media = this._mediaHtml(m);
    const quote = m.reply && m.reply.id != null ? `
        <div class="quote" data-reply="${caEscape(String(m.reply.id))}" role="button" tabindex="0">
          <strong>${caEscape(m.reply.sender || caT('Antwort auf'))}</strong><span>${caEscape(m.reply.text || caT('Nachricht'))}</span>
        </div>` : '';
    const canReply = this._open.kind !== 'channel';
    const ticks = m.out ? (m.read ? ' <span class="read">✓✓</span>' : ' ✓') : '';
    const link = m.link && caMsgSafeUrl(m.link.url) ? m.link : null;
    const preview = link ? `
        <a class="preview" href="${caEscape(link.url)}" target="_blank" rel="noopener noreferrer">
          ${link.image ? `<img class="preview-img" alt="" loading="lazy" data-media="${caEscape(`/api/chatassistant/messenger/media/${m.module}/${m.chat_id}/${m.id}`)}">` : ''}
          ${link.site ? `<span class="preview-site">${caEscape(link.site)}</span>` : ''}
          ${link.title ? `<span class="preview-title">${caEscape(link.title)}</span>` : ''}
          ${link.description ? `<span class="preview-desc">${caEscape(link.description)}</span>` : ''}
        </a>` : '';
    return `
        <div class="msg ${m.out ? 'out' : ''}" data-id="${caEscape(String(m.id))}">
          ${showSender && !m.out && m.sender ? `<div class="sender" style="color:color-mix(in srgb, ${caMsgAvatarColor(m.sender)} 70%, var(--primary-text-color))">${caEscape(m.sender)}</div>` : ''}
          ${quote}
          ${media}
          ${m.text ? `<span>${caMsgFormatText(m.text, m.links)}</span>` : ''}
          ${preview}
          <span class="meta">${caEscape(caMsgTime(m.ts, false))}${ticks}</span>
          ${(() => {
            const acts = (canReply ? `<button type="button" class="reply-btn" title="${caT('Antworten')}" aria-label="${caT('Antworten')}"><ha-icon icon="mdi:reply"></ha-icon></button>` : '')
              + (!m.out && caReadDescribe(m, 0) ? `<button type="button" class="reply-btn speak-btn" title="${caT('Vorlesen')}" aria-label="${caT('Vorlesen')}"><ha-icon icon="mdi:volume-high"></ha-icon></button>` : '');
            return acts ? `<span class="msg-acts">${acts}</span>` : '';
          })()}
        </div>`;
  }

  _renderMessages(scrollToEnd) {
    const box = this.shadowRoot.querySelector('.msgs');
    const composer = this.shadowRoot.querySelector('.composer');
    if (!this._open) {
      box.innerHTML = `<div class="empty">${caT('Wähle links einen Chat aus.')}</div>`;
      composer.style.display = 'none';
      return;
    }
    composer.style.display = this._open.kind === 'channel' ? 'none' : '';
    this._renderComposer();
    const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    const showSender = this._open.kind === 'group';
    let lastDay = '';
    const parts = [];
    for (const m of this._messages) {
      const d = m.ts ? new Date(m.ts) : null;
      const day = d ? d.toDateString() : '';
      if (day && day !== lastDay) {
        parts.push(`<div class="day">${caEscape(caMsgDayLabel(d))}</div>`);
        lastDay = day;
      }
      parts.push(this._msgHtml(m, showSender));
    }
    box.innerHTML = parts.join('') || `<div class="empty">${caT('Noch keine Nachrichten.')}</div>`;
    box.querySelectorAll('img.photo, img.preview-img').forEach((img) => this._loadMedia(img));
    if (scrollToEnd) this._stick = true;
    if (scrollToEnd || atBottom || this._stick) box.scrollTop = box.scrollHeight;
    this._autoTranscribe();
  }

  // ---- voice message transcripts --------------------------------------

  _trKey(module, chatId, id) {
    return `${module}|${chatId}|${id}`;
  }

  _transcriptInner(m) {
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (typeof m.transcript === 'string') {
      return m.transcript
        ? `<div class="transcript" title="${caT('Automatisch abgeschrieben')}"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caEscape(m.transcript)}</div>`
        : `<div class="transcript empty"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caT('Keine Sprache erkannt')}</div>`;
    }
    if (this._trPending.has(key)) return `<div class="transcript pending"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caT('Wird abgeschrieben …')}</div>`;
    if (!this._stt || !this._stt.available) return '';
    if (this._trErrors[key]) {
      return `<div class="transcript error"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caT('Abschreiben nicht möglich')} <button type="button" class="tr-btn" title="${caT('Nochmal versuchen')}" aria-label="${caT('Nochmal versuchen')}"><ha-icon icon="mdi:refresh"></ha-icon></button></div>`;
    }
    return `<button type="button" class="tr-btn" title="${caT('In Text umwandeln')}"><ha-icon icon="mdi:text-box-outline"></ha-icon> ${caT('Text')}</button>`;
  }

  _updateTranscript(m) {
    const el = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"] .tr-slot`);
    if (!el) return;
    const box = this.shadowRoot.querySelector('.msgs');
    const atBottom = box && box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    el.innerHTML = this._transcriptInner(m);
    if (box && atBottom) box.scrollTop = box.scrollHeight;
  }

  _autoTranscribe() {
    if (!this._stt || !this._stt.available || !this._stt.voice_auto) return;
    for (const m of this._messages) {
      if (m.media !== 'voice' || m.out || typeof m.transcript === 'string') continue;
      const key = this._trKey(m.module, m.chat_id, m.id);
      if (this._trPending.has(key) || this._trErrors[key] || this._trQueue.includes(m)) continue;
      this._trQueue.push(m);
    }
    this._pumpTranscripts();
  }

  _pumpTranscripts() {
    while (this._trActive < 2 && this._trQueue.length) {
      const m = this._trQueue.pop(); // newest first
      this._trActive += 1;
      this._transcribe(m).finally(() => {
        this._trActive -= 1;
        this._pumpTranscripts();
      });
    }
  }

  async _transcribe(m) {
    if (!m) return;
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (this._trPending.has(key)) return;
    this._trPending.add(key);
    delete this._trErrors[key];
    this._updateTranscript(m);
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/transcribe',
        module: m.module,
        chat_id: String(m.chat_id),
        message_id: m.id,
      });
      m.transcript = (res && res.text) || '';
    } catch (err) {
      this._trErrors[key] = (err && err.code) || 'error';
      console.warn('[ChatAssistant] Transcription failed:', err);
    } finally {
      this._trPending.delete(key);
      this._updateTranscript(m);
    }
  }
}

if (!customElements.get('chatassistant-messenger')) {
  customElements.define('chatassistant-messenger', ChatAssistantMessenger);
}

for (const prop of CA_SHARED_PROPS) {
  Object.defineProperty(ChatAssistantCard.prototype, prop, {
    configurable: true,
    enumerable: false,
    get() {
      return this._stateBag()[prop];
    },
    set(val) {
      this._stateBag()[prop] = val;
    },
  });
}

if (!customElements.get('chatassistant-card')) {
  customElements.define('chatassistant-card', ChatAssistantCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: 'chatassistant-card',
    name: 'ChatAssistant Card',
    description: caT('Modulare E2EE Video- & Sprach-Gegensprechanlage mit beidseitiger Bestätigung, Live-Transkription und Chat.'),
    preview: true,
  });

  console.info(
    `%c CHATASSISTANT %c v${CA_VERSION} geladen `,
    'background: #3b82f6; color: #fff; font-weight: bold; border-radius: 4px 0 0 4px;',
    'background: #10b981; color: #fff; font-weight: bold; border-radius: 0 4px 4px 0;'
  );
}

// Own sidebar page "ChatAssistant" (v2.54.0): the card over the full width
class ChatAssistantPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; min-height: 100vh; background: var(--primary-background-color); }
        .bar { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 12px;
          background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, white);
          font-size: 20px; box-sizing: border-box; }
        .wrap { padding: 12px; max-width: 1100px; margin: 0 auto; box-sizing: border-box; }
        @media (max-width: 600px) { .wrap { padding: 6px; } }
      </style>
      <div class="bar"><ha-menu-button></ha-menu-button><span>ChatAssistant</span></div>
      <div class="wrap"></div>`;
    this._card = document.createElement('chatassistant-card');
    this._card.setConfig({ layout: 'detail' });
    this.shadowRoot.querySelector('.wrap').appendChild(this._card);
  }

  set hass(hass) {
    caSetLang(hass);
    this._hass = hass;
    this._card.hass = hass;
    const btn = this.shadowRoot.querySelector('ha-menu-button');
    if (btn) btn.hass = hass;
  }

  set narrow(narrow) {
    const btn = this.shadowRoot.querySelector('ha-menu-button');
    if (btn) btn.narrow = narrow;
  }

  set panel(_panel) { /* nothing configurable yet */ }
}

if (!customElements.get('chatassistant-panel')) {
  customElements.define('chatassistant-panel', ChatAssistantPanel);
}

function caGlobalFrontendHass() {
  const root = document && document.querySelector
    ? document.querySelector('home-assistant')
    : null;
  return root && root.hass ? root.hass : null;
}

function caStartGlobalDoorbellRuntime(hass = caGlobalFrontendHass()) {
  const stationId = caExistingStationId();
  if (!stationId || !caGlobalDoorbellEnabled(stationId) || !hass || !hass.connection) {
    return false;
  }
  const runtime = caGetRuntime();
  if (!runtime) return false;
  if (!runtime.state._originConfig) {
    runtime.state._originConfig = {
      title: 'ChatAssistant',
      layout: 'detail',
      _globalRuntime: true,
    };
  }
  runtime.boot(hass);
  return runtime.booted;
}

function caScheduleGlobalDoorbellRuntime(attempt = 0) {
  if (typeof document === 'undefined' || typeof window === 'undefined') return;
  const stationId = caExistingStationId();
  if (!stationId || !caGlobalDoorbellEnabled(stationId)) return;
  if (caStartGlobalDoorbellRuntime()) {
    window.__caGlobalDoorbellReady = true;
    return;
  }
  if (attempt >= 120) return;
  clearTimeout(window.__caGlobalDoorbellTimer);
  window.__caGlobalDoorbellTimer = window.setTimeout(
    () => caScheduleGlobalDoorbellRuntime(attempt + 1),
    1000
  );
}

caScheduleGlobalDoorbellRuntime();

// English texts for caT() (v2.61.9); generated, keep keys identical to the German source.
function caEnTexts() {
  return {
    'verschlüsselter Chat': 'encrypted chat',
    '{0} Nachr.': '{0} msgs',
    'unbegrenzt': 'unlimited',
    'Du: ': 'You: ',
    'In Text umwandeln': 'Convert to text',
    '{0} um {1}': '{0} at {1}',
    'Ältere Anrufe anzeigen ({0} weitere)': 'Show older calls ({0} more)',
    'Medien im Anruf-Chat': 'media in the call chat',
    'Gäste in der Hauskonferenz': 'guests in the house conference',
    'Chat und Untertitel für Gäste': 'chat and captions for guests',
    'TURN-Relay für Fernanrufe': 'TURN relay for remote calls',
    'Emoji-Reaktionen und Live-Status im Chat': 'emoji reactions and live status in chat',
    'Nachrichten bearbeiten, für alle löschen und anheften': 'edit messages, delete for everyone and pin',
    'Der Partner': 'The partner',
    'älter': 'older',
    '{0} nutzt eine ältere ChatAssistant-Version (vor 2.49), die genaue Version ist unbekannt.': '{0} uses an older ChatAssistant version (before 2.49); the exact version is unknown.',
    '{0} nutzt v{1} und versteht diese Version (v{2}) nicht mehr. Bitte hier ChatAssistant aktualisieren.': '{0} uses v{1} and no longer understands this version (v{2}). Please update ChatAssistant here.',
    '{0} nutzt v{1}, das ist zu alt für eine Verbindung mit v{2}. Der Partner muss ChatAssistant aktualisieren.': '{0} uses v{1}, which is too old to connect with v{2}. The partner needs to update ChatAssistant.',
    '{0} nutzt v{1}. Dort fehlt noch: {2}. Anrufe gehen trotzdem.': '{0} uses v{1}. Still missing there: {2}. Calls work anyway.',
    '{0} nutzt v{1}, hier läuft v{2}. Alles funktioniert trotzdem.': '{0} uses v{1}, this one runs v{2}. Everything works anyway.',
    'Nachricht gelöscht': 'Message deleted',
    '📷 Foto': '📷 Photo',
    '🎤 Sprachnachricht': '🎤 Voice message',
    'Dieser Browser gibt die Kamera nicht frei.': 'This browser does not allow camera access.',
    'Live-Kamera': 'Live camera',
    'Live-Kamera · Bild wird verschlüsselt gesendet': 'Live camera · image is sent encrypted',
    'Abbrechen': 'Cancel',
    'Foto aufnehmen': 'Take photo',
    'Kamera wechseln': 'Switch camera',
    'Kein Zugriff auf die Kamera.': 'No access to the camera.',
    'Anrufe & Stationen': 'Calls & stations',
    'Festnetz': 'Landline',
    'Türklingel & Tür': 'Doorbell & door',
    'KI & Protokolle': 'AI & transcripts',
    'Weitere ChatAssistant-Regeln': 'More ChatAssistant rules',
    'Eingehender ChatAssistant-Anruf': 'Incoming ChatAssistant call',
    'Reagiert auf Einzel- und Rundrufe in deinem Zuhause.': 'Reacts to direct calls and broadcasts in your home.',
    'ChatAssistant-Anruf beendet': 'ChatAssistant call ended',
    'Startet nach dem Ende eines angenommenen oder abgelehnten Anrufs.': 'Starts after an answered or declined call has ended.',
    'Festnetz klingelt': 'Landline ringing',
    'Reagiert auf eingehende FRITZ!Box- oder SIP-Telefonate.': 'Reacts to incoming FRITZ!Box or SIP calls.',
    'Festnetz-Anruf verpasst': 'Missed landline call',
    'Reagiert nur auf tatsächlich verpasste Festnetz-Anrufe.': 'Reacts only to landline calls that were actually missed.',
    'Festnetz-Verbindung gestört': 'Landline connection lost',
    'Reagiert beim Verlust und Wiederherstellen der Telefonleitung.': 'Reacts when the phone line is lost and restored.',
    'KI-Zusammenfassung bereit': 'AI summary ready',
    'Nutzt eine neue, fertige ChatAssistant-Zusammenfassung.': 'Uses a new, finished ChatAssistant summary.',
    'Gesprächsprotokoll gespeichert': 'Call transcript saved',
    'Startet nach dem sicheren Speichern eines Protokolls.': 'Starts after a transcript has been saved.',
    'ChatAssistant-Türklingel klingelt': 'ChatAssistant doorbell ringing',
    'Reagiert auf jedes konfigurierte Türklingelprofil oder ein Profil.': 'Reacts to any configured doorbell profile or to one profile.',
    'Telegram-Türöffnung angefordert': 'Telegram door opening requested',
    'Reagiert auf den bereits absendergeprüften /ca_door-Impuls.': 'Reacts to the /ca_door trigger whose sender has already been checked.',
    'Leere ChatAssistant-Automation': 'Empty ChatAssistant automation',
    'Öffnet eine leere native Automation im ChatAssistant-Kontext.': 'Opens an empty native automation in the ChatAssistant context.',
    'QR-Code scannen': 'Scan QR code',
    'Halte die Kamera auf den Einladungs-QR-Code deines Freundes.': 'Point the camera at your friend\'s invitation QR code.',
    'Kamera nicht verfügbar. Bitte den Code eintippen oder einfügen.': 'Camera not available. Please type or paste the code.',
    'Text': 'Text',
    '{0} kopiert.': '{0} copied.',
    '{0} kopieren': 'Copy {0}',
    'Der Browser erlaubt hier kein automatisches Kopieren. Bitte markieren und kopieren:': 'The browser does not allow automatic copying here. Please select and copy:',
    'Fertig': 'Done',
    'Anruf abgelehnt.': 'Call declined.',
    'Besetzt – die Station telefoniert gerade.': 'Busy – the station is already on a call.',
    'Alle Stationen haben abgelehnt.': 'All stations declined.',
    'Niemand hat abgenommen.': 'Nobody answered.',
    'Anruf abgelehnt ({0}).': 'Call declined ({0}).',
    'Dieser Browser unterstützt keine Ende-zu-Ende-Verschlüsselung.': 'This browser does not support end-to-end encryption.',
    'Für diesen Kontakt ist noch kein Schlüssel verfügbar.': 'No key is available for this contact yet.',
    'Unbekanntes verschlüsseltes Chatformat.': 'Unknown encrypted chat format.',
    'Diese Nachricht ist nicht für diese Station verschlüsselt.': 'This message is not encrypted for this station.',
    'Schlüssel der Gegenstelle hat sich unerwartet geändert.': 'The other side\'s key changed unexpectedly.',
    'Schließen': 'Close',
    'Dialog': 'Dialog',
    'Bild': 'Image',
    'Echo Show': 'Echo Show',
    'Fire Tablet': 'Fire tablet',
    'Android-Handy': 'Android phone',
    'Android-Tablet': 'Android tablet',
    'Windows-PC': 'Windows PC',
    'Chromebook': 'Chromebook',
    'Linux-PC': 'Linux PC',
    'Station': 'Station',
    '1 Stunde': '1 hour',
    '8 Stunden': '8 hours',
    'Bis 7 Uhr': 'Until 7 am',
    'Bis zum Ausschalten': 'Until turned off',
    'bis zum Ausschalten': 'until turned off',
    'bis {0} Uhr': 'until {0}',
    'bis morgen {0} Uhr': 'until tomorrow {0}',
    'bis {0} {1} Uhr': 'until {0} {1}',
    'Klassisch': 'Classic',
    'Telefonklingel': 'Phone ring',
    'Ding-Dong': 'Ding-dong',
    'Marimba': 'Marimba',
    'Digital': 'Digital',
    'Harfe': 'Harp',
    'Sanft': 'Gentle',
    'Retro': 'Retro',
    'kein Zugriff': 'no access',
    'Gast': 'Guest',
    'Kumpel': 'Buddy',
    'Kumpel (Raum: {0})': 'Buddy (room: {0})',
    'Mikrofon': 'Microphone',
    'Kamera': 'Camera',
    'Lautsprecher': 'Speaker',
    'Gerät': 'Device',
    'Ohne HTTPS gibt der Browser das Mikrofon nicht frei.': 'Without HTTPS the browser does not allow microphone access.',
    'Dieser Browser unterstützt keinen Mikrofonzugriff.': 'This browser does not support microphone access.',
    'Aus': 'Off',
    'Rentier': 'Reindeer',
    'Katze': 'Cat',
    'Welpe': 'Puppy',
    'Brille': 'Glasses',
    'Krone': 'Crown',
    'Pirat': 'Pirate',
    'Zauberer': 'Wizard',
    'Falter': 'Butterfly',
    'Videoanruf': 'Video call',
    'Sprachanruf': 'Voice call',
    'Eingehender {0}!': 'Incoming {0}!',
    'Mit Video annehmen': 'Answer with video',
    'Nur Audio annehmen': 'Answer audio only',
    'Ablehnen': 'Decline',
    '⚡ Schnellantwort an Besucher senden:': '⚡ Send a quick reply to the visitor:',
    'Paket ablegen': 'Leave the parcel',
    'Komme gleich': 'Coming right away',
    'Später': 'Later',
    'Anruf an {0} …': 'Calling {0} …',
    'Es klingelt – warte, bis jemand abnimmt.': 'Ringing – wait until someone answers.',
    'Untertitel: {0}': 'Captions: {0}',
    'Untertitel: Browser-Spracherkennung': 'Captions: browser speech recognition',
    'Untertitel nicht verfügbar': 'Captions not available',
    'Stumm – keine Untertitel': 'Muted – no captions',
    'Untertitel aktiv': 'Captions on',
    'Hört zu …': 'Listening …',
    'Spracherkennung hakt …': 'Speech recognition is stuttering …',
    'Untertitel nicht verfügbar ({0})': 'Captions not available ({0})',
    'Sprache vom Browser nicht unterstützt': 'Language not supported by the browser',
    'Browser erlaubt keine Spracherkennung': 'Browser does not allow speech recognition',
    'Gegenstelle': 'Other side',
    'Antworten': 'Reply',
    'Kopieren': 'Copy',
    'Weiterleiten': 'Forward',
    'Speichern': 'Save',
    'Bearbeiten': 'Edit',
    'Loslösen': 'Unpin',
    'Anheften': 'Pin',
    'Info': 'Info',
    'Für alle löschen': 'Delete for everyone',
    'Löschen für mich': 'Delete for me',
    'Reaktion wählen': 'Choose reaction',
    'Deine Reaktion – antippen zum Entfernen': 'Your reaction – tap to remove',
    'Reaktion': 'Reaction',
    'Gesprochen (diktiert)': 'Spoken (dictated)',
    'Geschrieben': 'Written',
    'Live-Kamerabild': 'Live camera image',
    'Nicht mehr verfügbar': 'No longer available',
    'Wird gesendet …': 'Sending …',
    'Wird geladen …': 'Loading …',
    'Herunterladen': 'Download',
    'Noch keine Nachrichten. Schreib etwas oder schick ein Foto, Video oder eine Sprachnachricht.': 'No messages yet. Write something or send a photo, video or voice message.',
    'Zur angehefteten Nachricht': 'Go to pinned message',
    'Reagieren, antworten, kopieren …': 'React, reply, copy …',
    'Nachrichtenmenü': 'Message menu',
    'Weitergeleitet': 'Forwarded',
    'Du hast diese Nachricht gelöscht': 'You deleted this message',
    'Diese Nachricht wurde gelöscht': 'This message was deleted',
    'Foto von {0} – antippen zum Vergrößern': 'Photo from {0} – tap to enlarge',
    'Nicht zugestellt': 'Not delivered',
    'Foto': 'Photo',
    'Kumpel (Raum)': 'Buddy (room)',
    'Hauskonferenz': 'House conference',
    'ChatAssistant Festnetz': 'ChatAssistant landline',
    'Türklingel': 'Doorbell',
    'Aktives Gespräch': 'Active call',
    'Gesprächsfenster': 'Call window',
    'ChatAssistant · Aktives Gespräch': 'ChatAssistant · Active call',
    'Zur Karte': 'To the card',
    'Minimieren': 'Minimize',
    'Nur Standbild – Livebild nicht verfügbar': 'Still image only – live view not available',
    'Es klingelt': 'Someone is at the door',
    'Türklingel Kamera': 'Doorbell camera',
    'Standbild – Livebild verbindet …': 'Still image – connecting live view …',
    'Tür öffnen': 'Open door',
    'Direkte HA-Kamera wird verbunden …': 'Connecting direct HA camera …',
    'Livebild noch nicht verfügbar – Standbild bleibt aktiv': 'Live view not available yet – still image stays on',
    'Live': 'Live',
    'Tür öffnen?': 'Open the door?',
    'Der Türsummer wird jetzt für 5 Sekunden ausgelöst. Öffne nur, wenn die Person am Eingang eindeutig bekannt ist.': 'The door buzzer will now be triggered for 5 seconds. Only open if you clearly know the person at the entrance.',
    'Nicht öffnen': 'Don\'t open',
    'Türöffner-Skript ist nicht konfiguriert.': 'Door opener script is not configured.',
    'Türsummer ausgelöst.': 'Door buzzer triggered.',
    'Türsummer ausgelöst': 'Door buzzer triggered',
    'Türöffner hat nicht reagiert: {0}': 'Door opener did not respond: {0}',
    'Hauskonferenz ({0})': 'House conference ({0})',
    'Anruf': 'Call',
    'Kontakt': 'Contact',
    'Klingelt …': 'Ringing …',
    'Ruft …': 'Calling …',
    'Gehalten · ': 'On hold · ',
    'Wählt …': 'Dialing …',
    'Zum Verschieben ziehen': 'Drag to move',
    'Chat öffnen': 'Open chat',
    'Chat schließen': 'Close chat',
    'Mit Ton annehmen': 'Answer with sound',
    'Festnetz annehmen': 'Answer landline',
    'Annehmen': 'Answer',
    'Mikrofon einschalten': 'Turn microphone on',
    'Stummschalten': 'Mute',
    'Gespräch fortsetzen': 'Resume call',
    'Halten': 'Hold',
    'Ton einschalten': 'Turn sound on',
    'Ton stumm': 'Sound muted',
    'Browser Picture-in-Picture': 'Browser picture-in-picture',
    'Vergrößern': 'Enlarge',
    'Zurück zur Karte': 'Back to the card',
    'Auflegen': 'Hang up',
    'Ungültige Konfiguration': 'Invalid configuration',
    'Nicht stören': 'Do not disturb',
    'Wie lange? Anrufe erreichen dieses Gerät dann nicht, Rundrufe überspringen es.': 'For how long? Calls will not reach this device, broadcasts skip it.',
    'Einschalten': 'Turn on',
    'Online (erreichbar)': 'Online (reachable)',
    'Abwesend (Away)': 'Away',
    'Unsichtbar (Online-Status verborgen)': 'Invisible (online status hidden)',
    'Online': 'Online',
    'Präsenzstatus (Gesamtes Zuhause)': 'Presence (whole home)',
    'Präsenzstatus (Dieses Gerät)': 'Presence (this device)',
    'Aktuell: {0}. „Unsichtbar“ verbirgt den Online-Status vor Freunden und lehnt eingehende Anrufe ab.': 'Currently: {0}. “Invisible” hides the online status from friends and declines incoming calls.',
    '🟢 Online (erreichbar)': '🟢 Online (reachable)',
    '🟡 Abwesend (Away)': '🟡 Away',
    '🔴 Nicht stören': '🔴 Do not disturb',
    '👻 Online-Status verbergen (keine Anrufe)': '👻 Hide online status (no calls)',
    'Weiter': 'Next',
    'Wie lange?': 'For how long?',
    'Übernehmen': 'Apply',
    'Präsenzstatus konnte nicht geändert werden.': 'Presence could not be changed.',
    'Lautlos': 'Silent',
    'Wie lange? Anrufe kommen weiter an, aber ohne Klingelton, Echo-Ansage und Push-Ton.': 'For how long? Calls still come in, but without ringtone, Echo announcement and push sound.',
    'Lautlos ließ sich nicht umschalten.': 'Silent mode could not be switched.',
    'Name dieses Geräts': 'Name of this device',
    'Name speichern': 'Save name',
    'Name dieses Geräts: {0}, antippen zum Ändern': 'Name of this device: {0}, tap to change',
    'Name dieses Geräts ändern: {0}': 'Change the name of this device: {0}',
    'Nicht stören an': 'Do not disturb on',
    'Nicht stören aus': 'Do not disturb off',
    'Dein Kumpel': 'Your buddy',
    '{0} ist nicht mehr im Raum.': '{0} is no longer in the room.',
    'Diese Seite ist im Raum schon belegt (anderer Tab oder anderes Gerät). Schließe den anderen oder tausche in den Raum-Optionen die Seite.': 'This page is already taken in the room (another tab or device). Close the other one or swap the page in the room options.',
    'Die Raum-Vermittlung (0.peerjs.com) leitet gerade keine Nachrichten weiter. Anrufe über den Raum-Code sind im Moment nicht möglich.': 'The room relay (0.peerjs.com) is not forwarding messages right now. Calls via room code are not possible at the moment.',
    '{0} hat die Einladung abgelehnt.': '{0} declined the invitation.',
    '{0} hat nicht geantwortet.': '{0} did not answer.',
    'Die Konferenz bei {0} ist zu Ende.': 'The conference at {0} has ended.',
    'Gastgeber': 'Host',
    '{0} hat alle anderen stummgeschaltet.': '{0} muted everyone else.',
    'Ein Freund': 'A friend',
    '{0} hat deine Einladung angenommen.': '{0} accepted your invitation.',
    'einer Station': 'a station',
    'Anruf wird von {0} weitergeleitet …': 'Call is being transferred by {0} …',
    'Alle Stationen (Rundumruf)': 'All stations (broadcast)',
    'Am Handy beantwortet:\n„{0}“': 'Answered on the phone:\n“{0}”',
    'Am Handy abgelehnt.': 'Declined on the phone.',
    'einer anderen Station': 'another station',
    'Anruf wurde von {0} entgegengenommen.': 'The call was answered by {0}.',
    '{0} ist als Gast dabei.': '{0} joined as a guest.',
    'Partner': 'Partner',
    'Zurückrufen geht gerade nicht: die Station ist nicht erreichbar.': 'Calling back is not possible right now: the station is not reachable.',
    '{0} zurückrufen?': 'Call {0} back?',
    'Raum-Verbindung nicht aktiv': 'Room connection not active',
    'Anruf konnte nicht aufgebaut werden: {0}': 'Call could not be set up: {0}',
    '🔇 Nur Zuhören: Diese Seite ist ohne HTTPS geöffnet, deshalb gibt der Browser Mikrofon und Kamera nicht frei. Öffne Home Assistant über HTTPS (z. B. die Nabu-Casa-Adresse) oder in der Companion-App.': '🔇 Listen only: this page is open without HTTPS, so the browser does not allow microphone and camera. Open Home Assistant via HTTPS (for example the Nabu Casa address) or in the Companion app.',
    '🔇 Nur Zuhören: Mikrofon und Kamera sind im Browser blockiert. Über das Symbol links in der Adresszeile erlauben und erneut beitreten.': '🔇 Listen only: microphone and camera are blocked in the browser. Allow them via the icon on the left of the address bar and join again.',
    '🔇 Nur Zuhören: Kein Mikrofon gefunden oder es wird gerade von einer anderen App benutzt.': '🔇 Listen only: no microphone found, or another app is using it.',
    '🔇 Nur Zuhören: Dieser Browser unterstützt keinen Mikrofonzugriff.': '🔇 Listen only: this browser does not support microphone access.',
    '📷 Kamera nicht verfügbar – du bist nur mit Ton dabei.': '📷 Camera not available – you are joining with audio only.',
    'Die Gegenstelle': 'The other side',
    'Verbindung zu {0} verloren.': 'Connection to {0} lost.',
    'Verpasster Anruf von {0}.': 'Missed call from {0}.',
    'Das Protokoll des Raum-Anrufs konnte nicht gespeichert werden.': 'The transcript of the room call could not be saved.',
    'Bitte beende zuerst das aktuelle Gespräch.': 'Please end the current call first.',
    'Konferenz bei {0}': 'Conference at {0}',
    'Beitritt zur Konferenz fehlgeschlagen: {0}': 'Joining the conference failed: {0}',
    'Hauskonferenz: {0}': 'House conference: {0}',
    'der Gegenstelle': 'the other side',
    'Verbindung zu {0} abgebrochen.': 'Connection to {0} dropped.',
    'Verbindung zu {0} wird wiederhergestellt …': 'Restoring connection to {0} …',
    'Verbindung wird wiederhergestellt …': 'Restoring connection …',
    'Verbindung wiederhergestellt.': 'Connection restored.',
    '{0} im Gespräch · beitreten': '{0} on a call · join',
    'Alle Stationen zusammen': 'All stations together',
    'Gespräch': 'Call',
    'Dieses Protokoll gibt es nicht mehr (Home Assistant behält die neuesten 200).': 'This transcript no longer exists (Home Assistant keeps the newest 200).',
    'Protokoll konnte nicht geladen werden.': 'Transcript could not be loaded.',
    ' (bis zum Verlassen)': ' (until leaving)',
    'Protokoll – {0}{1}': 'Transcript – {0}{1}',
    'Person 2': 'Person 2',
    'Person 3': 'Person 3',
    'Transkription testen': 'Test transcription',
    'Wähle, wer gerade spricht, und sprich oder tippe. Gespeichert landet es unter „Protokolle“ und lässt sich dort auswerten.': 'Choose who is speaking, then speak or type. Once saved it appears under “Transcripts” and can be analysed there.',
    'Personen': 'People',
    'Sprechen': 'Speak',
    'Oder hier tippen und Enter': 'Or type here and press Enter',
    'Leeren': 'Clear',
    'Als Protokoll speichern': 'Save as transcript',
    '{0} spricht': '{0} is speaking',
    'Name Person {0}': 'Name person {0}',
    'Dritte Person': 'Third person',
    'Dritte Person entfernen': 'Remove third person',
    'Noch nichts gesagt.': 'Nothing said yet.',
    'Zeile löschen': 'Delete line',
    'Person {0}': 'Person {0}',
    'Ohne HTTPS gibt der Browser das Mikrofon nicht frei. Tippen geht trotzdem.': 'Without HTTPS the browser does not allow microphone access. Typing still works.',
    'Mikrofon nicht verfügbar oder nicht erlaubt. Tippen geht trotzdem.': 'Microphone not available or not allowed. Typing still works.',
    'Keine Spracherkennung verfügbar (weder Home Assistant noch Browser). Tippen geht trotzdem.': 'No speech recognition available (neither Home Assistant nor the browser). Typing still works.',
    'Erkennung: {0}': 'Recognition: {0}',
    'Erkennung: Spracherkennung des Browsers': 'Recognition: browser speech recognition',
    'Testgespräch als Protokoll gespeichert.': 'Test conversation saved as a transcript.',
    'Testgespräch': 'Test conversation',
    'Protokolle speichern ist ausgeschaltet (Integration → Konfigurieren → Datenschutz).': 'Saving transcripts is turned off (integration → Configure → Privacy).',
    'Speichern hat nicht geklappt.': 'Saving did not work.',
    'Herunterladen ist in diesem Browser nicht möglich.': 'Downloading is not possible in this browser.',
    'Verlauf – {0}': 'History – {0}',
    'Wird laufend ergänzt. Das vollständige Protokoll steht nach dem Gespräch unter „Protokolle“.': 'Updated continuously. The complete transcript is available under “Transcripts” after the call.',
    'KI-Assistent': 'AI assistant',
    'Was soll der KI-Assistent tun?': 'What should the AI assistant do?',
    'Zusammenfassen': 'Summarise',
    'Aufgaben &amp; Termine': 'Tasks &amp; appointments',
    'Protokoll mit Beschlüssen': 'Minutes with decisions',
    'Ins Englische übersetzen': 'Translate into English',
    'Eigene Frage …': 'Own question …',
    'Auswerten': 'Analyse',
    'Frage oder Anweisung an den KI-Assistenten': 'Question or instruction for the AI assistant',
    'Ergebnis laden': 'Load result',
    'Dateiformat': 'File format',
    'Text (.txt)': 'Text (.txt)',
    'Markdown (.md)': 'Markdown (.md)',
    'Untertitel (.vtt)': 'Subtitles (.vtt)',
    'Noch nichts mitgeschrieben – sobald jemand spricht, erscheint es hier.': 'Nothing transcribed yet – as soon as someone speaks, it appears here.',
    'Es gibt noch nichts auszuwerten.': 'There is nothing to analyse yet.',
    '{0} – der Assistent arbeitet …': '{0} – the assistant is working …',
    'Der KI-Assistent konnte das nicht erledigen.': 'The AI assistant could not do that.',
    'Nach Brainstorm (mit Kategorien)': 'To Brainstorm (with categories)',
    ' (Standard)': ' (default)',
    'Unbekannt': 'Unknown',
    'Verlauf leeren?': 'Clear history?',
    'Ein Eintrag wird auf diesem Gerät entfernt. Gespeicherte Protokolle und Schnappschüsse bleiben in Home Assistant.': 'One entry is removed on this device. Saved transcripts and snapshots stay in Home Assistant.',
    '{0} Einträge werden auf diesem Gerät entfernt. Gespeicherte Protokolle und Schnappschüsse bleiben in Home Assistant.': '{0} entries are removed on this device. Saved transcripts and snapshots stay in Home Assistant.',
    'Besucher': 'Visitor',
    '⚡ Schnellantwort: {0}': '⚡ Quick reply: {0}',
    'Schnellantwort: {0}': 'Quick reply: {0}',
    'Schnellantwort gesendet:\n„{0}“': 'Quick reply sent:\n“{0}”',
    'Für mich laut schalten': 'Unmute for me',
    'Für mich stummschalten': 'Mute for me',
    'Teilnehmer stummschalten': 'Mute participant',
    'Lautstärke für {0}': 'Volume for {0}',
    'Bild {0} wird geliefert': 'Image {0} is being delivered',
    'Bild kommt an, wird aber nicht angezeigt': 'Image arrives but is not shown',
    'Kein Bild von dieser Station empfangen': 'No image received from this station',
    ' · Spuren {0} · Video ein: {1} B, {2} Bilder': ' · tracks {0} · video in: {1} B, {2} frames',
    'läuft': 'running',
    'Tippen für Ton': 'Tap for sound',
    'Mitschreiben beenden': 'Stop transcribing',
    'Anfrage zum Mitschreiben zurückziehen': 'Withdraw the transcription request',
    'Mitschreiben (Untertitel) – fragt die anderen um Zustimmung': 'Transcribe (captions) – asks the others for consent',
    'Die Gegenseite ist nicht erreichbar und kann dem Mitschreiben nicht zustimmen. Es wird nichts transkribiert.': 'The other side is not reachable and cannot agree to transcription. Nothing will be transcribed.',
    'Anfrage gesendet – mitgeschrieben wird erst nach Zustimmung.': 'Request sent – transcription only starts after consent.',
    'Gegenseite': 'Other side',
    '{0} ist einverstanden – es wird mitgeschrieben.': '{0} agrees – the call is being transcribed.',
    '{0} möchte nicht, dass mitgeschrieben wird.': '{0} does not want the call to be transcribed.',
    '{0} hat das Mitschreiben beendet.': '{0} stopped the transcription.',
    'Bisher Mitgeschriebenes ansehen, herunterladen oder vom KI-Assistenten auswerten lassen': 'View, download or let the AI assistant analyse what has been transcribed so far',
    'Mitschrift': 'Transcription',
    'Die Gegenseite': 'The other side',
    'möchte das Gespräch mitschreiben (Untertitel und Gesprächsprotokoll). Deine Stimme wird nur mit deiner Zustimmung transkribiert.': 'would like to transcribe the call (captions and transcript). Your voice is only transcribed with your consent.',
    'Zustimmen': 'Agree',
    'Mikrofon ist stumm – einschalten (M)': 'Microphone is muted – turn on (M)',
    'Mikrofon stummschalten (M)': 'Mute microphone (M)',
    'Kamera ist aus – einschalten': 'Camera is off – turn on',
    'Kamera ausschalten': 'Turn camera off',
    'Du bist stumm': 'You are muted',
    'Gegenüber': 'Other side',
    '{0} ist stumm': '{0} is muted',
    'Mikrofon getrennt – jetzt das Standard-Mikrofon': 'Microphone disconnected – now using the default microphone',
    'Kein Mikrofon mehr verfügbar': 'No microphone available any more',
    '{0} erkannt – wechseln': '{0} detected – switch',
    ' (von einer anderen App belegt?)': ' (used by another app?)',
    '{0} lässt sich nicht öffnen{1}': '{0} cannot be opened{1}',
    '{0} nicht angeschlossen – Standardgerät wird benutzt': '{0} not connected – using the default device',
    'Weitere Knöpfe schließen': 'Close more buttons',
    'Weitere Knöpfe': 'More buttons',
    'Kamera wechseln (vorne/hinten)': 'Switch camera (front/back)',
    'Rückkamera': 'Rear camera',
    'Frontkamera': 'Front camera',
    'Kamera gewechselt': 'Camera switched',
    'Kamera lässt sich nicht wechseln': 'Camera cannot be switched',
    'Mikrofon, Kamera, Lautsprecher wechseln': 'Switch microphone, camera, speaker',
    'Standard des Systems': 'System default',
    'Keine Geräte gefunden': 'No devices found',
    'Gespeichertes Gerät': 'Saved device',
    '(nicht angeschlossen)': '(not connected)',
    'Sprich etwas – der Balken zeigt den Pegel.': 'Say something – the bar shows the level.',
    'Vorschau beenden': 'Stop preview',
    'Ohne HTTPS gibt der Browser Mikrofon und Kamera nicht frei.': 'Without HTTPS the browser does not allow microphone and camera access.',
    'Gerät lässt sich nicht öffnen: {0}': 'Device cannot be opened: {0}',
    'Vorschau': 'Preview',
    'Eigene': 'Own',
    'Gelöschter Ton (klingelt klassisch)': 'Deleted sound (rings classic)',
    'Probehören': 'Preview',
    '{0} probehören': 'Preview {0}',
    'Löschen': 'Delete',
    '{0} löschen': 'Delete {0}',
    'Noch keine eigenen Töne.': 'No own sounds yet.',
    'Klingelton löschen?': 'Delete ringtone?',
    '„{0}“ verschwindet auf allen Geräten. Wo er gewählt ist, klingelt es danach klassisch.': '“{0}” disappears on all devices. Where it is selected, the classic ring is used instead.',
    'Löschen fehlgeschlagen: {0}': 'Deleting failed: {0}',
    'Die Datei ist größer als 3 MB. Kürze den Ton oder wähle eine kleinere Datei.': 'The file is larger than 3 MB. Shorten the sound or choose a smaller file.',
    '„{0}“ wird hochgeladen …': 'Uploading “{0}” …',
    'Die Datei ist zu groß (höchstens 3 MB).': 'The file is too large (at most 3 MB).',
    'Dieses Format kennt der Browser nicht. Nimm MP3, M4A, WAV, OGG oder FLAC.': 'The browser does not know this format. Use MP3, M4A, WAV, OGG or FLAC.',
    'Es sind schon 40 eigene Töne gespeichert. Lösche erst einen.': '40 own sounds are already saved. Delete one first.',
    'Die Datei passt nicht.': 'The file does not fit.',
    'Hochladen fehlgeschlagen ({0}).': 'Upload failed ({0}).',
    '„{0}“ ist gespeichert, aber dieser Browser kann es nicht abspielen. Hier klingelt es dann klassisch.': '“{0}” is saved, but this browser cannot play it. The classic ring is used here instead.',
    '„{0}“ ist gespeichert. Wähle ihn oben für Anrufe oder Festnetz.': '“{0}” is saved. Choose it above for calls or the landline.',
    'Hochladen fehlgeschlagen: {0}': 'Upload failed: {0}',
    'Du sprichst, bist aber stumm – tippen zum Einschalten': 'You are speaking but muted – tap to unmute',
    'Gesichtseffekt wechseln oder ausschalten': 'Change or turn off the face effect',
    'Gesichtseffekte (Masken, Geweih, Hüte, Brillen)': 'Face effects (masks, antlers, hats, glasses)',
    'Gesichtseffekte': 'Face effects',
    'Effektleiste schließen': 'Close the effects bar',
    'Bitte erst die Kamera einschalten.': 'Please turn the camera on first.',
    'Keine Kamera aktiv.': 'No camera active.',
    'Gesichtseffekt konnte im Browser nicht gestartet werden.': 'The face effect could not be started in the browser.',
    'Chat & Medien': 'Chat & media',
    'Nachricht …': 'Message …',
    'Zurück': 'Back',
    'Ende-zu-Ende-verschlüsselt': 'End-to-end encrypted',
    'Chatverlauf': 'Chat history',
    'Emoji einfügen': 'Insert emoji',
    'Anhängen': 'Attach',
    'Foto, Video oder Audio': 'Photo, video or audio',
    'Diktieren (Sprache zu Text)': 'Dictate (speech to text)',
    'Kamera-Foto (Live)': 'Camera photo (live)',
    'Foto vom eigenen Bild senden': 'Send a photo of your own picture',
    'Live-Kamerabild aufnehmen und senden': 'Take and send a live camera image',
    'Senden': 'Send',
    'Diese Datei kann nicht gesendet werden. Bilder als JPG oder PNG, Videos als MP4 oder WebM.': 'This file cannot be sent. Images as JPG or PNG, videos as MP4 or WebM.',
    'Chat & Bilder – {0} neue Nachrichten': 'Chat & images – {0} new messages',
    'Chat & Bilder – 1 neue Nachricht': 'Chat & images – 1 new message',
    'Chat & Bilder': 'Chat & images',
    'Chat': 'Chat',
    'Neue Mediennachricht': 'New media message',
    'Dieses Format kann nicht gesendet werden. Videos als MP4 oder WebM, Audio als MP3, M4A, OGG oder WAV.': 'This format cannot be sent. Videos as MP4 or WebM, audio as MP3, M4A, OGG or WAV.',
    'Die Datei ist zu groß ({0}). In diesem Gespräch gehen höchstens {1}.': 'The file is too large ({0}). At most {1} is possible in this call.',
    'Ende-zu-Ende-Verschlüsselung ist noch nicht bereit.': 'End-to-end encryption is not ready yet.',
    'Der sichere Schlüssel des Raum-Partners ist noch nicht verfügbar.': 'The room partner\'s secure key is not available yet.',
    'Chat-Verbindung ist nicht bereit.': 'Chat connection is not ready.',
    'Verschlüsselungsmodul fehlt.': 'Encryption module missing.',
    'Eine verschlüsselte Nachricht konnte nicht geöffnet werden.': 'An encrypted message could not be opened.',
    'Aufnahme beenden und senden': 'Stop recording and send',
    'Sprachnachricht aufnehmen': 'Record voice message',
    'Dieser Browser kann keine Sprachnachrichten aufnehmen.': 'This browser cannot record voice messages.',
    'Kein Zugriff aufs Mikrofon.': 'No access to the microphone.',
    'Nachricht bearbeiten': 'Edit message',
    'Bearbeiten abbrechen': 'Cancel editing',
    'Antwort abbrechen': 'Cancel reply',
    'Die Änderung kam nicht an; die Gegenseite sieht noch den alten Text.': 'The change did not arrive; the other side still sees the old text.',
    '{0} (Raum)': '{0} (room)',
    'Weiterleiten geht nach dem Gespräch: Während eines Anrufs bleibt der Chat beim Gesprächspartner.': 'Forwarding works after the call: during a call the chat stays with the person you are talking to.',
    'Gerade ist niemand erreichbar, an den die Nachricht gehen könnte.': 'Nobody the message could go to is reachable right now.',
    'Weiterleiten an': 'Forward to',
    'Die Datei ist nicht mehr verfügbar und kann nicht weitergeleitet werden.': 'The file is no longer available and cannot be forwarded.',
    'An {0} weitergeleitet.': 'Forwarded to {0}.',
    'Nach Brainstorm': 'To Brainstorm',
    '💡 Nach Brainstorm': '💡 To Brainstorm',
    'Der KI-Assistent sucht Aufgaben, Einkäufe, Termine und Ideen …': 'The AI assistant is looking for tasks, shopping, appointments and ideas …',
    'Der KI-Assistent konnte keine Liste erstellen.': 'The AI assistant could not create a list.',
    'Im Gespräch wurde nichts gefunden, was man festhalten müsste.': 'Nothing was found in the conversation that needs to be kept.',
    'Aufgaben': 'Tasks',
    'Einkauf': 'Shopping',
    'Termine': 'Appointments',
    'Ideen': 'Ideas',
    'Ein Eintrag ist keiner Kategorie sicher zuzuordnen und steht auf Inbox.': 'One entry could not be matched to a category with certainty and is set to Inbox.',
    '{0} Einträge sind keiner Kategorie sicher zuzuordnen und stehen auf Inbox.': '{0} entries could not be matched to a category with certainty and are set to Inbox.',
    'Bei Bedarf unten umstellen.': 'Change below if needed.',
    'schon offen in {0}': 'already open in {0}',
    'Kategorie': 'Category',
    'Kategorie unsicher – bitte prüfen': 'Category uncertain – please check',
    '{0} nach Brainstorm': '{0} to Brainstorm',
    'Protokoll: {0}': 'Transcript: {0}',
    'Eintrag': 'entry',
    'Einträge': 'entries',
    '{0} {1} in Brainstorm angelegt.': '{0} {1} created in Brainstorm.',
    '{0} von {1} in Brainstorm angelegt.': '{0} of {1} created in Brainstorm.',
    'hat nicht geklappt': 'did not work',
    'Brainstorm: {0}': 'Brainstorm: {0}',
    'Auf Echo vorlesen': 'Read aloud on Echo',
    'Merken': 'Keep',
    'Vorlesen': 'Read aloud',
    'Der Echo liest die Nachricht vor.': 'The Echo reads the message aloud.',
    '💡 Brainstorm-Notiz': '💡 Brainstorm note',
    'Merken in': 'Keep in',
    'Brainstorm-Kategorie': 'Brainstorm category',
    '✨ Automatisch (KI schlägt vor)': '✨ Automatic (AI suggests)',
    'Der KI-Assistent sucht die passende Kategorie …': 'The AI assistant is looking for the right category …',
    'Antwort vorschlagen': 'Suggest reply',
    'Übersetzen': 'Translate',
    'Der KI-Assistent arbeitet …': 'The AI assistant is working …',
    'Antwortvorschlag': 'Suggested reply',
    'Übersetzung': 'Translation',
    'Zusammenfassung': 'Summary',
    'In Eingabe übernehmen': 'Use in the input',
    'Kopiert.': 'Copied.',
    'Das hat nicht geklappt.': 'That did not work.',
    'Kopieren wird von diesem Browser blockiert.': 'Copying is blocked by this browser.',
    'Medien': 'Media',
    'Gesendet': 'Sent',
    'Empfangen': 'Received',
    ' · weitergeleitet': ' · forwarded',
    'Ende-zu-Ende (nur ihr beide könnt sie lesen)': 'End-to-end (only you two can read it)',
    'über Home Assistant (Hauskonferenz)': 'via Home Assistant (house conference)',
    'Verschlüsselung: {0}': 'Encryption: {0}',
    'Abgeschickt': 'Sent',
    'Erhalten': 'Received',
    'Status: {0}': 'Status: {0}',
    'Antwort auf: {0}: {1}': 'Reply to: {0}: {1}',
    'du': 'you',
    'Reaktionen: {0}': 'Reactions: {0}',
    'Nachricht': 'Message',
    'Die Gegenstelle hat noch eine ältere ChatAssistant-Version. Bearbeiten, Löschen für alle und Anheften gehen erst, wenn beide mindestens 2.52 haben.': 'The other side still runs an older ChatAssistant version. Editing, deleting for everyone and pinning only work once both have at least 2.52.',
    'Für alle löschen?': 'Delete for everyone?',
    'Die Nachricht wird bei dir und bei der Gegenseite durch „Nachricht gelöscht“ ersetzt.': 'The message is replaced by “Message deleted” for you and for the other side.',
    'Die Gegenseite war nicht erreichbar; dort steht die Nachricht noch.': 'The other side was not reachable; the message is still there.',
    'Für dich löschen?': 'Delete for you?',
    'Die Nachricht verschwindet nur auf diesem Gerät. Die Gegenseite behält sie.': 'The message only disappears on this device. The other side keeps it.',
    'Die Gegenstelle hat noch eine ältere ChatAssistant-Version und sieht Reaktionen erst nach einem Update.': 'The other side still runs an older ChatAssistant version and only sees reactions after an update.',
    'Diktat beenden': 'Stop dictation',
    'Nachricht diktieren': 'Dictate message',
    'Dieser Browser gibt das Mikrofon nicht frei.': 'This browser does not allow microphone access.',
    'Weiter sprechen oder senden …': 'Keep talking or send …',
    'Keine Spracherkennung verfügbar. Richte in Home Assistant eine Sprache-zu-Text-Engine ein oder nutze einen Browser mit Spracherkennung.': 'No speech recognition available. Set up a speech-to-text engine in Home Assistant or use a browser with speech recognition.',
    'Aktive Version von ChatAssistant': 'Active ChatAssistant version',
    'Zur Kachelansicht minimieren': 'Minimise to tile view',
    'Karte minimieren': 'Minimise card',
    'FRITZ!Box': 'FRITZ!Box',
    'Telefon-App nicht erreichbar': 'Phone app not reachable',
    'Verbindet …': 'Connecting …',
    'Bereit': 'Ready',
    'Offline': 'Offline',
    'Anmeldung bei {0} abgelehnt (Zugangsdaten in App „Telefon“ prüfen).': 'Login at {0} refused (check the credentials in the “Phone” app).',
    '{0} antwortet nicht (Host/IP oder Anbieterdaten in App „Telefon“ prüfen).': '{0} does not answer (check host/IP or provider details in the “Phone” app).',
    '{0} · Echo-Test bereit': '{0} · echo test ready',
    'FRITZ!Box{0} lehnt Anmeldung ab (Benutzer/Kennwort prüfen) · Echo-Test bereit': 'FRITZ!Box{0} refuses the login (check user/password) · echo test ready',
    'Prüfe sip_username und sip_password in den Optionen der App „Telefon (ChatAssistant)“.': 'Check sip_username and sip_password in the options of the “Phone (ChatAssistant)” app.',
    '{0} antwortet nicht · Echo-Test bereit': '{0} does not answer · echo test ready',
    'Tipp: Trage in den App-Optionen von „Telefon (ChatAssistant)“ unter fritzbox_host direkt die IP-Adresse (z. B. 192.168.178.1) statt fritz.box ein.': 'Tip: in the app options of “Phone (ChatAssistant)”, enter the IP address directly under fritzbox_host (for example 192.168.178.1) instead of fritz.box.',
    'Leitung: {0}': 'Line: {0}',
    'Festnetz verbunden': 'Landline connected',
    'Bereit · {0}': 'Ready · {0}',
    'Besetzt.': 'Busy.',
    'Nicht erreicht ({0}).': 'Not reached ({0}).',
    'Anruf an {0} weitergeleitet.': 'Call transferred to {0}.',
    'Echo-Test kann nicht weitergeleitet werden.': 'The echo test cannot be transferred.',
    'Weiterleiten gerade nicht möglich.': 'Transferring is not possible right now.',
    'Protokolle sind in ChatAssistant deaktiviert. Unter Einstellungen → Transkription zuerst „Gesprächsprotokolle speichern“ aktivieren.': 'Transcripts are turned off in ChatAssistant. First turn on “Save call transcripts” under Settings → Transcription.',
    'Mitschrift beendet. Die vorhandenen Sätze werden beim Auflegen als Protokoll gespeichert.': 'Transcription stopped. The existing sentences are saved as a transcript when you hang up.',
    'Diese Mitschrift wurde bereits beendet. Beim Auflegen wird sie gespeichert.': 'This transcription has already been stopped. It is saved when you hang up.',
    'Anruf-Transkription ist in ChatAssistant deaktiviert. Aktivieren unter Einstellungen → Transkription.': 'Call transcription is turned off in ChatAssistant. Turn it on under Settings → Transcription.',
    'Für die Festnetz-Mitschrift ist eine Home-Assistant-STT-Engine erforderlich. Bitte zuerst in Assist/Spracherkennung einrichten.': 'Landline transcription needs a Home Assistant STT engine. Please set one up in Assist/speech recognition first.',
    'Telefonat als Text mitschreiben?': 'Transcribe the phone call as text?',
    'Bitte die Zustimmung der Gegenseite vorher einholen. Es wird nur Text gespeichert; das Audio selbst wird nicht gespeichert. Die Home-Assistant-Spracherkennung „{0}“ verarbeitet beide Gesprächsspuren; bei einer Cloud-Engine kann Audio an diesen Anbieter gehen. Der Hinweis ersetzt keine Rechtsberatung.': 'Please get the other side\'s consent first. Only text is saved; the audio itself is not stored. The Home Assistant speech recognition “{0}” processes both sides of the call; with a cloud engine, audio may go to that provider. This note is not legal advice.',
    'Vorschlag für die Ansage: „Ich möchte dieses Telefonat als Text protokollieren lassen. Bist du damit einverstanden?“': 'Suggested announcement: “I would like to have this phone call transcribed as text. Is that all right with you?”',
    'Zustimmung vorhanden – Mitschreiben': 'Consent given – transcribing',
    'Nicht mitschreiben': 'Don\'t transcribe',
    'Text-Mitschrift aktiv ({0}). Bitte die Mitschrift nach dem Gespräch im Protokolle-Tab prüfen.': 'Text transcription active ({0}). Please check the transcript in the Transcripts tab after the call.',
    'STT-Fehler': 'STT error',
    'Mitschrift konnte nicht starten ({0}).': 'Transcription could not start ({0}).',
    'Telefonprotokoll gespeichert. Es ist im Tab „Protokolle“ verfügbar.': 'Phone transcript saved. It is available in the “Transcripts” tab.',
    'Telefon-Mitschrift wurde nicht gespeichert, da Protokolle in ChatAssistant deaktiviert sind.': 'The phone transcription was not saved because transcripts are turned off in ChatAssistant.',
    'Das Telefonprotokoll konnte nicht zugeordnet oder gespeichert werden.': 'The phone transcript could not be matched or saved.',
    'Echo-Test': 'Echo test',
    'Anrufen': 'Call',
    '{0} anrufen': 'Call {0}',
    'Weitergeleitet von {0}': 'Transferred by {0}',
    'Festnetz-Anruf': 'Landline call',
    'Telefonat mit {0}': 'Call with {0}',
    'Gehalten': 'On hold',
    'Gegenstelle hält': 'Other side is holding',
    'Text-Mitschrift aktiv': 'Text transcription active',
    'Text-Mitschrift beendet': 'Text transcription stopped',
    'An Station weiterleiten': 'Transfer to a station',
    ' (Bitte nicht stören)': ' (do not disturb)',
    'Keine andere lokale Station online.': 'No other local station online.',
    'Stumm': 'Muted',
    'Mikro': 'Mic',
    'Fortsetzen': 'Resume',
    'Tastatur': 'Keypad',
    'Tasten': 'Keys',
    'Text-Mitschrift beenden': 'Stop text transcription',
    'Telefonat als Text mitschreiben': 'Transcribe the phone call as text',
    'Protokoll an': 'Transcript on',
    'Beendet': 'Ended',
    'Protokoll': 'Transcript',
    'Bitte eine Nummer eingeben (Ziffern, +, * oder #).': 'Please enter a number (digits, +, * or #).',
    'Erst das laufende Gespräch beenden.': 'End the current call first.',
    'Das Telefon ist gerade nicht verbunden.': 'The phone is not connected right now.',
    'Es läuft schon ein Telefonat.': 'A phone call is already in progress.',
    'Wählen ging nicht.': 'Dialing did not work.',
    'Angenommen': 'Answered',
    'Verpasst': 'Missed',
    'Abgelehnt': 'Declined',
    'Nicht erreicht': 'Not reached',
    ' (Bereit)': ' (ready)',
    'Leitung': 'Line',
    'Leitung auswählen': 'Choose line',
    ' · {0} Kontakte': ' · {0} contacts',
    'Telefonbuch aktualisieren': 'Refresh phone book',
    'Nummer oder Name': 'Number or name',
    'Nummer': 'Number',
    'Telefonnummer oder Name aus dem Telefonbuch': 'Phone number or name from the phone book',
    'Kontakt vom Smartphone wählen': 'Choose a contact from the phone',
    'Letzte Ziffer löschen': 'Delete last digit',
    'Ruft den Echo-Test der App an: du hörst dich selbst': 'Calls the app\'s echo test: you hear yourself',
    'Letzte Festnetz-Anrufe': 'Recent landline calls',
    'Zurückrufen': 'Call back',
    'Noch keine Festnetz-Anrufe.': 'No landline calls yet.',
    'Im gewählten Kontakt war keine Rufnummer.': 'The chosen contact had no phone number.',
    'Kontakt konnte nicht übernommen werden.': 'The contact could not be taken over.',
    'Start': 'Start',
    'Protokolle ({0})': 'Transcripts ({0})',
    'Protokolle': 'Transcripts',
    'Anrufe': 'Calls',
    'Telefon': 'Phone',
    'Automationen': 'Automations',
    'Statistik': 'Statistics',
    'Einstellungen': 'Settings',
    'noch nicht ausgelöst': 'not triggered yet',
    'Zeitpunkt unbekannt': 'Time unknown',
    'Label': 'Label',
    'Event': 'Event',
    'Dienst': 'Action',
    'Entität': 'Entity',
    'Aktiv': 'Active',
    'Inaktiv': 'Inactive',
    'Deaktivieren': 'Disable',
    'Aktivieren': 'Enable',
    'Markierung entfernen': 'Remove marking',
    'Markieren': 'Mark',
    'Automationen werden geprüft …': 'Checking automations …',
    'Noch keine ChatAssistant-Automationen erkannt': 'No ChatAssistant automations found yet',
    'Bestehende Regeln werden über Label, Kategorie, HA-Beziehungen und exakte ChatAssistant-Trigger/Dienste gefunden.': 'Existing rules are found via label, category, HA relations and exact ChatAssistant triggers/actions.',
    'ChatAssistant-Automationen': 'ChatAssistant automations',
    'Aktualisieren': 'Refresh',
    'Nur für Administratoren. ChatAssistant führt keine Regeln selbst aus und verändert keine bestehenden Automationen automatisch.': 'Administrators only. ChatAssistant does not run rules itself and never changes existing automations automatically.',
    'Neue Automation starten': 'Start a new automation',
    'Der sichere Trigger wird vorbereitet; Bedingungen und Aktionen ergänzt du anschließend im nativen Home-Assistant-Editor.': 'The safe trigger is prepared; you add conditions and actions afterwards in the native Home Assistant editor.',
    'Türklingelprofil für neue Klingel-Automation': 'Doorbell profile for the new doorbell automation',
    'Alle Profile': 'All profiles',
    'Starternachrichten werden geladen …': 'Loading starters …',
    'Neu erstellte Automationen erhalten Label und Kategorie „ChatAssistant“.': 'Newly created automations get the label and category “ChatAssistant”.',
    'Alle ChatAssistant-Automationen in HA': 'All ChatAssistant automations in HA',
    'Automationen konnten nicht geladen werden: {0}': 'Automations could not be loaded: {0}',
    'Automationen konnten nicht geladen werden.': 'Automations could not be loaded.',
    'Unbekannter Automation-Schnellstart.': 'Unknown automation quick start.',
    'Von ChatAssistant vorbereitet. Bedingungen und Aktionen im Home-Assistant-Automation-Editor ergänzen.': 'Prepared by ChatAssistant. Add conditions and actions in the Home Assistant automation editor.',
    'Automation wurde erstellt, Label oder Kategorie konnten aber nicht gesetzt werden.': 'The automation was created, but the label or category could not be set.',
    'Automation wurde erstellt, konnte aber noch nicht eindeutig geladen werden.': 'The automation was created but could not be loaded clearly yet.',
    'Automation konnte nicht erstellt werden: {0}': 'The automation could not be created: {0}',
    'Automation konnte nicht erstellt werden.': 'The automation could not be created.',
    'Automation konnte nicht umgeschaltet werden.': 'The automation could not be switched.',
    'ChatAssistant-Markierung konnte nicht geändert werden.': 'The ChatAssistant marking could not be changed.',
    'Automation löschen?': 'Delete automation?',
    '„{0}“ wird endgültig aus Home Assistant gelöscht.': '“{0}” will be deleted from Home Assistant permanently.',
    'Automation gelöscht.': 'Automation deleted.',
    'Automation konnte nicht gelöscht werden: {0}': 'The automation could not be deleted: {0}',
    'Automation konnte nicht gelöscht werden.': 'The automation could not be deleted.',
    'Chat mit {0} – {1} neue Nachrichten': 'Chat with {0} – {1} new messages',
    'Chat mit {0} – 1 neue Nachricht': 'Chat with {0} – 1 new message',
    'Chat mit {0}': 'Chat with {0}',
    'Raum': 'Room',
    'Version passt nicht, Update nötig': 'Version does not match, update needed',
    'Im Raum und bereit': 'In the room and ready',
    'Vermittlung gestört': 'Relay disrupted',
    'Wartet auf den Partner …': 'Waiting for the partner …',
    'Sprachanruf an {0}': 'Voice call to {0}',
    'Videoanruf an {0}': 'Video call to {0}',
    'Als Freund speichern': 'Save as friend',
    '{0} als Freund speichern': 'Save {0} as a friend',
    'Laufende Hauskonferenz fortsetzen': 'Resume the running house conference',
    'Wieder beitreten': 'Rejoin',
    'Ohne HTTPS geöffnet: Der Browser sperrt Mikrofon und Kamera. Hier geht nur Zuhören und Zusehen.': 'Opened without HTTPS: the browser blocks microphone and camera. Only listening and watching work here.',
    'Rundruf': 'Broadcast',
    'Alle Stationen klingeln': 'All stations ring',
    'Stationen': 'Stations',
    'Noch keine weitere Station online.': 'No other station online yet.',
    'Öffne das Dashboard auf einem zweiten Gerät; es erscheint dann hier.': 'Open the dashboard on a second device; it then appears here.',
    'Stummgeschaltet': 'Muted',
    'Stummschaltung bearbeiten': 'Edit mute',
    'Kontakt stummschalten': 'Mute contact',
    'Stummschaltung für {0}': 'Mute for {0}',
    'Weniger': 'Less',
    'Aktionen': 'Actions',
    'Aktionen schließen': 'Close actions',
    '{0} für {1}': '{0} for {1}',
    'Freund einladen': 'Invite friend',
    'Bei deinem Freund klingelt es. Nimmt er an, ist er als Gast in dieser Konferenz dabei (höchstens drei Freunde).': 'It rings at your friend\'s. If they answer, they join this conference as a guest (at most three friends).',
    'Einladen': 'Invite',
    'deinen Freund': 'your friend',
    'Einladung an {0} ist raus.': 'Invitation to {0} is out.',
    'Die Einladung hat nicht geklappt.': 'The invitation did not work.',
    'Einladung zur Konferenz': 'Conference invitation',
    '{0} ({1}) lädt dich in die {2} ein. Du bist dann mit Kamera und Mikrofon dabei.': '{0} ({1}) invites you to the {2}. You join with camera and microphone.',
    'Beitreten': 'Join',
    'Tippe auf „Verbinden“': 'Tap “Connect”',
    'Verbinden': 'Connect',
    'Mit {0} verbinden': 'Connect with {0}',
    ' · gemeinsam': ' · shared',
    'Raum{0}': 'Room{0}',
    'Mehr': 'More',
    'Mehr zu {0}': 'More about {0}',
    'Unter diesem Namen steht der Raum-Partner bei deinen Freunden. Später reicht ein Tipp zum Verbinden.': 'This is the name the room partner gets in your friends list. Later one tap is enough to connect.',
    'Für wen?': 'For whom?',
    'Eigene Freunde siehst nur du, auf allen deinen Geräten. Gemeinsame Kontakte sehen alle im Haus.': 'Only you see your own friends, on all your devices. Shared contacts are visible to everyone in the home.',
    'Nur für mich': 'Only for me',
    'Gemeinsame Kontakte': 'Shared contacts',
    '{0} ist jetzt dein Freund.': '{0} is now your friend.',
    '8 Stunden stummschalten': 'Mute for 8 hours',
    '1 Woche stummschalten': 'Mute for 1 week',
    'Immer stummschalten': 'Always mute',
    'Stummschaltung aufheben': 'Unmute',
    'Kontakt „{0}“ stummschalten': 'Mute contact “{0}”',
    'Stummgeschaltete Kontakte zeigen 🔕 in der Liste und klingeln ohne Klingelton/Push-Ton für dein Konto.': 'Muted contacts show 🔕 in the list and ring without ringtone/push sound for your account.',
    'Stummschaltung aufgehoben.': 'Unmuted.',
    'Kontakt stummgeschaltet.': 'Contact muted.',
    'Stummschaltung konnte nicht gespeichert werden.': 'Mute could not be saved.',
    'Gemeinsam': 'Shared',
    'Nur ich': 'Only me',
    'Freunde': 'Friends',
    'Hinzufügen': 'Add',
    'Noch keine Freunde.': 'No friends yet.',
    'Lade jemanden mit einem eigenen Home Assistant und ChatAssistant ein. Danach reicht ein Tipp zum Anrufen.': 'Invite someone with their own Home Assistant and ChatAssistant. After that one tap is enough to call.',
    'Freund hinzufügen': 'Add friend',
    'Einer von euch erstellt einen Einladungscode, der andere gibt ihn ein. Der Code gilt 24 Stunden und nur einmal.': 'One of you creates an invitation code, the other enters it. The code is valid for 24 hours and only once.',
    'Einladungscode erstellen': 'Create invitation code',
    'Einladungscode eingeben': 'Enter invitation code',
    '\n\nEinmal-PIN (am besten getrennt mitteilen): {0}': '\n\nOne-time PIN (best shared separately): {0}',
    'Einladungscode': 'Invitation code',
    'Dein Freund scannt den QR-Code in seiner ChatAssistant-Karte (Freunde → Hinzufügen → „QR-Code scannen“), oder du schickst ihm den Code, z. B. per Messenger.': 'Your friend scans the QR code in their ChatAssistant card (Friends → Add → “Scan QR code”), or you send them the code, for example by messenger.',
    'Schick diesen Code deinem Freund (z. B. per Messenger). Er gibt ihn in seiner ChatAssistant-Karte unter Freunde → Hinzufügen → „Einladungscode eingeben“ ein.': 'Send this code to your friend (for example by messenger). They enter it in their ChatAssistant card under Friends → Add → “Enter invitation code”.',
    'Code kopieren': 'Copy code',
    'CAF2.… (oder CAF1.…)': 'CAF2.… (or CAF1.…)',
    'Einmal-PIN eingeben': 'Enter one-time PIN',
    'Dieser Einladungscode schützt die Verbindungsadresse. Gib den 6-stelligen PIN deines Freundes ein:': 'This invitation code protects the connection address. Enter your friend\'s 6-digit PIN:',
    'Freund speichern': 'Save friend',
    'Umbenennen': 'Rename',
    'In gemeinsame Kontakte verschieben': 'Move to shared contacts',
    'Online-Status für diesen Freund': 'Online status for this friend',
    '🔕 Stummschalten / Benachrichtigungen': '🔕 Mute / notifications',
    'Entfernen': 'Remove',
    'Gemeinsam nutzen?': 'Share with everyone?',
    '{0} sehen dann alle im Haus, und Anrufe klingeln überall. Zurück geht es nicht.': 'Everyone in the home then sees {0}, and calls ring everywhere. This cannot be undone.',
    'Verschieben': 'Move',
    'Sichtbarkeit für {0}': 'Visibility for {0}',
    'Lege fest, ob dieser Freund deinen Online-Status sehen darf.': 'Decide whether this friend may see your online status.',
    'Wie Haus-Einstellung (Standard)': 'Like the home setting (default)',
    '👻 Online-Status immer verbergen': '👻 Always hide online status',
    '🟢 Immer erlauben (außer bei global Unsichtbar)': '🟢 Always allow (except when invisible globally)',
    'Sichtbarkeit gespeichert.': 'Visibility saved.',
    '{0} wird aus deinen Freunden gelöscht. Der Raum-Code bleibt auf diesem Gerät, bis du den Raum verlässt.': '{0} is deleted from your friends. The room code stays on this device until you leave the room.',
    '{0} wird hier und beim anderen Home Assistant gelöscht. Für neue Anrufe braucht ihr wieder einen Einladungscode.': '{0} is deleted here and at the other Home Assistant. For new calls you need a new invitation code.',
    'Freund entfernen?': 'Remove friend?',
    'Zeile': 'line',
    'Zeilen': 'lines',
    'Protokoll {0} öffnen': 'Open transcript {0}',
    'In Brainstorm übernommen': 'Added to Brainstorm',
    'Protokoll herunterladen': 'Download transcript',
    'Protokoll löschen': 'Delete transcript',
    'Letztes Protokoll': 'Latest transcript',
    'Alle anzeigen': 'Show all',
    'Im Gespräch auf': 'During a call, tap',
    'tippen: Nach Zustimmung aller wird mitgeschrieben. Jedes Protokoll lässt sich hier ansehen, herunterladen (Text, Markdown, Untertitel) und vom KI-Assistenten auswerten.': '– once everyone agrees, the call is transcribed. Each transcript can be viewed here, downloaded (text, Markdown, subtitles) and analysed by the AI assistant.',
    'Protokolle durchsuchen …': 'Search transcripts …',
    'Protokolle durchsuchen': 'Search transcripts',
    'Lädt …': 'Loading …',
    'Nichts gefunden.': 'Nothing found.',
    'Noch keine Protokolle.': 'No transcripts yet.',
    'Anrufe im Haushalt': 'Calls in the home',
    'Deine Anrufe auf allen Geräten': 'Your calls on all devices',
    'Anrufe auf diesem Gerät': 'Calls on this device',
    'Noch keine Anrufe.': 'No calls yet.',
    'Schnellantwort': 'Quick reply',
    'Anderswo angenommen': 'Answered elsewhere',
    'Klicken für Großansicht': 'Click for full view',
    'Schnappschuss': 'Snapshot',
    'Gesprächsprotokoll öffnen': 'Open call transcript',
    'Protokoll{0}': 'Transcript{0}',
    'Großansicht öffnen': 'Open full view',
    'Eigenen Eintrag löschen (DSGVO Art. 17)': 'Delete own entry (GDPR Art. 17)',
    'Eigenen Eintrag löschen': 'Delete own entry',
    'KI-Zusammenfassung': 'AI summary',
    'Dieses Gerät': 'This device',
    'Name': 'Name',
    'Ändern': 'Change',
    'Präsenzstatus nach außen (Hub)': 'Presence to the outside (hub)',
    'An {0} – Anrufe erreichen dieses Gerät nicht': 'On {0} – calls do not reach this device',
    'Ausschalten': 'Turn off',
    'An {0} – Anrufe kommen ohne Ton an': 'On {0} – calls arrive without sound',
    'Aus – Anrufe klingeln, Echo sagt an, Push mit Ton': 'Off – calls ring, Echo announces, push with sound',
    'Mikrofon & Ton': 'Microphone & sound',
    'Klingeltöne, Echo- und Rauschunterdrückung, Mikrofontest': 'Ringtones, echo and noise suppression, microphone test',
    'Öffnen': 'Open',
    'Sprechen oder tippen, zwischen bis zu 3 Personen wechseln und als Protokoll speichern': 'Speak or type, switch between up to 3 people and save as a transcript',
    'Türklingel auf allen HA-Seiten': 'Doorbell on all HA pages',
    'Aktiv – das Vollbild-Overlay öffnet auch außerhalb von ChatAssistant': 'On – the full-screen overlay also opens outside ChatAssistant',
    'Aus – Overlay nur, solange ChatAssistant geöffnet ist': 'Off – overlay only while ChatAssistant is open',
    '🛡️ Datenschutz & Transparenz': '🛡️ Privacy & transparency',
    'Aktive Dienste, Speicherfristen & DSGVO-Datenexport': 'Active services, retention periods & GDPR data export',
    'Reiter „Statistik“': '“Statistics” tab',
    'Wird auf diesem Gerät angezeigt': 'Shown on this device',
    'Auf diesem Gerät ausgeblendet': 'Hidden on this device',
    'Ausblenden': 'Hide',
    'Anzeigen': 'Show',
    'Freunde & Remote': 'Friends & remote',
    'Raum-Code': 'Room code',
    'Anonym mit Freunden verbinden, ohne URL oder IP': 'Connect with friends anonymously, without URL or IP',
    'Verwalten': 'Manage',
    'Einrichten': 'Set up',
    'Prüfen': 'Check',
    'Kumpel über Home Assistant': 'Buddy via Home Assistant',
    'Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren': 'Settings → Devices & services → ChatAssistant → Configure',
    'Nabu Casa': 'Nabu Casa',
    'Tailscale': 'Tailscale',
    'Cloudflare-Tunnel': 'Cloudflare tunnel',
    'Eigene Adresse': 'Own address',
    'Im Heimnetz': 'In the home network',
    'selbst eingetragen': 'entered manually',
    'aus den Netzwerk-Einstellungen': 'from the network settings',
    'Adressen werden gesucht …': 'Looking for addresses …',
    'Keine Adresse gefunden': 'No address found',
    'Eigene Adressen unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Remote eintragen': 'Enter your own addresses under Settings → Devices & services → ChatAssistant → Configure → Remote',
    'Deine Adressen': 'Your addresses',
    'nur für dich sichtbar': 'only visible to you',
    'Adresse': 'Address',
    'Ohne Google STUN (nur Cloudflare & HA-TURN)': 'Without Google STUN (only Cloudflare & HA TURN)',
    'Nur lokales LAN & eigener TURN (kein öffentliches STUN)': 'Only local LAN & own TURN (no public STUN)',
    'Alle STUN/TURN-Server (inkl. Google STUN)': 'All STUN/TURN servers (incl. Google STUN)',
    'Unbegrenzt': 'Unlimited',
    '{0} Tage': '{0} days',
    'Datenschutz & Transparenz': 'Privacy & transparency',
    'Übersicht der aktiven Dienste, Löschfristen und DSGVO-Rechte auf dieser Home-Assistant-Instanz (ohne Klartext-URLs).': 'Overview of the active services, retention periods and GDPR rights on this Home Assistant instance (without plain-text URLs).',
    'Lädt Übersicht …': 'Loading overview …',
    'Speicherfristen & Automatik': 'Retention periods & automation',
    '• WebRTC ICE/STUN:': '• WebRTC ICE/STUN:',
    '• Präsenz (Hub / Abwesend):': '• Presence (hub / away):',
    '• Anrufbuch:': '• Call log:',
    '· Schnappschüsse:': '· Snapshots:',
    '· Protokolle:': '· Transcripts:',
    '• Auto-Schnappschuss:': '• Auto snapshot:',
    'An': 'On',
    '· Lesebestätigungen:': '· Read receipts:',
    'Aktive Verbindungen & Module': 'Active connections & modules',
    ' · {0} Kontakte (URLs verschlüsselt)': ' · {0} contacts (URLs encrypted)',
    'Meine Daten herunterladen (DSGVO Art. 15)': 'Download my data (GDPR Art. 15)',
    'Diagnose-Paket (anonymisiert) herunterladen': 'Download diagnostics package (anonymised)',
    'Lokale Gerätedaten (Browser) löschen': 'Delete local device data (browser)',
    'Administratoren können Speicherfristen & STUN/TURN unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Datenschutz anpassen.': 'Administrators can adjust retention periods & STUN/TURN under Settings → Devices & services → ChatAssistant → Configure → Privacy.',
    'DSGVO-Datenexport heruntergeladen.': 'GDPR data export downloaded.',
    'Export fehlgeschlagen.': 'Export failed.',
    'Anonymisiertes Diagnose-Paket heruntergeladen.': 'Anonymised diagnostics package downloaded.',
    'Diagnose-Export fehlgeschlagen.': 'Diagnostics export failed.',
    'Lokale Gerätedaten löschen?': 'Delete local device data?',
    'Entfernt gespeicherte Verlaufs-, Audio- und Gerätedaten aus diesem Browser (Home Assistant bleibt unberührt).': 'Removes stored history, audio and device data from this browser (Home Assistant is not affected).',
    'Lokale Browser-Daten gelöscht.': 'Local browser data deleted.',
    'Haushalt': 'Household',
    'Zeitraum': 'Period',
    'Noch keine Nachrichten gezählt.': 'No messages counted yet.',
    'Im gewählten Zeitraum gab es keine Anrufe.': 'There were no calls in the chosen period.',
    'Gesprächszeit': 'Talk time',
    'Gespräche': 'Calls',
    ' · {0} % angenommen': ' · {0} % answered',
    'Ø bis zur Annahme': 'Ø until answered',
    'Mit wem du sprichst': 'Who you talk to',
    ' · {0} verpasst': ' · {0} missed',
    'pro Tag': 'per day',
    'pro Monat': 'per month',
    'Gesprächszeit {0}': 'Talk time {0}',
    'Gesprächszeit im Verlauf': 'Talk time over time',
    'Wann telefoniert wird': 'When calls happen',
    'Gesprächszeit nach Wochentag und Uhrzeit': 'Talk time by weekday and time of day',
    '{0} {1}–{2} Uhr: {3}': '{0} {1}–{2} h: {3}',
    '{0} Uhr': '{0} h',
    'Video': 'Video',
    'Audio': 'Audio',
    'Konferenz': 'Conference',
    'Rundumruf': 'Broadcast',
    'Geräte': 'Devices',
    'Längstes Gespräch': 'Longest call',
    'Längste Serie': 'Longest streak',
    '{0} Tage am Stück telefoniert': '{0} days of calls in a row',
    'Größte Konferenz': 'Biggest conference',
    '{0} Teilnehmer': '{0} participants',
    ' für {0} Tage': ' for {0} days',
    'Gespeichert in Home Assistant{0}.': 'Stored in Home Assistant{0}.',
    'Nachrichten (alle Messenger)': 'Messages (all messengers)',
    'Im gewählten Zeitraum wurden keine Nachrichten gezählt. Gezählt wird ab dem Einschalten.': 'No messages were counted in the chosen period. Counting starts when it is turned on.',
    'Nachrichten{0}': 'Messages{0}',
    'Empfangen / gesendet': 'Received / sent',
    '{0} empfangen · {1} gesendet': '{0} received · {1} sent',
    'Lange nicht gesprochen': 'Not talked for a long time',
    'Protokoll löschen?': 'Delete transcript?',
    '„{0}“ wird für alle Geräte endgültig gelöscht.': '“{0}” will be deleted permanently for all devices.',
    'Löschen ging nicht (nur für Administratoren).': 'Deleting did not work (administrators only).',
    'Hauskonferenz aktiv · minimiert': 'House conference active · minimised',
    '{0} aktiv · minimiert': '{0} active · minimised',
    '{0} Stationen online': '{0} stations online',
    '1 Station online': '1 station online',
    'Station bereit': 'Station ready',
    'Ruhemodus': 'Quiet mode',
    'Lautlos · {0}': 'Silent · {0}',
    'Ruhemodus (DND) umschalten': 'Toggle do not disturb (DND)',
    'Zum Gespräch öffnen': 'Open for the call',
    'Schnellruf / Rundumruf': 'Quick call / broadcast',
    'Gegensprechanlage öffnen': 'Open intercom',
    'Nachricht an {0} …': 'Message to {0} …',
    'Freunde per Raum-Code': 'Friends via room code',
    'Die Verbindung wird anonym über den weltweiten WebRTC-Signaling-Broker (0.peerjs.com) vermittelt. Weder deine Nabu Casa URL noch deine IP-Adresse werden weitergegeben.': 'The connection is relayed anonymously via the worldwide WebRTC signalling broker (0.peerjs.com). Neither your Nabu Casa URL nor your IP address is shared.',
    'Geheimer Raum-Code:': 'Secret room code:',
    'z. B. kumpel-chat-2026': 'e.g. buddy-chat-2026',
    'Zufälligen Code generieren': 'Generate random code',
    'Name des Partners (Anzeige im Chat):': 'Partner\'s name (shown in the chat):',
    'z. B. Stefan (Büro)': 'e.g. Stefan (office)',
    'Deine Seite im Raum:': 'Your side in the room:',
    'Du: Seite': 'You: side',
    '· Kumpel: Seite': '· Buddy: side',
    'Tauschen': 'Swap',
    'Einladung kopieren': 'Copy invitation',
    'Speichern & Verbinden': 'Save & connect',
    'Raum verlassen & Trennen': 'Leave room & disconnect',
    'Mikrofon & Ton einstellen': 'Set up microphone & sound',
    'Wähle Mikrofon, Kamera, Lautsprecher und Klingeltöne für dieses Gerät, passe die Audioverarbeitung an und teste dein Mikrofon.': 'Choose microphone, camera, speaker and ringtones for this device, adjust audio processing and test your microphone.',
    'Gerätenamen zeigt der Browser erst nach der Freigabe: tippe auf „Vorschau“.': 'The browser shows device names only after access is granted: tap “Preview”.',
    'Testton': 'Test sound',
    'Klingeltöne auf diesem Gerät': 'Ringtones on this device',
    'Klingelton für Anrufe probehören': 'Preview the ringtone for calls',
    'Klingelton für Festnetz probehören': 'Preview the ringtone for the landline',
    'Eigene Töne': 'Own sounds',
    'für alle Geräte in diesem Home Assistant': 'for all devices in this Home Assistant',
    'Ton hochladen': 'Upload sound',
    'MP3, M4A, WAV, OGG oder FLAC, höchstens 3 MB.': 'MP3, M4A, WAV, OGG or FLAC, at most 3 MB.',
    'Akustische Echounterdrückung (AEC)': 'Acoustic echo cancellation (AEC)',
    'Verhindert Rückkopplungen bei Lautsprechern': 'Prevents feedback with speakers',
    'Rauschunterdrückung (Noise Suppression)': 'Noise suppression',
    'Filtert Hintergrund- und Lüftergeräusche': 'Filters background and fan noise',
    'Automatische Pegelanpassung (AGC)': 'Automatic gain control (AGC)',
    'Hält die Lautstärke von leisen und lauten Stimmen konstant': 'Keeps the volume of quiet and loud voices steady',
    '4-Sekunden-Echoprobe (Loopback)': '4-second echo test (loopback)',
    'Nimmt 4s Sprache auf und spielt sie dir sofort vor, um Klang & Lautstärke zu prüfen.': 'Records 4 s of speech and plays it back right away so you can check sound & volume.',
    'Mikrofontest starten': 'Start microphone test',
    'Einstellungen speichern & Schließen': 'Save settings & close',
    'Besucher-Schnappschuss': 'Visitor snapshot',
    '⬇️ Speichern': '⬇️ Save',
    'Anruf-Eintrag löschen?': 'Delete call entry?',
    'Dein eigener Eintrag wird dauerhaft aus dem Home-Assistant-Anrufbuch entfernt (DSGVO Art. 17).': 'Your own entry is removed permanently from the Home Assistant call log (GDPR Art. 17).',
    'Eintrag gelöscht.': 'Entry deleted.',
    'Eintrag konnte nicht gelöscht werden.': 'Entry could not be deleted.',
    'Schnappschuss löschen?': 'Delete snapshot?',
    'Das Bild wird endgültig entfernt.': 'The image will be removed permanently.',
    '{0} ist online und erreichbar.': '{0} is online and reachable.',
    '{0} ist gerade nicht erreichbar.': '{0} is not reachable right now.',
    'Die Verbindung konnte nicht geprüft werden.': 'The connection could not be checked.',
    'Hallo! Lass uns privat über Home Assistant ChatAssistant telefonieren.\nRaum-Code: {0}\n(Ich bin Seite {1}, bitte stelle bei dir Seite {2} ein.)': 'Hi! Let\'s talk privately via Home Assistant ChatAssistant.\nRoom code: {0}\n(I am side {1}, please choose side {2} on your end.)',
    'Einladung': 'Invitation',
    'Kurzer Raum-Code: Fremde könnten ihn erraten. Mit „Neu“ entsteht ein sicherer Code.': 'Short room code: strangers could guess it. “New” creates a secure code.',
    'Türklingel-Overlay ist jetzt auf allen Home-Assistant-Seiten aktiv.': 'The doorbell overlay is now active on all Home Assistant pages.',
    'Türklingel-Overlay ist wieder nur in ChatAssistant aktiv.': 'The doorbell overlay is active only in ChatAssistant again.',
    'Aufnahme läuft … bitte sprechen ({0} s)': 'Recording … please speak ({0} s)',
    'Deine Stimme wird abgespielt …': 'Playing back your voice …',
    'Test fertig. Klang alles sauber?': 'Test finished. Did everything sound clean?',
    'Fehler: {0}': 'Error: {0}',
    'Raum verlassen?': 'Leave room?',
    'Du kannst später über den Einladungslink wieder beitreten.': 'You can join again later via the invitation link.',
    'Verlassen': 'Leave',
    'Stationen)': 'stations)',
    'Haustür entriegelt! ✓': 'Front door unlocked! ✓',
    'Schnappschuss archiviert! ✓': 'Snapshot archived! ✓',
    'Schnappschuss aufnehmen & archivieren': 'Take & archive snapshot',
    'Freund in die Konferenz einladen': 'Invite a friend to the conference',
    'Alle anderen stummschalten': 'Mute everyone else',
    'Alle anderen Teilnehmer stummschalten': 'Mute all other participants',
    'Haustür öffnen': 'Open front door',
    'Konferenz verlassen': 'Leave conference',
    'Konferenz-Chat & Medien': 'Conference chat & media',
    'Nachricht an alle …': 'Message to everyone …',
    '(Raum-P2P)': '(room P2P)',
    'Chat & Medien · E2EE': 'Chat & media · E2EE',
    'Andere': 'Other',
    '{0} Teilnehmer stummgeschaltet.': '{0} participants muted.',
    'Stummschalten fehlgeschlagen.': 'Muting failed.',
    'Der Raum-Partner': 'The room partner',
    ' Anrufe gehen erst nach dem Neuladen wieder.': ' Calls only work again after reloading.',
    'Installiert ist v{0}, diese Seite zeigt noch v{1}.{2}': 'v{0} is installed, this page still shows v{1}.{2}',
    'Diese Seite hat schon v{0}, Home Assistant läuft noch mit v{1}. Nach dem nächsten Neustart passt es.': 'This page already has v{0}, Home Assistant still runs v{1}. It matches after the next restart.',
    'Neu laden': 'Reload',
    'Unsichtbar': 'Invisible',
    'Bitte nicht stören aktiv': 'Do not disturb active',
    'Abwesend': 'Away',
    'Klingelt gerade': 'Ringing right now',
    'In der Hauskonferenz': 'In the house conference',
    'Im Gespräch': 'On a call',
    'Nicht erreichbar': 'Not reachable',
    'Bereit · lautlos': 'Ready · silent',
    'Remote Online': 'Remote online',
    'Telegram': 'Telegram',
    'Signal': 'Signal',
    'Matrix': 'Matrix',
    'Discord': 'Discord',
    'Am Handy: Signal → Einstellungen → Gekoppelte Geräte → ➕, dann diesen Code scannen.': 'On the phone: Signal → Settings → Linked devices → ➕, then scan this code.',
    'Heute': 'Today',
    'Gestern': 'Yesterday',
    'Woche': 'Week',
    'Monat': 'Month',
    'Jahr': 'Year',
    'Gesamt': 'Total',
    'heute {0}': 'today {0}',
    'morgen {0}': 'tomorrow {0}',
    '📎 Datei': '📎 File',
    '📎 Anhang': '📎 Attachment',
    'Keine Fotos oder Videos': 'No photos or videos',
    'Dokumente': 'Documents',
    'Keine Dokumente': 'No documents',
    'Links': 'Links',
    'Keine Links': 'No links',
    'Älter': 'Older',
    'Dieser Monat': 'This month',
    'Sprachnachricht': 'Voice message',
    'Dokument': 'Document',
    'Sticker': 'Sticker',
    'Anhang': 'Attachment',
    '{0} … lange Nachricht, einzeln anhören.': '{0} … long message, listen to it on its own.',
    'Keine Sprachausgabe (TTS) in Home Assistant eingerichtet.': 'No text-to-speech (TTS) set up in Home Assistant.',
    'Vorlesen ging nicht.': 'Reading aloud did not work.',
    'Chats sind nur für Administratoren sichtbar.': 'Chats are only visible to administrators.',
    'Messenger nicht erreichbar.': 'Messenger not reachable.',
    'Fehler': 'Error',
    '{0} ungelesene Chats.': '{0} unread chats.',
    'Ungelesene Chats': 'Unread chats',
    'eine neue Nachricht': 'one new message',
    '{0} neue Nachrichten': '{0} new messages',
    'Das waren alle ungelesenen Nachrichten.': 'Those were all unread messages.',
    'Nachricht kopiert.': 'Message copied.',
    'Kopieren ging nicht.': 'Copying did not work.',
    'Vorlesen auf': 'Read aloud on',
    'Wird auf {0} vorgelesen.': 'Reading aloud on {0}.',
    'Vorlesen auf {0} ging nicht: {1}': 'Reading aloud on {0} did not work: {1}',
    'Vorlesen ging nicht: {0}': 'Reading aloud did not work: {0}',
    'Pause': 'Pause',
    'Nachrichten konnten nicht geladen werden: {0}': 'Messages could not be loaded: {0}',
    'Die Bildunterschrift ist zu lang: {0} von höchstens {1} Zeichen.': 'The caption is too long: {0} of at most {1} characters.',
    'Die Nachricht ist zu lang: {0} von höchstens {1} Zeichen. Teile sie bitte auf.': 'The message is too long: {0} of at most {1} characters. Please split it up.',
    'Senden fehlgeschlagen: {0}': 'Sending failed: {0}',
    'Die Datei ist zu groß (höchstens 15 MB).': 'The file is too large (at most 15 MB).',
    'Sprachnachricht wird gesendet …': 'Sending voice message …',
    'Antwort': 'Reply',
    '{0} · Text wird als Bildunterschrift gesendet': '{0} · text is sent as the caption',
    'Anhang entfernen': 'Remove attachment',
    '1 geplante Nachricht': '1 scheduled message',
    '{0} geplante Nachrichten': '{0} scheduled messages',
    '{0} nicht gesendet': '{0} not sent',
    ' · nächste {0}': ' · next {0}',
    'Nicht gesendet{0} · ': 'Not sent{0} · ',
    'Jetzt senden': 'Send now',
    'Geplante Nachricht löschen': 'Delete scheduled message',
    'In 1 Std.': 'In 1 hr',
    'Heute 07:00': 'Today 07:00',
    'Heute 18:00': 'Today 18:00',
    'Morgen 07:00': 'Tomorrow 07:00',
    'Morgen 09:00': 'Tomorrow 09:00',
    'Später senden': 'Send later',
    'Datum und Uhrzeit': 'Date and time',
    'Planen': 'Schedule',
    'Bitte Datum und Uhrzeit wählen.': 'Please choose a date and time.',
    'Der Zeitpunkt liegt in der Vergangenheit.': 'That time is in the past.',
    'Die Nachricht ist zu lang: {0} von höchstens {1} Zeichen.': 'The message is too long: {0} of at most {1} characters.',
    'Geplant: {0}': 'Scheduled: {0}',
    'Planen fehlgeschlagen: {0}': 'Scheduling failed: {0}',
    'Das hat nicht geklappt: {0}': 'That did not work: {0}',
    'Aufnehmen wird von diesem Browser nicht unterstützt.': 'Recording is not supported by this browser.',
    'Kein Zugriff auf das Mikrofon (Freigabe im Browser/der App erlauben).': 'No access to the microphone (allow it in the browser/app).',
    'Aufnahme konnte nicht gestartet werden.': 'Recording could not be started.',
    '{0} nicht verfügbar (zu groß oder nur am Handy)': '{0} not available (too large or only on the phone)',
    'Konnte nicht geladen werden.': 'Could not be loaded.',
    'Datei konnte nicht geladen werden.': 'File could not be loaded.',
    'Konnte nicht geladen werden: {0}': 'Could not be loaded: {0}',
    'Nochmal versuchen': 'Try again',
    '{0} in diesem Chat.': '{0} in this chat.',
    'Ältere laden': 'Load older',
    'Weiter suchen ({0} Nachrichten durchsucht)': 'Keep searching ({0} messages searched)',
    'Video vom {0}': 'Video from {0}',
    'Foto vom {0}': 'Photo from {0}',
    'Datei': 'File',
    'Im Chat zeigen': 'Show in chat',
    'Nicht verfügbar (zu groß oder nur am Handy)': 'Not available (too large or only on the phone)',
    'Bitte mindestens 2 Zeichen eingeben.': 'Please enter at least 2 characters.',
    'Suche läuft …': 'Searching …',
    'Suche fehlgeschlagen: {0}': 'Search failed: {0}',
    'Nichts gefunden für „{0}“.': 'Nothing found for “{0}”.',
    'SQLite-Archiv: durchsucht den importierten Chatverlauf.': 'SQLite archive: searches the imported chat history.',
    'WhatsApp: durchsucht die letzten 1000 Nachrichten sowie gespeichertes SQLite-Archiv.': 'WhatsApp: searches the last 1000 messages and the saved SQLite archive.',
    'Signal: durchsucht den hier gespeicherten Verlauf.': 'Signal: searches the history stored here.',
    'Matrix: Suche auf dem Server &amp; SQLite-Archiv; verschlüsselte Räume lassen sich nicht auf dem Server durchsuchen.': 'Matrix: search on the server &amp; SQLite archive; encrypted rooms cannot be searched on the server.',
    'Discord: durchsucht die letzten 1000 Nachrichten &amp; SQLite-Archiv.': 'Discord: searches the last 1000 messages &amp; SQLite archive.',
    '{0} Treffer': '{0} results',
    'Die Nachricht konnte nicht geladen werden.': 'The message could not be loaded.',
    'Die zitierte Nachricht ist nicht mehr geladen.': 'The quoted message is no longer loaded.',
    '📷 Foto nicht verfügbar': '📷 Photo not available',
    'Kein Messenger aktiv. Einschalten unter Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren.': 'No messenger active. Turn one on under Settings → Devices & services → ChatAssistant → Configure.',
    '{0} verbindet …': '{0} connecting …',
    '{0}: Die Nummer ist noch nicht registriert – bitte in den ChatAssistant-Optionen registrieren oder koppeln.': '{0}: the number is not registered yet – please register or link it in the ChatAssistant options.',
    '{0}: bitte in den ChatAssistant-Optionen anmelden.': '{0}: please sign in in the ChatAssistant options.',
    '{0} koppeln': 'Link {0}',
    'Am Handy: {0} → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen, dann diesen Code scannen.': 'On the phone: {0} → Settings → Linked devices → Link a device, then scan this code.',
    'QR-Code wird geladen …': 'Loading QR code …',
    '{0}: Verbindung fehlgeschlagen ({1}).': '{0}: connection failed ({1}).',
    'Chats konnten nicht geladen werden ({0}).': 'Chats could not be loaded ({0}).',
    ' Die anderen Messenger sind unten zu sehen.': ' The other messengers are shown below.',
    '{0}: Chats konnten gerade nicht geladen werden ({1}).{2}': '{0}: chats could not be loaded right now ({1}).{2}',
    'Nächster Chat': 'Next chat',
    'Vorlesen beenden': 'Stop reading aloud',
    'Chats durchsuchen': 'Search chats',
    'Neuer Chat': 'New chat',
    'Ungelesene vorlesen': 'Read unread aloud',
    'Nachrichtenarchiv &amp; WhatsApp-Import': 'Message archive &amp; WhatsApp import',
    'Nachrichtenarchiv': 'Message archive',
    'Im Chat suchen – Enter': 'Search in chat – Enter',
    'Im Chat suchen': 'Search in chat',
    'Suche schließen': 'Close search',
    'Neueste': 'Newest',
    'Aufnahme verwerfen': 'Discard recording',
    'Sprachnachricht senden': 'Send voice message',
    'Foto, Video oder Datei senden': 'Send photo, video or file',
    'Anhang senden': 'Send attachment',
    'Medien, Links und Dokumente': 'Media, links and documents',
    'Zurück zum Chat': 'Back to the chat',
    'Vorheriges': 'Previous',
    'Nächstes': 'Next',
    'Nachrichtenarchiv (SQLite)': 'Message archive (SQLite)',
    'Lade Archiv-Status …': 'Loading archive status …',
    'Archiv durchsuchen': 'Search archive',
    'Im gesamten Archiv suchen (mind. 2 Zeichen)': 'Search the whole archive (at least 2 characters)',
    'Im Archiv suchen': 'Search in the archive',
    'Suchen': 'Search',
    'WhatsApp-Export importieren (.txt / .zip)': 'Import WhatsApp export (.txt / .zip)',
    'Importiert einen aus WhatsApp exportierten Chat („Chat exportieren → Ohne Medien“) dauerhaft in das lokale SQLite-Archiv.': 'Imports a chat exported from WhatsApp (“Export chat → Without media”) permanently into the local SQLite archive.',
    'Chat-Name (optional, sonst Dateiname)': 'Chat name (optional, otherwise the file name)',
    'Chat-Name für Import': 'Chat name for the import',
    'WhatsApp-Exportdatei wählen': 'Choose WhatsApp export file',
    'Importieren': 'Import',
    'Lade …': 'Loading …',
    'Über welchen Messenger?': 'Via which messenger?',
    'Neuer {0}-Chat': 'New {0} chat',
    'Benutzer-ID (Discord: Entwicklermodus an, Rechtsklick auf die Person → „ID kopieren“). Die Person muss einen Server mit dem Bot teilen.': 'User ID (Discord: turn developer mode on, right-click the person → “Copy ID”). The person must share a server with the bot.',
    'Telefonnummer mit Ländervorwahl': 'Phone number with country code',
    'Chat starten': 'Start chat',
    'Chat konnte nicht gestartet werden: {0}': 'Chat could not be started: {0}',
    'Kein Chat gefunden.': 'No chat found.',
    'Noch keine Chats.': 'No chats yet.',
    '{0} vorlesen': 'Read {0} aloud',
    'Archiv (nur Lesen)': 'Archive (read only)',
    'Gruppe': 'Group',
    'Kanal': 'Channel',
    'Chat stummschalten': 'Mute chat',
    '{0} Tage Aufbewahrung': '{0} days retention',
    'Live-Archivierung aktiv ({0})': 'Live archiving active ({0})',
    'Live-Archivierung aus (in Integration → Datenschutz aktivierbar)': 'Live archiving off (can be turned on in integration → Privacy)',
    'Nachrichten in': 'Messages in',
    'Noch keine archivierten oder importierten Nachrichten.': 'No archived or imported messages yet.',
    'Adminrechte erforderlich': 'Admin rights required',
    'Archiv-Status nicht verfügbar: {0}': 'Archive status not available: {0}',
    'Suche …': 'Search …',
    'Keine Treffer im Archiv für „{0}“.': 'No results in the archive for “{0}”.',
    'Archiv-Suche fehlgeschlagen: {0}': 'Archive search failed: {0}',
    'Bitte zuerst eine .txt- oder .zip-Exportdatei auswählen.': 'Please choose a .txt or .zip export file first.',
    'Datei konnte nicht gelesen werden': 'File could not be read',
    'Importiert: {0} neu, {1} bereits vorhanden.': 'Imported: {0} new, {1} already there.',
    'WhatsApp-Import fehlgeschlagen: {0}': 'WhatsApp import failed: {0}',
    'Chat „{0}“ stummschalten': 'Mute chat “{0}”',
    'Wähle links einen Chat aus.': 'Choose a chat on the left.',
    'Antwort auf': 'Reply to',
    'Noch keine Nachrichten.': 'No messages yet.',
    'Automatisch abgeschrieben': 'Transcribed automatically',
    'Keine Sprache erkannt': 'No speech detected',
    'Wird abgeschrieben …': 'Transcribing …',
    'Abschreiben nicht möglich': 'Transcribing not possible',
    'Modulare E2EE Video- & Sprach-Gegensprechanlage mit beidseitiger Bestätigung, Live-Transkription und Chat.': 'Modular E2EE video & voice intercom with mutual consent, live transcription and chat.',
    // G3 ring card
    'Profilbild beim Anruf': 'Profile picture on calls',
    'An – das Bild der HA-Person des Anrufers, sonst Initialen': 'On – the caller\'s HA person picture, otherwise initials',
    'Aus – immer Initialen': 'Off – always initials',
    'Eingehender Anruf': 'Incoming call',
    'Festnetz · {0}': 'Landline · {0}',
    'Video-Anruf über den Raum': 'Video call via the room',
    'Anruf über den Raum': 'Call via the room',
    'Video-Anruf': 'Video call',
    'Ich rufe gleich zurück.': 'I will call you back shortly.',
    'Bin gerade beschäftigt.': 'I am busy right now.',
    'Schreib mir bitte.': 'Please send me a message.',
    'klingelt …': 'ringing …',
    'Verkleinern (Esc)': 'Minimise (Esc)',
    'Verkleinern': 'Minimise',
    'Anruf auf anderen Seiten': 'Calls on other pages',
    'Vollbild – der Anruf deckt die Seite ab, bis du reagierst': 'Full screen – the call covers the page until you respond',
    'Kleine Karte oben rechts – die Seite bleibt bedienbar': 'Small card top right – the page stays usable',
    'Kleine Karte': 'Small card',
    'Vollbild': 'Full screen',
  };
}
