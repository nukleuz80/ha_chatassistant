import { caDevicePref } from '../audio/devices.js';
import { caT } from '../core/i18n.js';
import { CA_VERSION } from '../header.js';

// 3. WebRTCManager Module (Multi-Peer Mesh & P2P)
// ==========================================
export const CA_SCREEN_SHARE_CHANNEL = 'chatassistant-screen-share';

export function caIsMobileDevice() {
  const ua = navigator.userAgent || '';
  return /Android|iPhone|iPad|iPod/i.test(ua)
    || (/Macintosh/i.test(ua) && navigator.maxTouchPoints > 1);
}

export function caScreenAudioSupported() {
  return !caIsMobileDevice() && /(?:Chrome|Chromium)\//.test(navigator.userAgent || '');
}

export function caExternalPeer(id) {
  return /^(remote_|friend_|guest_)/.test(id) || String(id).includes('~');
}

export function caScreenShareHint(reason) {
  switch (reason) {
    case 'insecure':
      return [caT('Bildschirm teilen erfordert eine sichere Verbindung.'),
        caT('Öffne Home Assistant über HTTPS, zum Beispiel über Nabu Casa.')];
    case 'device':
      return [caT('Bildschirm teilen ist auf diesem Gerät oder in dieser App nicht möglich.'),
        caT('Öffne Home Assistant am PC in Chrome, Edge, Firefox oder Safari. Zuschauen geht auch in der App.')];
    case 'permission':
      return [caT('Bildschirm teilen ist für dich in diesem Anruf nicht erlaubt.'),
        caT('Ein Admin kann das unter Optionen → Bildschirmfreigabe erlauben.')];
    default:
      return null;
  }
}

export function caScreenShareButton(id, className) {
  return `<button type="button" class="${className}" id="${id}" hidden><ha-icon icon="mdi:monitor-share"></ha-icon></button>
    <button type="button" class="${className}" id="${id}Audio" hidden><ha-icon></ha-icon></button>`;
}

export function caSyncScreenShareButton(button, rtc) {
  if (!button) return;
  const active = Boolean(rtc?.screenStream);
  const pending = Boolean(rtc?.screenSharePending);
  const reason = active || pending ? null : rtc?.screenShareBlockReason();
  const hint = caScreenShareHint(reason);
  button.hidden = !rtc || reason === 'off' || reason === 'receiver';
  button.setAttribute('aria-disabled', String(Boolean(hint) || pending));
  button.disabled = pending;
  button.classList.toggle('on', active);
  const audio = button.nextElementSibling;
  if (audio?.id === button.id + 'Audio') {
    audio.hidden = button.hidden || Boolean(hint) || !rtc?.screenSettings.audio || pending || active;
    const supported = rtc?.canShareAudio();
    const enabled = supported && rtc?.screenAudio;
    audio.disabled = !supported;
    audio.style.opacity = supported ? '' : '0.5';
    audio.title = supported ? caT('Ton mitschicken – anderen Tab wählen, um Echo zu vermeiden')
      : caT('Ton erfordert Chromium am Desktop und eine kompatible Gegenstelle');
    audio.setAttribute('aria-label', audio.title);
    audio.setAttribute('aria-pressed', String(Boolean(enabled)));
    audio.querySelector('ha-icon').setAttribute('icon', enabled ? 'mdi:volume-high' : 'mdi:volume-off');
    audio.onclick = () => {
      rtc.screenAudio = !rtc.screenAudio;
      caSyncScreenShareButton(button, rtc);
    };
  }
  button.title = hint ? hint[0] : active ? caT('Bildschirmfreigabe beenden') : caT('Bildschirm teilen');
  button.setAttribute('aria-label', button.title);
  button.querySelector('ha-icon').setAttribute('icon', active ? 'mdi:monitor-off' : 'mdi:monitor-share');
}

// Chromium plays only the first audio track of a video element. Keep the
// display track separate, following the same output, volume and lifecycle.
export const caDisplaySounds = new WeakMap();

export function caSyncDisplaySound(media) {
  const stream = caDisplaySounds.get(media.srcObject);
  let audio = media._caDisplaySound;
  if (!stream && !audio) return;
  if (!audio) {
    audio = media._caDisplaySound = new Audio();
    media.addEventListener('volumechange', () => caSyncDisplaySound(media));
    media.addEventListener('playing', () => caSyncDisplaySound(media));
    media.addEventListener('pause', () => audio.pause());
    media.addEventListener('emptied', () => { audio.srcObject = null; });
  }
  if (audio.srcObject !== stream) audio.srcObject = stream || null;
  if (!stream) return;
  audio.muted = media.muted;
  if (audio.volume !== media.volume) audio.volume = media.volume;
  const sink = caDevicePref('audiooutput');
  if (audio.setSinkId && audio.sinkId !== sink) audio.setSinkId(sink).catch(() => {});
  if (!media.paused && audio.paused) audio.play().catch(() => {});
}

export function caSyncRemoteScreen(video, rtc, name) {
  if (!video) return;
  caSyncDisplaySound(video);
  const sharing = rtc?.isRemoteScreen(video.srcObject);
  video.classList.toggle('ca-shared-screen', Boolean(sharing));
  const status = video.parentElement.querySelector('.ca-screen-share-status');
  const text = sharing ? caT('{0} teilt den Bildschirm', name) : '';
  if (status && status.textContent !== text) status.textContent = text;
}

export const CA_SCREEN_SHARE_CSS = `
  #btnScreenShare[aria-disabled="true"], #dockScreenShare[aria-disabled="true"] {
    opacity: .5;
    cursor: help;
  }
  .ca-screen-share-status {
    position: absolute;
    z-index: 6;
    max-width: calc(100% - 24px);
    box-sizing: border-box;
    padding: 4px 8px;
    border-radius: var(--ca-r-sm);
    background: var(--card-background-color, #202124);
    color: var(--primary-text-color, #fff);
    font-size: var(--ca-fs-xs);
    overflow-wrap: anywhere;
    pointer-events: none;
  }
  .ca-screen-share-status:empty { display: none; }
`;

export const CA_CAMERA_SAVER_KEY = 'chatassistant_camera_saver';

// Only "ideal": a camera that knows no 640 x 360 must still deliver a picture.
export function caCameraVideo(saver) {
  return saver
    ? { width: { ideal: 640 }, height: { ideal: 360 }, frameRate: { ideal: 15 } }
    : { width: { ideal: 1280 }, height: { ideal: 720 } };
}

export function caSystemCheck() {
  return import(`/chatassistant_card/system-check.mjs?v=${encodeURIComponent(CA_VERSION)}`);
}

