import { caT } from './i18n.js';
import { caToast } from '../ui/dialogs.js';

/** Live camera picture: preview, switch front/back, take the photo; resolves a JPEG data URL or null. */
export function caCaptureCameraPhoto(root) {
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
export function caCompareVersions(a, b) {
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

