import { caK, caTable } from '../core/i18n.js';

// Local-only MediaPipe Face Landmarker assets (zero cloud requests, v2.38.0)
const CA_MEDIAPIPE_BASE = '/chatassistant_card/mediapipe';
export const CA_FACE_EFFECTS = caTable([
  { id: 'none', icon: '🙂', label: caK('Aus') },
  { id: 'reindeer', icon: '🦌', label: caK('Rentier') },
  { id: 'cat', icon: '🐱', label: caK('Katze') },
  { id: 'dog', icon: '🐶', label: caK('Welpe') },
  { id: 'glasses', icon: '🕶️', label: caK('Brille') },
  { id: 'crown', icon: '👑', label: caK('Krone') },
  { id: 'pirate', icon: '🏴‍☠️', label: caK('Pirat') },
  { id: 'wizard', icon: '🧙', label: caK('Zauberer') },
  { id: 'butterfly', icon: '🦋', label: caK('Falter') },
]);

/**
 * Local in-browser video face effects using MediaPipe Face Landmarker.
 * Runs 100% locally via vendored WASM + float16 .task model (no cloud calls).
 */
export class CaFaceFxEngine {
  constructor(onState = null) {
    this._onState = onState;
    this.effect = 'none';
    this.loading = false;
    this.error = '';
    this._landmarker = null;
    this._loadPromise = null;
    this._video = null;
    this._canvas = null;
    this._ctx = null;
    this._outputStream = null;
    this._sourceTrack = null;
    this._raf = null;
    this._timer = null;
    this._lastTs = -1;
    this._smooth = [];
    this._paused = false;
  }

