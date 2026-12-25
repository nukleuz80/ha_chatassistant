import { caEscape } from '../core/escape.js';
import { caLocale, caT } from '../core/i18n.js';
import { safeGetStorage } from '../core/storage.js';

export function caVoiceQualityKey(hass) {
  return `ca_voice_quality_${hass?.user?.id || 'anon'}`;
}

export function caVoiceBitrate(hass) {
  const rate = Number(safeGetStorage(caVoiceQualityKey(hass), '32000'));
  return [24000, 32000, 64000, 128000].includes(rate) ? rate : 32000;
}

export function caVoiceRecorder(stream, hass) {
  const type = ['audio/ogg;codecs=opus', 'audio/webm;codecs=opus', 'audio/mp4']
    .find((t) => MediaRecorder.isTypeSupported(t)) || '';
  const options = type ? { mimeType: type } : {};
  try {
    return { type, recorder: new MediaRecorder(stream, { ...options, audioBitsPerSecond: caVoiceBitrate(hass) }) };
  } catch {
    // Some browsers reject the bitrate option. Keep the preferred container.
    return { type, recorder: new MediaRecorder(stream, options) };
  }
}

// The recorder emits container bytes, including headers. Until the first
// timeslice allow 5% for framing, then use measured throughput (also on iOS).
export function caTrackVoice(rec, hass, getLimit, maxSeconds, render, stop) {
  const initialRate = caVoiceBitrate(hass) / 8 * 1.05;
  let bytes = 0;
  let measuredAt = 0;
  let lastSize = 0;
  const tick = () => {
    if (rec.recorder.state === 'inactive') return;
    const limit = getLimit();
    const elapsed = (performance.now() - rec.start) / 1000;
    const rate = measuredAt ? bytes / measuredAt : initialRate;
    // Leave room for one final timeslice and the container trailer.
    const reserve = Math.max(lastSize, rate) + 1024;
    const projected = bytes + rate * Math.max(0, elapsed - measuredAt);
    const remaining = Math.max(0, Math.min(maxSeconds - elapsed, (limit - projected - reserve) / rate));
    // The duration cap can apply at every quality. Show upload usage independently.
    const used = projected / Math.max(1, limit - reserve);
    const time = caT('Noch ca. {0}', caVoiceTime(Math.ceil(remaining)));
    const label = measuredAt ? caT('{0} · {1} kbit/s', time, Math.round(rate * 8 / 1000)) : time;
    render(Math.floor(elapsed), caUploadMeter(used, label));
    if (!remaining) stop();
  };
  rec.recorder.ondataavailable = ({ data }) => {
    if (!data?.size) return;
    rec.chunks.push(data);
    bytes += data.size;
    lastSize = data.size;
    measuredAt = Math.max(0.001, (performance.now() - rec.start) / 1000);
    tick();
  };
  try {
    rec.recorder.start(1000);
  } catch {
    rec.cancel = true;
    rec.recorder.onstop();
    return false;
  }
  rec.timer = setInterval(tick, 500);
  tick();
  return true;
}

export function caVoiceTime(seconds) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

function caUploadMeter(used, label) {
  const color = used > 1 ? 'var(--error-color, #db4437)'
    : used >= 0.75 ? 'var(--warning-color, #ff9800)' : 'var(--primary-color)';
  const percent = Math.min(100, Math.round(10000 * used) / 100);
  return `<div class="ca-upload-meter" style="font-size:var(--ca-fs-xs);font-variant-numeric:tabular-nums">
    ${caEscape(label)}
    <div role="progressbar" aria-label="${caEscape(label)}" aria-valuenow="${percent}"
      style="height:5px;border-radius:4px;overflow:hidden;background:var(--divider-color, #8885)">
      <div style="height:100%;width:${percent}%;background:${color}"></div>
    </div></div>`;
}

const caUploadFormats = new Map();
export function caUploadSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  const mb = bytes >= 1024 ** 2;
  const amount = bytes / (mb ? 1024 ** 2 : 1024);
  const locale = caLocale();
  if (!caUploadFormats.has(locale)) {
    caUploadFormats.set(locale, new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }));
  }
  return `${caUploadFormats.get(locale).format(amount)} ${mb ? 'MB' : 'KB'}`;
}

export function caFileMeter(size, limit) {
  const sizes = `${caUploadSize(size)} / ${caUploadSize(limit)}`;
  return caUploadMeter(size / limit, size > limit ? caT('Zu groß · {0}', sizes) : sizes);
}

