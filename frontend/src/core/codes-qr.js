import { caT } from './i18n.js';
import { caUiStyle } from '../ui/bytes.js';

// Room codes are the only secret of a room: ~59 random bits from the
// browser's crypto source, without look-alike characters
export function caRoomCode() {
  const abc = 'abcdefghjkmnpqrstuvwxyz23456789';
  const bytes = new Uint8Array(12);
  crypto.getRandomValues(bytes);
  const chars = [...bytes].map((b) => abc[b % abc.length]).join('');
  return `ca-${chars.slice(0, 4)}-${chars.slice(4, 8)}-${chars.slice(8)}`;
}

export function caInviteCode(value) {
  let code = String(value || '').trim();
  if (/^https?:\/\//i.test(code)) {
    try {
      const url = new URL(code);
      code = new URLSearchParams(url.hash.slice(1)).get('ca_invite') || url.searchParams.get('ca_invite') || '';
    } catch { return null; }
  }
  return /^CAF[12]\.[A-Za-z0-9_-]+$/.test(code) ? code : null;
}

export function caScanQr(root) {
  return new Promise((resolve) => {
    caUiStyle(root);
    const back = document.createElement('div');
    back.className = 'ca-dialog-backdrop';
    back.innerHTML = `<div class="ca-dialog" role="dialog" aria-modal="true" aria-label="${caT('QR-Code scannen')}">
      <h3>${caT('QR-Code scannen')}</h3>
      <video autoplay playsinline muted hidden style="width:100%;max-height:45vh"></video>
      <p role="status"></p>
      <input type="file" accept="image/*" hidden aria-label="${caT('Bild auswählen')}">
      <div class="ca-dialog-actions">
        <button type="button" class="ca-btn-text" data-act="cancel">${caT('Abbrechen')}</button>
        <button type="button" class="ca-btn-text" data-act="file">${caT('Bild auswählen')}</button>
        <button type="button" class="ca-btn-filled" data-act="camera">${caT('Kamera starten')}</button>
      </div></div>`;
    root.appendChild(back);
    const [cancel, choose, camera] = back.querySelectorAll('button');
    const video = back.querySelector('video');
    const file = back.querySelector('input');
    const status = back.querySelector('[role="status"]');
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    let detector;
    let decoder;
    let timer;
    let done = false;
    let generation = 0;
    const stop = () => {
      generation++;
      clearTimeout(timer);
      video.srcObject?.getTracks().forEach((track) => track.stop());
      video.srcObject = null;
      video.hidden = true;
      camera.disabled = false;
    };
    const finish = (value) => {
      if (done) return;
      done = true;
      stop();
      window.removeEventListener('pagehide', close);
      back.remove();
      resolve(value);
    };
    const close = () => finish(null);
    window.addEventListener('pagehide', close);
    cancel.onclick = close;
    back.onclick = (event) => { if (event.target === back) close(); };
    back.onkeydown = (event) => {
      if (event.key === 'Escape') { event.stopPropagation(); close(); }
      if (event.key !== 'Tab') return;
      const last = camera.disabled || camera.hidden ? choose : camera;
      if (event.target === (event.shiftKey ? cancel : last)) {
        event.preventDefault();
        (event.shiftKey ? last : cancel).focus();
      }
    };
    const read = async (source, width, height, limit) => {
      const scale = Math.min(1, limit / Math.max(width, height));
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
      if (window.BarcodeDetector && detector !== null) {
        try {
          if (!detector && window.BarcodeDetector.getSupportedFormats) {
            const formats = await window.BarcodeDetector.getSupportedFormats();
            if (!formats.includes('qr_code')) throw new Error('Unsupported QR format');
          }
          detector ??= new window.BarcodeDetector({ formats: ['qr_code'] });
          const hits = await detector.detect(canvas);
          const code = hits.map((hit) => caInviteCode(hit.rawValue)).find(Boolean);
          if (code || source === video) return code;
        } catch { detector = null; } // Some browsers expose the API without QR support.
      }
      decoder ??= (await import('/chatassistant_card/jsqr.min.js')).default;
      const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
      return caInviteCode(decoder(pixels.data, pixels.width, pixels.height)?.data);
    };
    choose.onclick = () => file.click();
    file.onchange = async () => {
      const image = file.files[0];
      if (!image) return;
      file.value = '';
      stop();
      const current = generation;
      const url = URL.createObjectURL(image);
      try {
        const img = new Image();
        img.src = url;
        await img.decode();
        if (generation !== current) return;
        const code = await read(img, img.naturalWidth, img.naturalHeight, 2048);
        if (generation !== current) return;
        if (code) finish(code);
        else status.textContent = caT('Kein Einladungs-QR-Code im Bild gefunden.');
      } catch {
        if (generation === current) status.textContent = caT('Das Bild konnte nicht gelesen werden.');
      } finally { URL.revokeObjectURL(url); }
    };
    const unavailable = caT('Kamera nicht verfügbar. Bitte ein Bild auswählen.');
    camera.hidden = !window.isSecureContext || !navigator.mediaDevices?.getUserMedia;
    if (camera.hidden) status.textContent = unavailable;
    camera.onclick = async () => {
      stop();
      const current = generation;
      camera.disabled = true;
      choose.focus();
      status.textContent = caT('Halte die Kamera auf den Einladungs-QR-Code deines Freundes.');
      const frame = async () => {
        if (generation !== current) return;
        if (!back.isConnected) { close(); return; }
        try {
          const code = video.readyState >= 2 && await read(video, video.videoWidth, video.videoHeight, 960);
          if (generation !== current) return;
          if (code) finish(code);
          else timer = setTimeout(frame, 350);
        } catch {
          if (generation === current) { stop(); status.textContent = unavailable; }
        }
      };
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
        if (generation !== current) { stream.getTracks().forEach((track) => track.stop()); return; }
        video.hidden = false;
        video.srcObject = stream;
        await video.play();
        frame();
      } catch {
        if (generation === current) { stop(); status.textContent = unavailable; }
      }
    };
    (camera.hidden ? choose : camera).focus();
  });
}

