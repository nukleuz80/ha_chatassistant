import { caCapture } from './capture.js';
import { caK, caT, caTable } from '../core/i18n.js';
import { safeGetStorage, safeSetStorage } from '../core/storage.js';

// ==========================================
// ==========================================
// 2c. AudioLoopbackTester (Microphone Quality Test)
// ==========================================
// ---------- Device choice (v2.29.0) ----------
// Microphone, camera and speaker are remembered per device (browser storage).
// Device ids are stable per site; the name is kept to find a device again
// when the browser handed out a new id.
export const CA_DEV_KEYS = { audioinput: 'ca_dev_mic', videoinput: 'ca_dev_cam', audiooutput: 'ca_dev_out' };
export const CA_DEV_NAMES = caTable({ audioinput: caK('Mikrofon'), videoinput: caK('Kamera'), audiooutput: caK('Lautsprecher') });

export function caDevicePref(kind) {
  return safeGetStorage(CA_DEV_KEYS[kind], '') || '';
}

export function caSetDevicePref(kind, id, label) {
  safeSetStorage(CA_DEV_KEYS[kind], id || '');
  safeSetStorage(`${CA_DEV_KEYS[kind]}_label`, id ? (label || '') : '');
}

export async function caListDevices(kind) {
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
export async function caResolveDevice(kind) {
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

export function caDeviceLabel(device, index) {
  return (device && device.label) || `${CA_DEV_NAMES[device.kind] || caT('Gerät')} ${index + 1}`;
}

export class AudioLoopbackTester {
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
    const stream = await caCapture({ audio: deviceId ? { deviceId: { exact: deviceId } } : true });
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

