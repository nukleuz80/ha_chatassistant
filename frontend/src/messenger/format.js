import { caEscape } from '../core/escape.js';
import { caFmt, caK, caT, caTable } from '../core/i18n.js';
import { caMsgDayLabel } from '../core/statistics.js';

// The chat list asks for the same times on every message; they only change
// with the day (D9)
const caMsgTimeCache = { day: '', map: new Map() };
export function caMsgTime(iso, withDate) {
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

export function caMsgSafeUrl(url) {
  return /^(https?:\/\/|mailto:)/i.test(String(url || '')) ? String(url) : '';
}

export function caMsgLinkify(text) {
  // Plain URLs in text; trailing punctuation stays outside the link
  return String(text || '').split(/(https?:\/\/[^\s<>"]+)/g).map((part, i) => {
    if (i % 2 === 0) return caEscape(part).replace(/\n/g, '<br>');
    const match = part.match(/^(.*?)([.,;:!?)\]}'"»]*)$/);
    const url = match[1] || part;
    const tail = match[1] ? match[2] : '';
    return `<a href="${caEscape(url)}" target="_blank" rel="noopener noreferrer">${caEscape(url)}</a>${caEscape(tail)}`;
  }).join('');
}

export function caMsgFirstHttpUrl(text) {
  for (const [match] of String(text || '').matchAll(/https?:\/\/[^\s<>"“”„‘’]+/gi)) {
    const url = match.replace(/[.,;:!?)\]}'"»]+$/, '');
    try { new URL(url); } catch (err) { continue; }
    return url;
  }
  return '';
}

export function caMsgFormatText(text, links) {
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

export function caMsgSize(bytes) {
  const n = Number(bytes) || 0;
  if (!n) return '';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / 1024 / 1024).toFixed(1).replace('.', ',')} MB`;
}

export function caMsgHighlight(text, query) {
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

export function caMsgSearchSnippet(snippet, query) {
  const text = snippet?.text || '';
  if (!snippet?.matches?.length) return caMsgHighlight(text, query);
  // The backend counts Unicode code points, while String.slice counts UTF-16 units.
  const chars = Array.from(text);
  let html = '';
  let offset = 0;
  for (const { start, end } of snippet.matches) {
    if (start < offset || end <= start || end > chars.length) continue;
    html += caEscape(chars.slice(offset, start).join(''));
    html += `<mark>${caEscape(chars.slice(start, end).join(''))}</mark>`;
    offset = end;
  }
  return html + caEscape(chars.slice(offset).join(''));
}

export function caLocationUrl(loc) {
  if (!loc || !Number.isFinite(Number(loc.lat)) || !Number.isFinite(Number(loc.lon))) return '';
  return `https://www.openstreetmap.org/?mlat=${encodeURIComponent(String(loc.lat))}&mlon=${encodeURIComponent(String(loc.lon))}`;
}

export function caMentionQuery(text, cursor) {
  const value = String(text || '');
  const pos = Math.max(0, Math.min(Number(cursor) || 0, value.length));
  const before = value.slice(0, pos);
  const at = before.lastIndexOf('@');
  if (at < 0) return null;
  if (at > 0 && !/\s/.test(before[at - 1])) return null;
  const query = before.slice(at + 1);
  if (/[\s\n]/.test(query)) return null;
  return { start: at, end: pos, query };
}

export function caMentionInsert(text, range, participant) {
  const value = String(text || '');
  const label = `@${String(participant.name || participant.id || '').trim()}`;
  const head = value.slice(0, range.start);
  const tail = value.slice(range.end);
  const nextText = `${head}${label} ${tail}`;
  return {
    text: nextText,
    cursor: range.start + label.length + 1,
    mention: {
      id: String(participant.id),
      name: String(participant.name || participant.id || ''),
      offset: range.start,
      length: label.length,
    },
  };
}

export function caFilterChats(chats, filterKind, nameQuery) {
  const list = Array.isArray(chats) ? chats : [];
  const kind = filterKind || 'all';
  const q = String(nameQuery || '').trim().toLowerCase();
  return list.filter((c) => {
    if (!c) return false;
    if (kind === 'unread' && !(c.unread > 0)) return false;
    if ((kind === 'group' || kind === 'channel') && c.kind !== kind) return false;
    if (kind === 'pinned' && !c.pinned) return false;
    if (q && !(c.name || '').toLowerCase().includes(q)) return false;
    return true;
  });
}

export function caDraftPrune(storeMap, nowMs = Date.now(), maxAgeMs = 30 * 86400 * 1000) {
  const out = {};
  if (!storeMap || typeof storeMap !== 'object') return out;
  for (const [k, v] of Object.entries(storeMap)) {
    if (v && typeof v.text === 'string' && v.text && typeof v.ts === 'number' && (nowMs - v.ts) <= maxAgeMs) {
      out[k] = { text: v.text, ts: v.ts };
    }
  }
  return out;
}

export function caInsertAtCursor(text, start, end, insertion) {
  const value = String(text || '');
  const s = Math.max(0, Math.min(Number(start) || 0, value.length));
  const e = Math.max(s, Math.min(Number(end) || s, value.length));
  const ins = String(insertion || '');
  return { text: value.slice(0, s) + ins + value.slice(e), cursor: s + ins.length };
}

export const CA_EMOJI_CATALOG = [
  { cat: 'smileys', label: '😀', items: ['😀', '😁', '😂', '🤣', '😊', '😍', '😘', '😎', '🤔', '😅', '😉', '🙃', '😮', '😢', '😭', '😡', '🥳', '😴', '🤗', '🙈'] },
  { cat: 'gestures', label: '👍', items: ['👍', '👎', '👏', '🙏', '💪', '👋', '🤝', '✌️', '👌', '🤞', '🫶', '🙌'] },
  { cat: 'hearts', label: '❤️', items: ['❤️', '🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '💕', '💖', '🔥', '⭐'] },
  { cat: 'life', label: '🏠', items: ['🏠', '🚗', '☕', '🍕', '🍺', '🎂', '🎁', '🎉', '⚽', '🐶', '🐱', '📷'] },
  { cat: 'nature', label: '☀️', items: ['☀️', '🌧️', '❄️', '🌈', '🌸', '🌲', '🎄', '✅', '❌', '❓', '💤', '📍'] },
];

export function caMsgFormatMentions(text, links, mentions) {
  const value = String(text || '');
  const base = caMsgFormatText(value, links);
  const list = Array.isArray(mentions) ? mentions : [];
  if (!list.length) return base;
  const ranges = list
    .filter((m) => m && Number.isInteger(m.offset) && Number.isInteger(m.length) && m.offset >= 0 && m.length > 0 && m.offset + m.length <= value.length)
    .sort((a, b) => a.offset - b.offset);
  if (ranges.length && (!Array.isArray(links) || !links.length)) {
    let html = '';
    let pos = 0;
    for (const m of ranges) {
      if (m.offset < pos) continue;
      html += caMsgLinkify(value.slice(pos, m.offset));
      html += `<span class="mention${m.me ? ' me' : ''}">${caEscape(value.slice(m.offset, m.offset + m.length))}</span>`;
      pos = m.offset + m.length;
    }
    return html + caMsgLinkify(value.slice(pos));
  }
  return base;
}

export const CA_MSG_MEDIA_LABELS = caTable({ photo: caK('📷 Foto'), sticker: '🙂 Sticker', voice: caK('🎤 Sprachnachricht'), video: '🎬 Video', audio: '🎵 Audio', document: caK('📎 Datei'), other: caK('📎 Anhang') });
export const CA_MSG_UPLOAD_MAX = 15 * 1024 * 1024;
export const CA_MSG_REC_MAX_MS = 5 * 60 * 1000;
// Same limits as the server (websocket_messenger MAX_TEXT, views _MAX_CAPTION)
export const CA_MSG_TEXT_MAX = 4096;
export const CA_MSG_CAPTION_MAX = 1024;
// The poll endpoints predate capability advertising for these modules.
export const CA_MSG_POLL_MODULES = ['telegram', 'whatsapp', 'matrix', 'discord'];

export function caMsgInitials(name) {
  // "Anrufer-A (Jan)" → "AN": the user in brackets and signs are no initials
  const clean = String(name || '').replace(/\([^)]*\)/g, ' ');
  const parts = clean.split(/\s+/).map((p) => p.replace(/[^\p{L}\p{N}]/gu, '')).filter(Boolean);
  if (!parts.length) return '?';
  const letters = parts.length > 1 ? parts[0][0] + parts[1][0] : parts[0].slice(0, 2);
  return letters.toUpperCase();
}

export function caMsgAvatarColor(name) {
  let hash = 0;
  for (const ch of String(name || '')) hash = (hash * 31 + ch.codePointAt(0)) | 0;
  // oklch keeps every hue equally dark, so white initials stay readable (D10)
  return `oklch(50% 0.13 ${Math.abs(hash) % 360})`;
}

// ---- chat media view: "Medien, Links und Dokumente" like WhatsApp (v2.21.0)
export const CA_GALLERY_TABS = caTable([
  { kind: 'media', label: caK('Medien'), empty: caK('Keine Fotos oder Videos') },
  { kind: 'docs', label: caK('Dokumente'), empty: caK('Keine Dokumente') },
  { kind: 'links', label: caK('Links'), empty: caK('Keine Links') },
]);

export const CA_GLOBAL_SEARCH_TABS = caTable([
  { kind: 'text', label: caK('Nachrichten') },
  { kind: 'media', label: caK('Medien') },
  { kind: 'link', label: caK('Links') },
  { kind: 'document', label: caK('Dokumente') },
]);

export function caMsgTabsHtml(tabs, panelId) {
  return tabs.map(({ kind, label }) => `<button type="button" role="tab" class="g-tab" id="${panelId}-${kind}"
    data-kind="${kind}" aria-controls="${panelId}" aria-selected="false" tabindex="-1">${caEscape(label)}</button>`).join('');
}

export function caMsgSelectTab(container, kind) {
  for (const tab of container.querySelectorAll('.g-tab')) {
    const active = tab.dataset.kind === kind;
    tab.tabIndex = active ? 0 : -1;
    tab.setAttribute('aria-selected', String(active));
    if (active) container.querySelector('[role="tabpanel"]').setAttribute('aria-labelledby', tab.id);
  }
}

export function caMsgTabKey(event) {
  const tab = event.target.closest('.g-tab');
  if (!tab) return false;
  const tabs = Array.from(tab.parentElement.querySelectorAll('.g-tab:not([hidden])'));
  const index = tabs.indexOf(tab);
  const next = {
    ArrowLeft: (index + tabs.length - 1) % tabs.length,
    ArrowRight: (index + 1) % tabs.length,
    Home: 0,
    End: tabs.length - 1,
  }[event.key];
  if (next === undefined) return false;
  event.preventDefault();
  tabs[next].focus();
  tabs[next].click();
  return true;
}

/** Month heading for the media view: "Dieser Monat", "November", "Dezember 2025". */
export function caMsgMonthLabel(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return caT('Älter');
  const now = new Date();
  if (d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth()) return caT('Dieser Monat');
  return caFmt({ month: 'long', year: d.getFullYear() === now.getFullYear() ? undefined : 'numeric' }).format(d);
}

/** All safe links of a message: preview, text entities and plain URLs, without doubles. */
export function caMsgLinksOf(m) {
  const urls = [];
  const add = (u) => { const url = caMsgSafeUrl(u); if (url && /^https?:/i.test(url) && !urls.includes(url)) urls.push(url); };
  if (m && m.link) add(m.link.url);
  (Array.isArray(m && m.links) ? m.links : []).forEach((l) => add(l && l.url));
  String((m && m.text) || '').replace(/https?:\/\/[^\s<>"]+/g, (u) => { add(u.replace(/[.,;:!?)\]}'"»]+$/, '')); return u; });
  return urls;
}

export function caMsgHost(url) {
  try { return new URL(url).hostname.replace(/^www\./, ''); } catch (err) { return ''; }
}

export function caMsgFileIcon(m) {
  const mime = String((m.file && m.file.mime) || '');
  const name = String((m.file && m.file.name) || '').toLowerCase();
  if (m.media === 'audio' || mime.startsWith('audio/')) return 'mdi:music-note';
  if (mime === 'application/pdf' || name.endsWith('.pdf')) return 'mdi:file-pdf-box';
  if (/zip|rar|7z|tar|gzip/.test(mime) || /\.(zip|rar|7z|gz)$/.test(name)) return 'mdi:folder-zip-outline';
  if (/sheet|excel|csv/.test(mime) || /\.(xlsx?|csv|ods)$/.test(name)) return 'mdi:file-table-outline';
  if (/word|document|text/.test(mime) || /\.(docx?|odt|txt|rtf)$/.test(name)) return 'mdi:file-document-outline';
  return 'mdi:file-outline';
}

