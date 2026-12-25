import { caCopyText } from './chat-format.js';
import { caT } from './i18n.js';
import { CA_VERSION } from '../header.js';
import { CA_CALL_MEDIA_MAX, CA_CALL_MEDIA_TYPES } from '../ui/bytes.js';
import { caDialog, caToast } from '../ui/dialogs.js';

/** Media a room partner sent: only playable types, sane size, base64 data. */
export function caCleanRoomMedia(media) {
  if (!media || typeof media !== 'object') return null;
  const mime = String(media.mime || '').toLowerCase();
  if (!CA_CALL_MEDIA_TYPES.includes(mime) || !['video', 'voice', 'audio'].includes(media.kind)) return null;
  if (typeof media.data !== 'string' || media.data.length > CA_CALL_MEDIA_MAX.room * 1.4 || !/^[A-Za-z0-9+/=]+$/.test(media.data)) return null;
  const duration = Number(media.duration);
  return {
    kind: media.kind,
    mime,
    name: String(media.name || '').slice(0, 100),
    size: Math.round(media.data.length * 0.75),
    duration: duration > 0 && duration < 36000 ? duration : null,
    data: media.data,
  };
}

// Page-local buffer. Never retain error messages, raw stacks, URLs or user agents.
const caReportErrors = [];
function caRecordError(event, rejection) {
  try {
    const error = rejection ? event.reason : event.error;
    const frames = rejection ? String(error?.stack || '').slice(0, 4096).split('\n') : [event.filename];
    const prefix = window.location.origin + '/chatassistant_card/';
    const frame = frames.find((entry) => entry?.includes(prefix));
    if (!frame) return;
    const source = frame.slice(frame.indexOf(prefix) + prefix.length);
    const match = /^(chatassistant-card|xplora-chat)\.js(?:\?[^\s:)]*)?(?::(\d{1,5}):\d+)?\)?$/.exec(source);
    if (!match) return;
    const line = rejection ? Number(match[2]) : event.lineno;
    const kind = error?.name;
    caReportErrors.push({
      file: match[1],
      line: Number.isInteger(line) && line > 0 && line < 100000 ? line : undefined,
      kind: ['TypeError', 'SyntaxError', 'ReferenceError', 'RangeError', 'NetworkError'].includes(kind)
        ? kind : 'Error',
      event: rejection ? 'unhandledrejection' : 'error',
    });
    if (caReportErrors.length > 10) caReportErrors.shift();
  } catch (_err) { /* A rejection may contain an object with throwing getters. */ }
}
if (typeof window !== 'undefined' && window.addEventListener) {
  window.addEventListener('error', (event) => caRecordError(event, false));
  window.addEventListener('unhandledrejection', (event) => caRecordError(event, true));
}

function caReportClient(ua) {
  const match = /(?:Edg|Firefox|FxiOS|CriOS|Chrome|Version)\/\d{1,3}\b/g;
  const versions = ua.match(match) || [];
  const browser = versions.find((v) => v.startsWith('Edg/'))
    || versions.find((v) => !v.startsWith('Version/')) || versions[0] || 'unknown';
  return (/Home ?Assistant|Hass(Android|iOS)/i.test(ua) ? 'Companion App · ' : '')
    + browser.replace('Version/', 'Safari/');
}

// Never copy a log record, transcript line or rendered text into the report.
export async function caErrorReport(root, hass) {
  if (!hass?.user?.is_admin) return;
  let data;
  try {
    data = await hass.callWS({ type: 'chatassistant/error_report' });
  } catch (_err) {
    caToast(root, caT('Fehlerbericht konnte nicht geladen werden.'), 'error');
    return;
  }
  const title = caT('Fehler melden');
  const report = { card: CA_VERSION, client: caReportClient(navigator.userAgent), ...data, js: caReportErrors };
  const value = caT('Was ist passiert?') + '\n\n```json\n' + JSON.stringify(report, null, 2) + '\n```';
  const base = 'https://github.com/nukleuz80/ha_chatassistant/issues/new';
  await caDialog(root, {
    title,
    message: caT('Prüfe und bearbeite den Bericht. Beim Öffnen erhält GitHub den Text. Lange Berichte werden zum Einfügen kopiert.'),
    input: { multiline: true, label: title, value, maxLength: 60000, copy: true },
    confirmText: caT('Auf GitHub öffnen'),
    onConfirm: async (body) => {
      const url = base + '?' + new URLSearchParams({ title: 'ChatAssistant ' + CA_VERSION + ' – ' + title, body });
      if (url.length <= 2000) {
        window.open(url, '_blank', 'noopener,noreferrer');
      } else {
        if (!await caCopyText(body)) {
          caToast(root, caT('Kopieren wird von diesem Browser blockiert.'), 'error');
          return;
        }
        caToast(root, caT('Bericht kopiert. Bitte auf GitHub einfügen.'), 'success');
        window.open(base, '_blank', 'noopener,noreferrer');
      }
    },
  });
}

