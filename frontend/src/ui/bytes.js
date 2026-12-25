import { CA_PHONE_CSS, CA_TOKENS_CSS, CA_TOKENS_MIX_CSS, CA_UI_CSS } from './styles.js';

export function caUiStyle(root) {
  if (!root.querySelector('style[data-ca-ui]')) {
    const style = document.createElement('style');
    style.dataset.caUi = '1';
    style.textContent = `:host { ${CA_TOKENS_CSS} } ${CA_TOKENS_MIX_CSS} ${CA_UI_CSS} ${CA_PHONE_CSS}`;
    root.appendChild(style);
  }
}

export const CA_TOAST_ICONS = { info: 'mdi:information-outline', error: 'mdi:alert-circle-outline', success: 'mdi:check-circle-outline' };

/** Short, non-blocking notice at the bottom of the card. */
// ---- call chat media (v2.12.0) ----------------------------------------
export const CA_CALL_MEDIA_TYPES = ['video/mp4', 'video/webm', 'video/quicktime', 'audio/ogg', 'audio/webm', 'audio/mp4', 'audio/x-m4a', 'audio/aac', 'audio/mpeg', 'audio/wav', 'audio/x-wav'];
// Room: the public relay takes about 3 MB per minute; paired HA: 16 MB per request
export const CA_CALL_MEDIA_MAX = { local: 20 * 1024 * 1024, remote: 8 * 1024 * 1024, room: 1.5 * 1024 * 1024 };
export const CA_CALL_VOICE_MAX_S = 180;

export function caBlobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

export function caBase64ToBlob(data, mime) {
  const bin = atob(data);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}

export function caBytesToBase64(bytes) {
  let binary = '';
  const chunk = 0x8000;
  for (let offset = 0; offset < bytes.length; offset += chunk) {
    binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + chunk, bytes.length)));
  }
  return btoa(binary);
}

