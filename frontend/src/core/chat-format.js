import { CA_EMOJI_RE } from './constants.js';
import { caT } from './i18n.js';

export function caVisitNames() {
  return {
    unknown: caT('Unbekannt'), appointment: caT('Termin/Physio'),
    parcel: caT('Paket'), shopping: caT('Einkaufsdienst'), private: caT('Privatbesuch'),
  };
}

export function caChatMid() {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  return [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Only the chat extras the card understands, cleaned (they come from the partner). */
export function caCleanChatExtra(raw) {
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
export const CA_EDIT_WINDOW_MS = 15 * 60 * 1000;
export const CA_UNSEND_WINDOW_MS = 24 * 60 * 60 * 1000;

const CA_REPLY_PREVIEW = 140;
export const CA_LONG_PRESS_MS = 450;

/** Short text of a message for quotes and the info dialog. */
export function caMessagePreview(m) {
  if (!m) return '';
  if (m.deleted) return caT('Nachricht gelöscht');
  if (m.text) return String(m.text).replace(/\s+/g, ' ').slice(0, CA_REPLY_PREVIEW);
  if (m.image) return caT('📷 Foto');
  if (m.media) return m.media.kind === 'video' ? '🎬 Video' : (m.media.kind === 'voice' ? caT('🎤 Sprachnachricht') : '🎵 Audio');
  return '';
}

/** Copy text; falls back to a hidden textarea where the Clipboard API is blocked (http, old WebViews). */
export async function caCopyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (_err) { /* fall back below */ }
  let focused = document.activeElement;
  while (focused?.shadowRoot?.activeElement) focused = focused.shadowRoot.activeElement;
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (_err) { ok = false; }
  area.remove();
  focused?.focus({ preventScroll: true });
  return ok;
}

export function caDownload(href, name) {
  const a = document.createElement('a');
  a.href = href;
  a.download = name;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

