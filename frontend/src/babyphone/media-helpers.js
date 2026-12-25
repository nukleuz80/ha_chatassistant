import { caCapture } from '../audio/capture.js';
import { caResolveDevice } from '../audio/devices.js';
import { CA_VERSION } from '../header.js';

export function caDoorSign() {
  return import(`/chatassistant_card/door-sign.mjs?v=${encodeURIComponent(CA_VERSION)}`);
}

/** Microphone, and camera if wanted, of the chosen devices for a QR doorbell visit. */
export async function caDoorSignMedia(video) {
  const pick = async (kind) => {
    const { id } = await caResolveDevice(kind);
    return id ? { deviceId: { ideal: id } } : {};
  };
  const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true, ...await pick('audioinput') };
  if (video) {
    try {
      return await caCapture({ audio, video: { facingMode: 'user', ...await pick('videoinput') } });
    } catch { /* sound only */ }
  }
  return caCapture({ audio });
}

export async function caMonitorDescription(pc, description) {
  await pc.setLocalDescription(description);
  if (pc.iceGatheringState !== 'complete') {
    await new Promise((resolve) => {
      const finish = () => {
        clearTimeout(timeout);
        pc.onicegatheringstatechange = null;
        resolve();
      };
      const timeout = setTimeout(finish, 4000);
      pc.onicegatheringstatechange = () => {
        if (pc.iceGatheringState === 'complete') finish();
      };
    });
  }
  return pc.localDescription.sdp;
}