  async _ensureLandmarker() {
    if (this._landmarker) return this._landmarker;
    if (this._loadPromise) return this._loadPromise;
    this.loading = true;
    this.error = '';
    if (this._onState) this._onState('loading');
    this._loadPromise = (async () => {
      const mod = await import(`${CA_MEDIAPIPE_BASE}/vision_bundle.mjs`);
      const vision = await mod.FilesetResolver.forVisionTasks(`${CA_MEDIAPIPE_BASE}/wasm`);
      const modelAssetPath = `${CA_MEDIAPIPE_BASE}/face_landmarker.task`;
      try {
        this._landmarker = await mod.FaceLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath, delegate: 'GPU' },
          runningMode: 'VIDEO',
          numFaces: 2,
          minFaceDetectionConfidence: 0.45,
          minFacePresenceConfidence: 0.45,
          minTrackingConfidence: 0.45,
        });
      } catch (_gpuErr) {
        this._landmarker = await mod.FaceLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath, delegate: 'CPU' },
          runningMode: 'VIDEO',
          numFaces: 2,
          minFaceDetectionConfidence: 0.45,
          minFacePresenceConfidence: 0.45,
          minTrackingConfidence: 0.45,
        });
      }
      return this._landmarker;
    })().catch((err) => {
      this._loadPromise = null;
      this.error = (err && err.message) || 'FaceLandmarker error';
      throw err;
    }).finally(() => {
      this.loading = false;
      if (this._onState) this._onState(this.error ? 'error' : 'ready');
    });
    return this._loadPromise;
  }

  _ensureElements() {
    if (!this._video && typeof document !== 'undefined') {
      const v = document.createElement('video');
      v.muted = true;
      v.playsInline = true;
      v.autoplay = true;
      this._video = v;
    }
    if (!this._canvas && typeof document !== 'undefined') {
      const c = document.createElement('canvas');
      c.width = 640;
      c.height = 480;
      this._canvas = c;
      this._ctx = c.getContext('2d', { alpha: false });
    }
  }

  updateSourceTrack(track) {
    if (!track) return;
    this._sourceTrack = track;
    this._smooth = [];
    this._ensureElements();
    if (this._video) {
      this._video.srcObject = new MediaStream([track]);
      this._video.play().catch(() => {});
    }
  }

  setPaused(paused) {
    this._paused = Boolean(paused);
    if (!this._paused && this.effect !== 'none' && !this._raf && !this._timer) {
      this._scheduleTick();
    }
  }

  async start(rawVideoTrack, effectId) {
    if (!rawVideoTrack || !effectId || effectId === 'none') {
      this.stop();
      return null;
    }
    this.effect = effectId;
    this._paused = false;
    this.updateSourceTrack(rawVideoTrack);
    await this._ensureLandmarker();
    if (this.effect === 'none') return null;
    this._ensureElements();
    if (!this._outputStream && this._canvas && this._canvas.captureStream) {
      this._outputStream = this._canvas.captureStream(25);
    }
    this._renderFrame();
    this._scheduleTick();
    const tracks = this._outputStream ? this._outputStream.getVideoTracks() : [];
    return tracks[0] || null;
  }

  stop() {
    this.effect = 'none';
    this._paused = false;
    if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
    if (this._timer) {
      clearTimeout(this._timer);
      this._timer = null;
    }
    if (this._outputStream) {
      this._outputStream.getTracks().forEach((t) => t.stop());
      this._outputStream = null;
    }
    if (this._video) {
      this._video.pause();
      this._video.srcObject = null;
    }
    this._sourceTrack = null;
    this._smooth = [];
    this._lastTs = -1;
  }

  _scheduleTick() {
    if (this.effect === 'none' || this._paused) return;
    if (typeof document !== 'undefined' && document.visibilityState === 'visible' && typeof requestAnimationFrame === 'function') {
      this._raf = requestAnimationFrame(() => {
        this._raf = null;
        this._renderFrame();
        this._scheduleTick();
      });
    } else {
      this._timer = setTimeout(() => {
        this._timer = null;
        this._renderFrame();
        this._scheduleTick();
      }, 40);
    }
  }

  _poseFromLandmarks(lm, w, h) {
    const pt = (idx) => {
      const p = lm[idx];
      return p ? { x: p.x * w, y: p.y * h, z: (p.z || 0) * w } : { x: w / 2, y: h / 2, z: 0 };
    };
    const avg = (idxs) => {
      let sx = 0; let sy = 0; let sz = 0;
      for (const i of idxs) { const p = pt(i); sx += p.x; sy += p.y; sz += p.z; }
      const n = idxs.length || 1;
      return { x: sx / n, y: sy / n, z: sz / n };
    };
    const leftEye = avg([33, 133, 159, 145]);
    const rightEye = avg([362, 263, 386, 374]);
    const forehead = pt(10);
    const chin = pt(152);
    const nose = pt(1);
    const noseBridge = pt(6);
    const cheekL = pt(234);
    const cheekR = pt(454);
    const topLip = pt(13);
    const botLip = pt(14);
    const eyeDist = Math.max(18, Math.hypot(rightEye.x - leftEye.x, rightEye.y - leftEye.y));
    const faceH = Math.max(eyeDist * 1.4, Math.hypot(chin.x - forehead.x, chin.y - forehead.y));
    return {
      leftEye,
      rightEye,
      eyeMid: { x: (leftEye.x + rightEye.x) / 2, y: (leftEye.y + rightEye.y) / 2 },
      forehead,
      chin,
      nose,
      noseBridge,
      cheekL,
      cheekR,
      mouth: { x: (topLip.x + botLip.x) / 2, y: (topLip.y + botLip.y) / 2 },
      mouthOpen: Math.hypot(botLip.x - topLip.x, botLip.y - topLip.y) / eyeDist,
      eyeDist,
      faceH,
      angle: Math.atan2(rightEye.y - leftEye.y, rightEye.x - leftEye.x),
    };
  }

  _smoothPose(idx, raw) {
    const prev = this._smooth[idx];
    if (!prev) {
      this._smooth[idx] = { pose: raw, ttl: 8 };
      return raw;
    }
    const a = 0.58;
    const lerp = (u, v) => u + (v - u) * a;
    const lerpPt = (p, q) => ({ x: lerp(p.x, q.x), y: lerp(p.y, q.y), z: lerp(p.z || 0, q.z || 0) });
    // Shortest angular interpolation
    let da = raw.angle - prev.pose.angle;
    while (da > Math.PI) da -= Math.PI * 2;
    while (da < -Math.PI) da += Math.PI * 2;
    const sm = {
      leftEye: lerpPt(prev.pose.leftEye, raw.leftEye),
      rightEye: lerpPt(prev.pose.rightEye, raw.rightEye),
      eyeMid: lerpPt(prev.pose.eyeMid, raw.eyeMid),
      forehead: lerpPt(prev.pose.forehead, raw.forehead),
      chin: lerpPt(prev.pose.chin, raw.chin),
      nose: lerpPt(prev.pose.nose, raw.nose),
      noseBridge: lerpPt(prev.pose.noseBridge, raw.noseBridge),
      cheekL: lerpPt(prev.pose.cheekL, raw.cheekL),
      cheekR: lerpPt(prev.pose.cheekR, raw.cheekR),
      mouth: lerpPt(prev.pose.mouth, raw.mouth),
      mouthOpen: lerp(prev.pose.mouthOpen, raw.mouthOpen),
      eyeDist: lerp(prev.pose.eyeDist, raw.eyeDist),
      faceH: lerp(prev.pose.faceH, raw.faceH),
      angle: prev.pose.angle + da * a,
    };
    this._smooth[idx] = { pose: sm, ttl: 8 };
    return sm;
  }

  _renderFrame() {
    const v = this._video;
    const c = this._canvas;
    const ctx = this._ctx;
    if (!v || !c || !ctx || v.readyState < 2 || !v.videoWidth || !v.videoHeight) return;

    const maxSide = 720;
    const scale = Math.min(1, maxSide / Math.max(v.videoWidth, v.videoHeight));
    const w = Math.max(160, Math.round(v.videoWidth * scale) & ~1);
    const h = Math.max(120, Math.round(v.videoHeight * scale) & ~1);
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }

    ctx.drawImage(v, 0, 0, w, h);

    if (this._landmarker && this.effect !== 'none' && !this._paused) {
      const now = performance.now();
      const ts = now > this._lastTs ? now : this._lastTs + 1;
      if (v.currentTime !== this._lastVideoTime) {
        this._lastVideoTime = v.currentTime;
        this._lastTs = ts;
        try {
          const res = this._landmarker.detectForVideo(v, ts);
          const faces = (res && res.faceLandmarks) || [];
          const next = [];
          faces.forEach((lm, idx) => {
            next[idx] = this._smoothPose(idx, this._poseFromLandmarks(lm, w, h));
          });
          if (!faces.length) {
            for (let i = 0; i < this._smooth.length; i++) {
              if (this._smooth[i] && this._smooth[i].ttl > 0) this._smooth[i].ttl -= 1;
              else this._smooth[i] = null;
            }
          } else {
            this._smooth.length = faces.length;
          }
        } catch (_err) { /* skip transient video frame */ }
      }
      for (const item of this._smooth) {
        if (item && item.pose) this._drawEffect(ctx, item.pose, this.effect);
      }
    }
  }

  _drawEffect(ctx, p, fx) {
    const d = p.eyeDist;
    const fh = p.faceH;
    const crownPt = {
      x: p.forehead.x + (p.forehead.x - p.nose.x) * 0.28,
      y: p.forehead.y + (p.forehead.y - p.nose.y) * 0.28,
    };

    if (fx === 'reindeer') {
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      // Warm furry ears
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(side * d * 0.92, d * 0.05);
        ctx.rotate(side * 0.45);
        ctx.fillStyle = '#7c4a26';
        ctx.beginPath();
        ctx.ellipse(0, 0, d * 0.34, d * 0.17, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#f4b5b0';
        ctx.beginPath();
        ctx.ellipse(0, 0, d * 0.2, d * 0.09, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      // Antlers
      ctx.strokeStyle = '#6b3e1b';
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      for (const side of [-1, 1]) {
        ctx.lineWidth = Math.max(4, d * 0.13);
        ctx.beginPath();
        ctx.moveTo(side * d * 0.42, 0);
        ctx.quadraticCurveTo(side * d * 0.85, -d * 0.72, side * d * 1.15, -d * 1.45);
        ctx.stroke();
        ctx.lineWidth = Math.max(3, d * 0.095);
        ctx.beginPath();
        ctx.moveTo(side * d * 0.68, -d * 0.56);
        ctx.lineTo(side * d * 0.46, -d * 1.1);
        ctx.moveTo(side * d * 0.94, -d * 0.98);
        ctx.lineTo(side * d * 1.28, -d * 0.92);
        ctx.moveTo(side * d * 1.02, -d * 1.18);
        ctx.lineTo(side * d * 0.82, -d * 1.56);
        ctx.stroke();
      }
      ctx.restore();

      // Shiny Rudolf nose
      ctx.save();
      ctx.translate(p.nose.x, p.nose.y);
      const nr = d * 0.27;
      const g = ctx.createRadialGradient(-nr * 0.3, -nr * 0.3, nr * 0.1, 0, 0, nr);
      g.addColorStop(0, '#ff8080');
      g.addColorStop(0.45, '#e11d48');
      g.addColorStop(1, '#881337');
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(0, 0, nr, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,0.75)';
      ctx.beginPath();
      ctx.arc(-nr * 0.32, -nr * 0.32, nr * 0.22, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    } else if (fx === 'cat') {
      // Cat ears on forehead
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      for (const side of [-1, 1]) {
        ctx.fillStyle = '#334155';
        ctx.beginPath();
        ctx.moveTo(side * d * 0.38, d * 0.08);
        ctx.lineTo(side * d * 0.96, -d * 0.88);
        ctx.lineTo(side * d * 1.14, d * 0.16);
        ctx.closePath();
        ctx.fill();
        ctx.fillStyle = '#f9a8d4';
        ctx.beginPath();
        ctx.moveTo(side * d * 0.52, d * 0.04);
        ctx.lineTo(side * d * 0.91, -d * 0.62);
        ctx.lineTo(side * d * 1.01, d * 0.08);
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();
      // Cute pink nose & whiskers
      ctx.save();
      ctx.translate(p.nose.x, p.nose.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#f472b6';
      ctx.beginPath();
      ctx.moveTo(0, d * 0.14);
      ctx.lineTo(-d * 0.18, -d * 0.08);
      ctx.lineTo(d * 0.18, -d * 0.08);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.9)';
      ctx.lineWidth = Math.max(2, d * 0.045);
      ctx.lineCap = 'round';
      for (const side of [-1, 1]) {
        for (const dy of [-0.08, 0.06, 0.2]) {
          ctx.beginPath();
          ctx.moveTo(side * d * 0.36, d * dy);
          ctx.lineTo(side * d * 1.18, d * (dy * 1.8));
          ctx.stroke();
        }
      }
      ctx.restore();
    } else if (fx === 'dog') {
      // Floppy puppy ears
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.translate(side * d * 1.05, -d * 0.25);
        ctx.rotate(side * 0.28);
        ctx.fillStyle = '#854d0e';
        ctx.beginPath();
        ctx.ellipse(0, fh * 0.22, d * 0.28, fh * 0.34, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#a16207';
        ctx.beginPath();
        ctx.ellipse(0, fh * 0.2, d * 0.16, fh * 0.22, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      ctx.restore();
      // Puppy nose
      ctx.save();
      ctx.translate(p.nose.x, p.nose.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#1e293b';
      ctx.beginPath();
      ctx.ellipse(0, 0, d * 0.23, d * 0.16, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,0.55)';
      ctx.beginPath();
      ctx.arc(-d * 0.07, -d * 0.05, d * 0.05, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      // Fun pink tongue when mouth opens
      if (p.mouthOpen > 0.22) {
        ctx.save();
        ctx.translate(p.mouth.x, p.mouth.y + d * 0.08);
        ctx.rotate(p.angle);
        ctx.fillStyle = '#fb7185';
        ctx.beginPath();
        ctx.roundRect(-d * 0.19, 0, d * 0.38, d * 0.44, [4, 4, d * 0.19, d * 0.19]);
        ctx.fill();
        ctx.strokeStyle = '#e11d48';
        ctx.lineWidth = Math.max(1.5, d * 0.03);
        ctx.beginPath();
        ctx.moveTo(0, d * 0.05);
        ctx.lineTo(0, d * 0.34);
        ctx.stroke();
        ctx.restore();
      }
    } else if (fx === 'glasses') {
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      const lw = d * 0.46;
      const lh = d * 0.32;
      ctx.lineWidth = Math.max(3, d * 0.07);
      ctx.strokeStyle = '#facc15';
      for (const side of [-1, 1]) {
        const lx = side * d * 0.5;
        ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
        ctx.beginPath();
        ctx.roundRect(lx - lw / 2, -lh / 2, lw, lh, d * 0.12);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = 'rgba(56, 189, 248, 0.35)';
        ctx.beginPath();
        ctx.moveTo(lx - lw * 0.25, -lh * 0.35);
        ctx.lineTo(lx + lw * 0.05, -lh * 0.35);
        ctx.lineTo(lx - lw * 0.15, lh * 0.35);
        ctx.lineTo(lx - lw * 0.35, lh * 0.35);
        ctx.closePath();
        ctx.fill();
      }
      ctx.beginPath();
      ctx.moveTo(-d * 0.27, -d * 0.05);
      ctx.lineTo(d * 0.27, -d * 0.05);
      ctx.moveTo(-d * 0.73, -d * 0.05);
      ctx.lineTo(-d * 0.98, -d * 0.12);
      ctx.moveTo(d * 0.73, -d * 0.05);
      ctx.lineTo(d * 0.98, -d * 0.12);
      ctx.stroke();
      ctx.restore();
    } else if (fx === 'crown') {
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      const cw = d * 1.55;
      const ch = d * 0.95;
      const grad = ctx.createLinearGradient(-cw / 2, -ch, cw / 2, 0);
      grad.addColorStop(0, '#fde047');
      grad.addColorStop(0.5, '#f59e0b');
      grad.addColorStop(1, '#fef08a');
      ctx.fillStyle = grad;
      ctx.strokeStyle = '#b45309';
      ctx.lineWidth = Math.max(2, d * 0.05);
      ctx.beginPath();
      ctx.moveTo(-cw * 0.5, 0);
      ctx.lineTo(-cw * 0.56, -ch * 0.82);
      ctx.lineTo(-cw * 0.26, -ch * 0.44);
      ctx.lineTo(0, -ch);
      ctx.lineTo(cw * 0.26, -ch * 0.44);
      ctx.lineTo(cw * 0.56, -ch * 0.82);
      ctx.lineTo(cw * 0.5, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      const gems = [[-cw * 0.28, '#ef4444'], [0, '#3b82f6'], [cw * 0.28, '#10b981']];
      for (const [gx, col] of gems) {
        ctx.fillStyle = col;
        ctx.beginPath();
        ctx.arc(gx, -ch * 0.2, d * 0.09, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    } else if (fx === 'pirate') {
      // Eye patch over one eye + diagonal strap
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = Math.max(3, d * 0.075);
      ctx.beginPath();
      ctx.moveTo(-d * 0.98, -d * 0.55);
      ctx.lineTo(d * 0.98, d * 0.25);
      ctx.stroke();
      ctx.fillStyle = '#0f172a';
      ctx.beginPath();
      ctx.ellipse(d * 0.5, 0, d * 0.34, d * 0.27, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      // Pirate tricorn hat
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#1e293b';
      ctx.strokeStyle = '#eab308';
      ctx.lineWidth = Math.max(2.5, d * 0.055);
      ctx.beginPath();
      ctx.moveTo(-d * 1.25, 0);
      ctx.quadraticCurveTo(-d * 0.65, -d * 1.15, 0, -d * 0.88);
      ctx.quadraticCurveTo(d * 0.65, -d * 1.15, d * 1.25, 0);
      ctx.quadraticCurveTo(0, d * 0.22, -d * 1.25, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#f8fafc';
      ctx.beginPath();
      ctx.arc(0, -d * 0.45, d * 0.16, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    } else if (fx === 'wizard') {
      ctx.save();
      ctx.translate(crownPt.x, crownPt.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = '#1d4ed8';
      ctx.strokeStyle = '#fbbf24';
      ctx.lineWidth = Math.max(2, d * 0.045);
      // Cone
      ctx.beginPath();
      ctx.moveTo(-d * 0.95, 0);
      ctx.quadraticCurveTo(-d * 0.15, -d * 1.45, d * 0.22, -d * 1.85);
      ctx.quadraticCurveTo(d * 0.55, -d * 1.1, d * 0.95, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      // Brim
      ctx.fillStyle = '#1e40af';
      ctx.beginPath();
      ctx.ellipse(0, d * 0.02, d * 1.38, d * 0.24, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Gold stars
      ctx.fillStyle = '#fde047';
      ctx.font = `bold ${Math.round(d * 0.34)}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.fillText('★', -d * 0.18, -d * 0.55);
      ctx.font = `bold ${Math.round(d * 0.24)}px sans-serif`;
      ctx.fillText('✦', d * 0.28, -d * 0.95);
      ctx.restore();
    } else if (fx === 'butterfly') {
      ctx.save();
      ctx.translate(p.eyeMid.x, p.eyeMid.y);
      ctx.rotate(p.angle);
      for (const side of [-1, 1]) {
        const g = ctx.createLinearGradient(0, -d * 0.5, side * d * 1.1, d * 0.45);
        g.addColorStop(0, '#ec4899');
        g.addColorStop(0.5, '#a855f7');
        g.addColorStop(1, '#38bdf8');
        ctx.fillStyle = g;
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.lineWidth = Math.max(2, d * 0.04);
        // Upper wing around eye
        ctx.beginPath();
        ctx.moveTo(side * d * 0.12, -d * 0.02);
        ctx.bezierCurveTo(side * d * 0.45, -d * 0.72, side * d * 1.28, -d * 0.62, side * d * 1.05, d * 0.05);
        ctx.bezierCurveTo(side * d * 1.12, d * 0.42, side * d * 0.5, d * 0.48, side * d * 0.14, d * 0.14);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        // Cut out eye opening softly
        ctx.fillStyle = 'rgba(255,255,255,0.22)';
        ctx.beginPath();
        ctx.ellipse(side * d * 0.52, 0, d * 0.22, d * 0.14, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
  }
}

