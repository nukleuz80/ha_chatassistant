import { CA_ESCAPE_MAP } from './escape-map.js';

export function caEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => CA_ESCAPE_MAP[c]);
}

// Only allow image sources we create ourselves: inline JPEG/PNG/WebP data,
// blob URLs and (signed) snapshot URLs served by the integration.
export const CA_SNAPSHOT_PREFIX = '/api/chatassistant/snapshot/';
export function caSafeImageSrc(value) {
  if (typeof value !== 'string') return '';
  if (/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(value)) return value;
  if (/^blob:/.test(value)) return value;
  if (value.startsWith(CA_SNAPSHOT_PREFIX) && /^[A-Za-z0-9_./?=&%-]+$/.test(value)) return value;
  return '';
}

