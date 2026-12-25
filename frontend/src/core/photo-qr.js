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
  xplora: { label: 'Xplora', icon: 'mdi:watch' },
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
  { id: 'xplora_sos', name: caK('Xplora-SOS'), description: caK('Reagiert auf einen SOS-Alarm der Uhr.'), icon: 'mdi:alarm-light-outline', group: 'xplora' },
  { id: 'xplora_missed_call', name: caK('Xplora-Anruf verpasst'), description: caK('Reagiert auf einen verpassten Anruf der Uhr.'), icon: 'mdi:phone-missed-outline', group: 'xplora' },
  { id: 'xplora_low_power', name: caK('Xplora-Akku schwach'), description: caK('Reagiert auf die Akkuwarnung von Xplora.'), icon: 'mdi:battery-alert-variant-outline', group: 'xplora' },
  { id: 'xplora_power_off', name: caK('Xplora-Uhr ausgeschaltet'), description: caK('Reagiert, wenn die Uhr das Ausschalten meldet.'), icon: 'mdi:power', group: 'xplora' },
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

function caInviteCode(value) {
  let code = String(value || '').trim();
  if (/^https?:\/\//i.test(code)) {
    try {
      const url = new URL(code);
      code = new URLSearchParams(url.hash.slice(1)).get('ca_invite') || url.searchParams.get('ca_invite') || '';
    } catch { return null; }
  }
  return /^CAF[12]\.[A-Za-z0-9_-]+$/.test(code) ? code : null;
}

function caScanQr(root) {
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

