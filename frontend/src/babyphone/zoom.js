import { caDownload } from '../core/chat-format.js';
import { caLocale, caT } from '../core/i18n.js';
import { caBase64ToBlob } from '../ui/bytes.js';
import { caDialog, caToast } from '../ui/dialogs.js';

// Zoom, pan and photo for the live picture on the parent device. It only moves
// the picture inside its frame; sound and connection stay untouched.
const CA_ZOOM_MAX = 5;
const CA_ZOOM_TAP = 2.5;

export function caBabyZoomHtml() {
  const button = (name, icon, label, hidden = '') =>
    `<button type="button" data-zoom="${name}" title="${label}" aria-label="${label}"${hidden}><ha-icon icon="mdi:${icon}" aria-hidden="true"></ha-icon></button>`;
  return `<div class="baby-media-tools baby-zoom">
    <button type="button" data-zoom="reset" title="${caT('Zoom zurücksetzen')}" aria-label="${caT('Zoom zurücksetzen')}" hidden></button>
    ${button('out', 'magnify-minus-outline', caT('Bild verkleinern'), ' hidden')}
    ${button('in', 'magnify-plus-outline', caT('Bild vergrößern'))}
    ${button('photo', 'camera-iris', caT('Foto speichern'))}
  </div>`;
}

export class CaBabyZoom {
  constructor(dialog, resume) {
    this.dialog = dialog;
    this.resume = resume;
    this.frame = dialog.querySelector('.doorbell-media');
    this.video = this.frame.querySelector('video');
    this.scale = 1;
    this.x = this.y = 0;
    this.fingers = new Map();
    this.buttons = Object.fromEntries([...this.frame.querySelectorAll('[data-zoom]')].map((b) => [b.dataset.zoom, b]));
    const { frame, buttons } = this;
    buttons.in.onclick = () => this.step(1.5);
    buttons.out.onclick = () => this.step(1 / 1.5);
    buttons.reset.onclick = () => this.reset();
    buttons.photo.onclick = () => this.photo();
    frame.tabIndex = 0;
    frame.setAttribute('role', 'group');
    frame.setAttribute('aria-label', caT('Livebild. Plus und Minus zoomen, Pfeiltasten verschieben, 0 setzt zurück.'));
    frame.onkeydown = (event) => this.key(event);
    frame.onpointerdown = (event) => this.down(event);
    frame.onpointermove = (event) => this.move(event);
    frame.onpointerup = (event) => this.up(event);
    frame.onpointercancel = frame.onlostpointercapture = (event) => this.fingers.delete(event.pointerId);
    // One finger scrolls the dialog as long as the whole picture is visible
    frame.addEventListener('touchmove', (event) => {
      if (this.scale > 1 || event.touches.length > 1) event.preventDefault();
    }, { passive: false });
    // A trackpad pinch arrives as a wheel with Ctrl; the plain wheel keeps scrolling
    frame.addEventListener('wheel', (event) => {
      if (!event.ctrlKey || !this.live) return;
      event.preventDefault();
      const [x, y] = this.at(event);
      this.zoom(this.scale * Math.exp(-event.deltaY / 100), x, y);
    }, { passive: false });
    this.video.addEventListener('resize', () => this.apply());
    if (globalThis.ResizeObserver) {
      this.observer = new ResizeObserver(() => this.apply());
      this.observer.observe(frame);
    }
  }

  close() {
    this.observer?.disconnect();
    this.fingers.clear();
  }

  get live() {
    return this.frame.dataset.phase === 'live' && this.video.videoWidth > 0;
  }

  at(event) {
    const box = this.frame.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  }

  // Where the picture lies in the frame at scale 1, without the black bars
  picture() {
    const { clientWidth: width, clientHeight: height } = this.frame;
    const { videoWidth, videoHeight } = this.video;
    const fit = Math.min(width / videoWidth, height / videoHeight) || 0;
    const w = videoWidth * fit;
    const h = videoHeight * fit;
    return { width, height, fit, w, h, left: (width - w) / 2, top: (height - h) / 2 };
  }

  // Keep the point under the finger in place while the scale changes
  zoom(scale, x, y) {
    const next = Math.min(CA_ZOOM_MAX, Math.max(1, scale));
    this.x = x - (x - this.x) * next / this.scale;
    this.y = y - (y - this.y) * next / this.scale;
    this.scale = next;
    this.apply();
  }

  step(factor) {
    this.zoom(this.scale * factor, this.frame.clientWidth / 2, this.frame.clientHeight / 2);
  }

  reset() {
    this.scale = 1;
    this.apply();
  }

  apply() {
    const { scale, buttons } = this;
    const zoomed = scale > 1;
    if (zoomed && this.video.videoWidth) {
      const p = this.picture();
      // The edge of the picture never leaves the edge of the frame. A side
      // that is still smaller than the frame stays in the middle.
      const hold = (offset, size, start, length) => (length * scale <= size
        ? (size - length * scale) / 2 - start * scale
        : Math.min(-start * scale, Math.max(size - (start + length) * scale, offset)));
      this.x = hold(this.x, p.width, p.left, p.w);
      this.y = hold(this.y, p.height, p.top, p.h);
    } else if (!zoomed) {
      this.x = this.y = 0;
    }
    this.video.style.transformOrigin = '0 0';
    this.video.style.transform = zoomed ? `translate(${this.x}px,${this.y}px) scale(${scale})` : '';
    this.frame.toggleAttribute('data-zoomed', zoomed);
    // Never drop the keyboard focus together with a button
    const active = this.frame.getRootNode().activeElement;
    if (!zoomed && (active === buttons.out || active === buttons.reset)) buttons.in.focus();
    buttons.out.hidden = buttons.reset.hidden = !zoomed;
    buttons.in.setAttribute('aria-disabled', String(scale >= CA_ZOOM_MAX));
    buttons.reset.textContent = `${Number(scale.toFixed(1)).toLocaleString(caLocale())}×`;
  }

  key(event) {
    if (event.target !== this.frame || !this.live || event.ctrlKey || event.metaKey || event.altKey) return;
    const pan = { ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40] }[event.key];
    if (event.key === '+' || event.key === '=') this.step(1.5);
    else if (event.key === '-') this.step(1 / 1.5);
    else if (event.key === '0') this.reset();
    else if (pan && this.scale > 1) {
      this.x += pan[0];
      this.y += pan[1];
      this.apply();
    } else return;
    event.preventDefault();
  }

  down(event) {
    if (event.button || !this.live || event.target.closest('button')) return;
    if (this.fingers.size > 1) return;
    this.fingers.set(event.pointerId, this.at(event));
    this.moved = this.fingers.size > 1;
    try { this.frame.setPointerCapture(event.pointerId); } catch { /* moving inside the frame still works */ }
  }

  move(event) {
    const before = this.fingers.get(event.pointerId);
    if (!before) return;
    const now = this.at(event);
    const other = [...this.fingers].find(([id]) => id !== event.pointerId)?.[1];
    if (!other) {
      // A tap trembles a little
      if (!this.moved && Math.hypot(now[0] - before[0], now[1] - before[1]) < 8) return;
      this.moved = true;
    }
    this.fingers.set(event.pointerId, now);
    if (!other) {
      if (this.scale === 1) return;
      this.x += now[0] - before[0];
      this.y += now[1] - before[1];
      return this.apply();
    }
    const middle = (point) => [(point[0] + other[0]) / 2, (point[1] + other[1]) / 2];
    const spread = (point) => Math.max(20, Math.hypot(point[0] - other[0], point[1] - other[1]));
    const [fromX, fromY] = middle(before);
    const [x, y] = middle(now);
    this.x += x - fromX;
    this.y += y - fromY;
    this.zoom(this.scale * spread(now) / spread(before), x, y);
  }

  up(event) {
    if (!this.fingers.delete(event.pointerId)) return;
    // Almost the whole picture is the whole picture, so one finger scrolls again
    if (this.scale < 1.05) this.reset();
    if (this.moved) return;
    const point = this.at(event);
    const last = this.tap;
    this.tap = { point, time: event.timeStamp };
    if (!last || event.timeStamp - last.time > 350
      || Math.hypot(point[0] - last.point[0], point[1] - last.point[1]) > 40) return;
    this.tap = null;
    if (this.scale > 1) this.reset();
    else this.zoom(CA_ZOOM_TAP, ...point);
  }

  // The visible part in full camera quality. It never leaves this device
  // unless the parent shares it.
  capture() {
    const { video, scale, x, y } = this;
    const p = this.picture();
    const cut = (offset, size, start, length) => {
      const from = Math.max(0, -offset / scale - start);
      return [from, Math.min(length, (size - offset) / scale - start) - from];
    };
    const [left, width] = cut(x, p.width, p.left, p.w);
    const [top, height] = cut(y, p.height, p.top, p.h);
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(width / p.fit));
    canvas.height = Math.max(1, Math.round(height / p.fit));
    canvas.getContext('2d').drawImage(video, left / p.fit, top / p.fit, width / p.fit, height / p.fit,
      0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.92);
  }

  async photo() {
    if (!this.live || this.saving) return;
    this.saving = true;
    let url;
    try {
      // Without waiting for anything: Safari only shares right after the tap
      const data = this.capture();
      const blob = caBase64ToBlob(data.split(',')[1], 'image/jpeg');
      const stamp = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString();
      const name = `babyphone-${stamp.slice(0, 19).replace('T', '-').replaceAll(':', '')}.jpg`;
      const file = new File([blob], name, { type: 'image/jpeg' });
      const touch = globalThis.matchMedia?.('(pointer: coarse)').matches;
      if (touch && navigator.canShare?.({ files: [file] })) {
        const playing = !this.video.paused;
        try {
          await navigator.share({ files: [file] });
          return;
        } catch (error) {
          if (error?.name === 'AbortError') return; // closed without choosing
        } finally {
          // The share sheet can pause the sound of the nursery
          if (playing && this.video.paused) this.resume();
        }
      }
      url = URL.createObjectURL(blob);
      // Not every app on a phone can download; holding the picture always works
      if (touch && !await caDialog(this.dialog, {
        title: caT('Foto speichern'), image: data, cancelText: caT('Schließen'), confirmText: caT('Herunterladen'),
        message: caT('Halte das Bild gedrückt, um es zu sichern, oder lade es herunter.'),
      })) return;
      caDownload(url, name);
    } catch {
      caToast(this.dialog, caT('Das Foto konnte nicht erstellt werden.'), 'error');
    } finally {
      this.saving = false;
      if (url) setTimeout(() => URL.revokeObjectURL(url), 60000);
    }
  }
}

